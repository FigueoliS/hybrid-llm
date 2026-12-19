#!/usr/bin/env python3
"""MCP server (stdio, sem dependencias) que expoe o LLM local (Ollama) ao Claude Code.

Politica hibrida: o local tenta primeiro dentro de um orcamento (tempo e tok/s).
Se estourar, falhar ou vier vazio, devolve ESCALATE e o Claude resolve sozinho.
Env: HYBRID_MODEL (qwen3:8b), HYBRID_BUDGET_S (60), HYBRID_MIN_TPS (8), OLLAMA_URL.
"""
import json, os, sys, time, urllib.request

URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODEL = os.environ.get("HYBRID_MODEL", "qwen3:8b")
BUDGET = float(os.environ.get("HYBRID_BUDGET_S", "60"))
MIN_TPS = float(os.environ.get("HYBRID_MIN_TPS", "8"))
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "mcp_log.jsonl")

TOOLS = [
    {"name": "local_llm",
     "description": ("Executa um prompt no LLM LOCAL (Ollama, custo zero em tokens Claude). Use ANTES de "
                     "gerar voce mesmo: resumos, classificacao, extracao, reescrita, formatacao, mensagens "
                     "de commit, docstrings, traducao, boilerplate e snippets curtos. Se retornar "
                     "'ESCALATE: ...', resolva voce mesmo e inclua a tentativa local como contexto se util."),
     "inputSchema": {"type": "object", "properties": {
         "prompt": {"type": "string"},
         "system": {"type": "string"},
         "max_tokens": {"type": "integer", "default": 1024}},
         "required": ["prompt"]}},
    {"name": "local_status",
     "description": "Diz se o Ollama local esta de pe e quais modelos existem.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def http(path, body=None, timeout=10):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


def local_llm(a):
    msgs = ([{"role": "system", "content": a["system"]}] if a.get("system") else []) + \
           [{"role": "user", "content": a["prompt"]}]
    body = {"model": MODEL, "messages": msgs, "stream": True, "think": False,
            "options": {"num_predict": int(a.get("max_tokens", 1024)), "temperature": 0.2}}
    t0, out, n, tf = time.time(), [], 0, None
    try:
        r = http("/api/chat", body, timeout=BUDGET)
        for line in r:
            c = json.loads(line)
            piece = c.get("message", {}).get("content", "")
            if piece:
                tf = tf or time.time(); out.append(piece); n += 1
            el = time.time() - t0
            if el > BUDGET:
                return "ESCALATE: orcamento de tempo estourado (%.0fs)" % el
            if tf and n > 20 and (time.time() - tf) > 5 and n / (time.time() - tf) < MIN_TPS:
                return "ESCALATE: local lento (%.1f tok/s)" % (n / (time.time() - tf))
            if c.get("done"):
                break
    except Exception as e:
        return "ESCALATE: Ollama indisponivel (%s)" % e
    text = "".join(out).strip()
    el = time.time() - t0
    try:
        with open(LOG, "a") as f:
            f.write(json.dumps({"ts": time.time(), "model": MODEL, "s": round(el, 2), "tokens": n}) + "\n")
    except OSError:
        pass
    return text or "ESCALATE: resposta local vazia"


def status(_):
    try:
        tags = json.load(http("/api/tags", timeout=3))
        return "Ollama OK. Modelos: " + ", ".join(m["name"] for m in tags.get("models", [])) + f". Usando {MODEL}."
    except Exception as e:
        return f"Ollama fora do ar ({e}). Rode scripts/ensure_ollama.sh"


def reply(i, result=None, error=None):
    m = {"jsonrpc": "2.0", "id": i}
    m["error" if error else "result"] = error or result
    sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()


for line in sys.stdin:
    try:
        m = json.loads(line)
    except ValueError:
        continue
    method, i = m.get("method"), m.get("id")
    if method == "initialize":
        reply(i, {"protocolVersion": m["params"].get("protocolVersion", "2024-11-05"),
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "local-llm", "version": "1.0"}})
    elif method == "tools/list":
        reply(i, {"tools": TOOLS})
    elif method == "tools/call":
        p = m["params"]
        fn = {"local_llm": local_llm, "local_status": status}.get(p["name"])
        if not fn:
            reply(i, error={"code": -32601, "message": "tool desconhecida"})
        else:
            reply(i, {"content": [{"type": "text", "text": fn(p.get("arguments") or {})}]})
    elif i is not None:
        reply(i, {})
