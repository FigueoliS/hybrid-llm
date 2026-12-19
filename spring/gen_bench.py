#!/usr/bin/env python3
"""Spring Boot stress benchmark: generate with a candidate, grade with hidden JUnit tests.

python3 spring/gen_bench.py --cands ollama:qwen3.5:4b,claude:haiku [--tasks a,b] [--runs 1]
Resumable: results/spring/<cand>__<task>__r<N>.json already present => skipped.
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from runner import evaluate
from extract2 import extract_files

OUT = os.path.join(ROOT, "results", "spring")
OLLAMA = "http://localhost:11434"
NEUTRAL_CWD = os.path.join(__import__("tempfile").gettempdir(), "hybrid_llm_claude_cwd")  # cwd neutro p/ o claude -p


def strip_think(t):
    return re.sub(r"<think>.*?</think>", "", t or "", flags=re.S).strip()


def gen_ollama(model, prompt, think=False):
    body = {"model": model, "stream": False, "think": think,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 6144},
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1500) as r:
        d = json.load(r)
    wall = time.time() - t0
    ev, ed = d.get("eval_count") or 0, d.get("eval_duration") or 0
    return {"text": strip_think(d.get("message", {}).get("content", "")), "wall": wall,
            "in_tokens": d.get("prompt_eval_count") or 0, "out_tokens": ev,
            "tok_s": round(ev / (ed / 1e9), 1) if ed else None,
            "cache_read": 0, "cache_create": 0, "cost_usd": 0.0,
            "load_s": (d.get("load_duration") or 0) / 1e9}


def gen_claude(model, prompt):
    os.makedirs(NEUTRAL_CWD, exist_ok=True)
    t0 = time.time()
    p = subprocess.run(["claude", "-p", prompt, "--output-format", "json", "--model", model],
                       capture_output=True, text=True, timeout=900, cwd=NEUTRAL_CWD)
    wall = time.time() - t0
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip()[:300] or "claude failed")
    d = json.loads(p.stdout)
    u = d.get("usage") or {}
    return {"text": d.get("result", ""), "wall": wall,
            "in_tokens": u.get("input_tokens") or 0, "out_tokens": u.get("output_tokens") or 0,
            "tok_s": None, "cache_read": u.get("cache_read_input_tokens") or 0,
            "cache_create": u.get("cache_creation_input_tokens") or 0,
            "cost_usd": d.get("total_cost_usd") or 0.0, "load_s": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", required=True)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--think", action="store_true", help="enable thinking for ollama candidates")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    tdir = os.path.join(HERE, "tasks")
    ids = [x for x in a.tasks.split(",") if x] or sorted(os.listdir(tdir))
    tasks = [json.load(open(os.path.join(tdir, i, "task.json"))) for i in ids]
    tasks.sort(key=lambda t: t["difficulty"])
    for cand in a.cands.split(","):
        kind, name = cand.split(":", 1)
        tag = cand.replace(":", "_") + ("_think" if a.think and kind == "ollama" else "")
        if kind == "ollama":  # warm-up, excluded from stats
            gen_ollama(name, "Reply with: ok", think=False)
        for t in tasks:
            for run in range(1, a.runs + 1):
                f = os.path.join(OUT, f"{tag}__{t['id']}__r{run}.json")
                if os.path.exists(f):
                    continue
                try:
                    g = gen_ollama(name, t["prompt"], a.think) if kind == "ollama" \
                        else gen_claude(name, t["prompt"])
                    files = extract_files(g["text"])
                    ev = evaluate(os.path.join(tdir, t["id"]), files) if files else \
                        {"compiled": False, "tests_run": 0, "tests_failed": 0, "passed": False,
                         "score": 0, "seconds": 0, "log_tail": "", "error_kind": "no_files"}
                    rec = {"cand": tag, "task": t["id"], "difficulty": t["difficulty"], "run": run,
                           "gen": {k: v for k, v in g.items() if k != "text"},
                           "n_files": len(files), "eval": ev, "eval_v2": ev, "response": g["text"]}
                except Exception as e:
                    rec = {"cand": tag, "task": t["id"], "difficulty": t["difficulty"], "run": run,
                           "error": str(e)[:300]}
                json.dump(rec, open(f, "w"), indent=1, ensure_ascii=False)
                e = rec.get("eval", {})
                print(f"{tag:28s} {t['id']:22s} gen={rec.get('gen', {}).get('wall', 0):6.1f}s "
                      f"out={rec.get('gen', {}).get('out_tokens', 0):5d} "
                      f"{e.get('error_kind', rec.get('error'))!s:8s} score={e.get('score', 0):.2f}",
                      flush=True)
        if kind == "ollama":  # free VRAM before next model
            urllib.request.urlopen(urllib.request.Request(
                OLLAMA + "/api/generate", json.dumps({"model": name, "keep_alive": 0}).encode(),
                {"Content-Type": "application/json"}), timeout=60).read()


if __name__ == "__main__":
    main()
