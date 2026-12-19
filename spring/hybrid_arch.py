#!/usr/bin/env python3
"""Arquitetura hibrida ao vivo: local primeiro; escala para o Claude quando o local esta
LENTO (orcamento de tempo / taxa de tokens / tamanho) ou NAO RESOLVE (build/testes falham).

Cadeia por tarefa:
  L1  local (streaming, com orcamento) -> gate
  L2  1 rodada de reparo local (build log) -> gate
  C1  Claude Haiku (fresh | ctx = com tentativa local + log) -> gate
  C2  Claude Sonnet (so se Haiku falhar o gate)
Gate: 'tests' (compila + testes do projeto) ou 'compile' (so compila).

python3 spring/hybrid_arch.py --policy h_tests --local qwen3:8b --budget 60 [--tasks a,b]
Resumavel: results/arch/<policy>__<task>.json
"""
import argparse, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
from runner import evaluate
from extract2 import extract_files
from gen_bench import gen_claude, strip_think, OLLAMA
from repair_bench import repair_prompt

OUT = os.path.join(ROOT, "results", "arch")


class Slow(Exception):
    pass


def stream_local(model, prompt, budget, min_tps, max_tokens, ctx=8192, temp=0.0, seed=None):
    """Gera com streaming; aborta se passar do orcamento de tempo, ficar abaixo de min_tps
    (apos 10 s) ou estourar max_tokens. Devolve dict com 'aborted' = motivo ou None."""
    body = {"model": model, "stream": True, "think": False,
            "options": {"temperature": temp, "num_ctx": ctx, "num_predict": max_tokens, **({"seed": seed} if seed is not None else {})},
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time(); text = []; n = 0; first = None; aborted = None; final = {}
    with urllib.request.urlopen(req, timeout=budget + 60) as r:
        for line in r:
            d = json.loads(line)
            piece = d.get("message", {}).get("content", "")
            if piece:
                if first is None:
                    first = time.time()
                text.append(piece); n += 1
            if d.get("done"):
                final = d; break
            el = time.time() - t0
            if el > budget:
                aborted = f"slow:budget>{budget}s"; break
            if first and el > 10 and n / max(time.time() - first, 1e-6) < min_tps:
                aborted = f"slow:tps<{min_tps}"; break
    wall = time.time() - t0
    return {"text": strip_think("".join(text)), "wall": wall, "aborted": aborted,
            "out_tokens": final.get("eval_count") or n, "in_tokens": final.get("prompt_eval_count") or 0,
            "cost_usd": 0.0, "cache_read": 0, "cache_create": 0}


def free(model):
    try:
        urllib.request.urlopen(urllib.request.Request(
            OLLAMA + "/api/generate", json.dumps({"model": model, "keep_alive": 0}).encode(),
            {"Content-Type": "application/json"}), timeout=60).read()
    except Exception:
        pass


def gate_ok(ev, gate):
    return bool(ev.get("compiled")) if gate == "compile" else bool(ev.get("passed"))


def grade(task_dir, text):
    files = extract_files(text)
    if not files:
        return {"compiled": False, "passed": False, "score": 0.0, "seconds": 0.0,
                "error_kind": "no_files", "log_tail": ""}
    return evaluate(task_dir, files)


def ctx_prompt(task_prompt, attempt, log):
    return (task_prompt + "\n\nA small local model already tried and FAILED. Its attempt and the build/test "
            "output follow; use them only as hints and return the complete correct solution.\n\n"
            "--- LOCAL ATTEMPT ---\n" + attempt[:6000] + "\n\n--- BUILD/TEST OUTPUT ---\n" + log[-2500:])


def run_task(task, a):
    tdir = os.path.join(HERE, "tasks", task["id"])
    stages, t_start = [], time.time()
    final = None
    log = ""; attempt = ""

    def rec(name, kind, g, ev, why):
        stages.append({"stage": name, "kind": kind, "reason": why,
                       "gen_s": round(g["wall"], 1), "build_s": round(ev.get("seconds", 0), 1),
                       "in": g["in_tokens"], "out": g["out_tokens"], "cache_read": g.get("cache_read", 0),
                       "cost_usd": g.get("cost_usd", 0.0), "compiled": ev.get("compiled", False),
                       "score": ev.get("score", 0), "passed": ev.get("passed", False),
                       "error_kind": ev.get("error_kind")})

    # ---- L1 / L2 local
    if a.local != "none" and not (a.skip_hard and task["difficulty"] >= a.skip_hard):
        prompt = task["prompt"]
        for name in ("L1", "L2"):
            g = stream_local(a.local, prompt, a.budget, a.min_tps, a.max_tokens, temp=a.temp, seed=a.seed)
            if g["aborted"]:
                ev = {"seconds": 0}; rec(name, "local", g, ev, g["aborted"]); log = "(local aborted: " + g["aborted"] + ")"
                break  # lento => nao gasta mais tempo local
            ev = grade(tdir, g["text"]); attempt, log = g["text"], ev.get("log_tail", "")
            ok = gate_ok(ev, a.gate)
            rec(name, "local", g, ev, "ok" if ok else (ev.get("error_kind") or "tests"))
            if ok:
                final = name; break
            if name == "L1" and a.repair:
                prompt = repair_prompt(task["prompt"], attempt, log)
            else:
                break
    # ---- Claude
    if not final:
        for name, model in (("C1", "haiku"), ("C2", "sonnet")):
            p = ctx_prompt(task["prompt"], attempt, log) if (a.ctx and attempt and name == "C1") else task["prompt"]
            g = gen_claude(model, p); g["aborted"] = None
            ev = grade(tdir, g["text"])
            ok = gate_ok(ev, a.gate)
            rec(name, "claude:" + model, g, ev, "ok" if ok else (ev.get("error_kind") or "tests"))
            if ok:
                final = name; break
    last = stages[-1]
    # score final e' sempre medido pelos testes ocultos (oraculo), mesmo com gate=compile
    out = {"policy": a.policy, "task": task["id"], "difficulty": task["difficulty"], "resolved_at": final,
           "final_score": last["score"], "final_passed": last["passed"],
           "total_s": round(time.time() - t_start, 1),
           "claude_in": sum(s["in"] + s["cache_read"] for s in stages if s["kind"].startswith("claude")),
           "claude_out": sum(s["out"] for s in stages if s["kind"].startswith("claude")),
           "cost_usd": round(sum(s["cost_usd"] for s in stages), 4), "stages": stages}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", required=True)
    ap.add_argument("--local", default="qwen3:8b", help="modelo ollama ou 'none' (so Claude)")
    ap.add_argument("--budget", type=float, default=60, help="s maximos por geracao local")
    ap.add_argument("--min-tps", type=float, default=15)
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--gate", choices=["tests", "compile"], default="tests")
    ap.add_argument("--no-repair", dest="repair", action="store_false")
    ap.add_argument("--ctx", action="store_true", help="Claude recebe tentativa local + log")
    ap.add_argument("--temp", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--skip-hard", type=int, default=0, help="pula o local se dificuldade declarada >= N")
    ap.add_argument("--tasks", default="")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    tdir = os.path.join(HERE, "tasks")
    ids = [x for x in a.tasks.split(",") if x] or sorted(os.listdir(tdir))
    tasks = sorted((json.load(open(os.path.join(tdir, i, "task.json"))) for i in ids), key=lambda t: t["difficulty"])
    if a.local != "none":
        stream_local(a.local, "Reply with: ok", 120, 0, 8)  # warm-up
    for t in tasks:
        f = os.path.join(OUT, f"{a.policy}__{t['id']}.json")
        if os.path.exists(f):
            continue
        r = run_task(t, a)
        json.dump(r, open(f, "w"), indent=1)
        path = " > ".join(f"{s['stage']}({s['reason']})" for s in r["stages"])
        print(f"{a.policy:12s} {t['id']:24s} {r['total_s']:6.1f}s score={r['final_score']:.2f} "
              f"cloud_out={r['claude_out']:5d} ${r['cost_usd']:.4f}  {path}", flush=True)
    if a.local != "none":
        free(a.local)


if __name__ == "__main__":
    main()
