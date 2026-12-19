#!/usr/bin/env python3
"""Roteador hibrido: Ollama local vs Claude cloud (via CLI `claude`)."""
import argparse, json, os, re, subprocess, sys, time, urllib.request

OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "qwen3.5:4b"
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "router_log.jsonl")
LONG_CHARS = 6000

CLOUD_PAT = re.compile(
    r"architect|arquitetur|multi-?file|m[uú]ltiplos arquivos|across (the )?(codebase|files|repo)|"
    r"refactor (the )?(whole|entire)|security (review|audit)|vulnerab|auditoria de seguran|"
    r"subtle bug|race condition|deadlock|memory leak|root cause|debug|design (a |the )?system|"
    r"trade-?offs?|migrat(e|ion) plan|threat model|concurrency", re.I)
LOCAL_PAT = re.compile(
    r"summari[sz]e|resum[aeo]|classif|extract|extra[ia]|rewrite|reescrev|format|formate|"
    r"commit message|mensagem de commit|docstring|translat|traduz|boilerplate|"
    r"what is|o que [eé]|qual [eé]|define|snippet|one-liner|regex for|convert", re.I)


def classify(prompt, expect_json=False):
    """Retorna (route, reason). Heuristica pura, sem LLM."""
    if len(prompt) > LONG_CHARS:
        return "cloud", f"contexto longo (>{LONG_CHARS} chars)"
    m = CLOUD_PAT.search(prompt)
    if m:
        return "cloud", f"palavra-chave complexa: {m.group(0)}"
    if len(re.findall(r"[\w./-]+\.(py|js|ts|tsx|go|rs|java|cpp|c|rb|php)\b", prompt)) >= 3:
        return "cloud", "multiplos arquivos citados"
    if prompt.count("```") >= 6:
        return "cloud", "muitos blocos de codigo"
    m = LOCAL_PAT.search(prompt)
    if m:
        return "local", f"tarefa simples: {m.group(0)}"
    if len(prompt) < 600:
        return "local", "prompt curto"
    return "cloud", "prompt medio sem padrao simples"


def valid_local(text, expect_json=False):
    if not text or not text.strip():
        return False
    if expect_json:
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        try:
            json.loads(t)
        except Exception:
            return False
    return True


def call_ollama(prompt, model, timeout=600):
    body = json.dumps({"model": model, "stream": False, "think": False,
                       "options": {"temperature": 0, "num_ctx": 4096},
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(OLLAMA_URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    ev, ed = d.get("eval_count") or 0, d.get("eval_duration") or 0
    return {"text": d.get("message", {}).get("content", ""),
            "prompt_tokens": d.get("prompt_eval_count") or 0,
            "completion_tokens": ev,
            "tokens_per_second": round(ev / (ed / 1e9), 2) if ed else None}


def call_claude(prompt, model="haiku", timeout=600):
    # Assumido: JSON com "result", "total_cost_usd", "usage.{input_tokens,output_tokens,
    # cache_creation_input_tokens,cache_read_input_tokens}".
    p = subprocess.run(["claude", "-p", prompt, "--output-format", "json", "--model", model],
                       capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or "claude falhou")
    d = json.loads(p.stdout)
    u = d.get("usage") or {}
    pt = (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) \
        + (u.get("cache_read_input_tokens") or 0)
    return {"text": d.get("result", ""), "prompt_tokens": pt,
            "completion_tokens": u.get("output_tokens") or 0,
            "tokens_per_second": None,
            "cost_usd": d.get("total_cost_usd", d.get("cost_usd"))}


def route(prompt, model=DEFAULT_MODEL, force=None, expect_json=False,
          escalate=True, cloud_model="haiku", dry_run=False, log=True):
    if force in ("local", "cloud"):
        r, reason = force, "forcado"
    else:
        r, reason = classify(prompt, expect_json)
    out = {"route": r, "reason": reason, "model": None, "wall_seconds": 0.0,
           "prompt_tokens": 0, "completion_tokens": 0, "tokens_per_second": None,
           "cloud_tokens_avoided": 0, "escalated": False, "response": None, "error": None}
    if dry_run:
        return out
    t0 = time.time()
    res = None
    if r == "local":
        try:
            res = call_ollama(prompt, model)
            out["model"] = model
            if not valid_local(res["text"], expect_json):
                if escalate:
                    out["escalated"] = True
                    out["reason"] += " -> resposta local invalida, escalou"
                    res = None
        except Exception as e:
            out["error"] = f"ollama: {e}"
            res = None
            out["escalated"] = True
        if res is not None:
            out["cloud_tokens_avoided"] = res["prompt_tokens"] + res["completion_tokens"]
    if res is None and (r == "cloud" or out["escalated"]):
        out["route"] = "cloud"
        try:
            res = call_claude(prompt, cloud_model)
            out["model"] = cloud_model
            out["cost_usd"] = res.get("cost_usd")
        except Exception as e:
            out["error"] = (out["error"] or "") + f" claude: {e}"
    if res:
        out["response"] = res["text"]
        out["prompt_tokens"] = res["prompt_tokens"]
        out["completion_tokens"] = res["completion_tokens"]
        out["tokens_per_second"] = res["tokens_per_second"]
    out["wall_seconds"] = round(time.time() - t0, 3)
    if log:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                "prompt_chars": len(prompt),
                                **{k: v for k, v in out.items() if k != "response"}},
                               ensure_ascii=False) + "\n")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--force", choices=["local", "cloud"])
    ap.add_argument("--json", action="store_true", help="espera JSON valido do local")
    ap.add_argument("--no-escalate", action="store_true")
    ap.add_argument("--cloud-model", default="haiku")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    o = route(a.prompt, a.model, a.force, a.json, not a.no_escalate, a.cloud_model, a.dry_run)
    if a.dry_run:
        print(f"{o['route']}  ({o['reason']})")
    else:
        print(o["response"] if o["response"] is not None else o["error"])
        print(json.dumps({k: v for k, v in o.items() if k != "response"}, ensure_ascii=False),
              file=sys.stderr)


if __name__ == "__main__":
    main()
