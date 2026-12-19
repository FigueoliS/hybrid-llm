#!/usr/bin/env python3
"""Local Ollama benchmark. Usage: bench_local.py --models a,b --runs 2 --out results/local_<ts>.json"""
import argparse, json, os, re, subprocess, sys, tempfile, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
if not HOST.startswith("http"): HOST = "http://" + HOST

def api(path, body=None, timeout=900):
    req = urllib.request.Request(HOST + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def chat(model, prompt, keep_alive="5m"):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
            "think": False, "keep_alive": keep_alive,
            "options": {"temperature": 0, "num_ctx": 4096}}
    try:
        return api("/api/chat", body)
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")
        if "think" in msg.lower() or e.code == 400:
            body.pop("think")
            return api("/api/chat", body)
        raise

def strip_think(t):
    return re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()

def code_of(t):
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", t, flags=re.S)
    return m[0] if m else t

def run_py(src, timeout):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(src); p = f.name
    try:
        r = subprocess.run([sys.executable, "-I", p], capture_output=True, timeout=timeout)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        os.unlink(p)

def check(task, text):
    c = task["check"]; d = c.get("data", {}); t = strip_think(text); low = t.lower()
    ty = c["type"]
    if ty == "none": return None
    if ty == "contains":
        ok = True
        for w in d.get("all", []):
            ok &= any(a.lower() in low for a in w.split("|"))
        if d.get("any"): ok &= any(w.lower() in low for w in d["any"])
        for w in d.get("none", []): ok &= w.lower() not in low
        if d.get("any_regex"): ok &= any(re.search(r, t, re.I | re.M) for r in d["any_regex"])
        return bool(ok)
    if ty == "json_keys":
        m = re.search(r"\{.*\}", t, re.S)
        try: obj = json.loads(m.group(0))
        except Exception: return False
        for k, v in d["keys"].items():
            if k not in obj: return False
            if v is not None and str(obj[k]).strip().lower() != str(v).lower(): return False
        return True
    if ty == "python_asserts":
        if d.get("extract_regex"):
            pat = t.strip().strip("`").strip()
            m = re.search(r"```(?:\w+)?\s*\n(.*?)```", t, re.S)
            if m: pat = m.group(1).strip()
            pat = pat.split("\n")[0].strip()
            pat = re.sub(r"^r?(['\"])(.*)\1$", r"\2", pat)
            pre = "PATTERN = %r\n" % pat
        else:
            pre = code_of(t) + "\n"
        return run_py(pre + "\n".join(d["asserts"]) + "\n", d.get("timeout", 10))
    return None

def vram_used():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10).stdout.strip().splitlines()[0]
        u, t = [int(x) for x in o.split(",")]
        return {"used_mib": u, "total_mib": t}
    except Exception as e:
        return {"error": str(e)}

def ps_split(model):
    try:
        for m in api("/api/ps", timeout=10).get("models", []):
            if m.get("name") == model or m.get("model") == model or model.split(":")[0] in m.get("name", ""):
                s, v = m.get("size", 0), m.get("size_vram", 0)
                return {"size": s, "size_vram": v, "gpu_pct": round(100 * v / s, 1) if s else None}
    except Exception as e:
        return {"error": str(e)}
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--out", default=None)
    ap.add_argument("--tasks", default=os.path.join(HERE, "tasks.json"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    tasks = json.load(open(a.tasks))
    if a.dry_run:
        for t in tasks:
            print("[%s] %s hard=%s check=%s\n  %s" % (t["id"], t["category"], t.get("hard", False),
                  t["check"]["type"], t["prompt"][:100].replace("\n", " ")))
        return
    out = a.out or os.path.join(HERE, "..", "results", "local_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    res = {"started": time.strftime("%F %T"), "runs": a.runs, "models": {}}
    def save():
        json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
    for model in a.models.split(","):
        mr = res["models"][model] = {"results": []}
        try:
            chat(model, "Say OK.")
            mr["vram"] = vram_used(); mr["ps"] = ps_split(model)
        except Exception as e:
            mr["error"] = "warmup: %s" % e; save(); continue
        save()
        for t in tasks:
            for i in range(a.runs):
                r = {"task": t["id"], "run": i, "hard": t.get("hard", False)}
                try:
                    t0 = time.time(); j = chat(model, t["prompt"]); r["wall_s"] = round(time.time() - t0, 3)
                    ed, pd = j.get("eval_duration") or 0, j.get("prompt_eval_duration") or 0
                    r.update(load_duration_s=round((j.get("load_duration") or 0) / 1e9, 3),
                             prompt_eval_count=j.get("prompt_eval_count"), eval_count=j.get("eval_count"),
                             tok_s=round(j.get("eval_count", 0) / ed * 1e9, 2) if ed else None,
                             prompt_tok_s=round(j.get("prompt_eval_count", 0) / pd * 1e9, 2) if pd else None,
                             response=j.get("message", {}).get("content", ""))
                    r["correct"] = check(t, r["response"])
                except Exception as e:
                    r["error"] = str(e); r["correct"] = False
                mr["results"].append(r); save()
        try: api("/api/chat", {"model": model, "keep_alive": 0, "messages": []}, timeout=60)
        except Exception as e: mr["unload_error"] = str(e)
        save()
    print("%-28s %6s %8s %9s %7s %6s %s" % ("model", "ok", "tok/s", "ptok/s", "wall_s", "gpu%", "vramMiB"))
    for m, mr in res["models"].items():
        rs = [x for x in mr["results"] if "error" not in x]
        if not rs: print("%-28s ERROR %s" % (m, mr.get("error", ""))); continue
        sc = [x for x in mr["results"] if x.get("correct") is not None]
        ok = sum(1 for x in sc if x["correct"])
        avg = lambda k: sum(x[k] or 0 for x in rs) / len(rs)
        print("%-28s %3d/%-2d %8.1f %9.1f %7.1f %6s %s" % (m, ok, len(sc), avg("tok_s"), avg("prompt_tok_s"), avg("wall_s"),
              (mr.get("ps") or {}).get("gpu_pct"), (mr.get("vram") or {}).get("used_mib")))
    print("saved", out)

if __name__ == "__main__":
    main()
