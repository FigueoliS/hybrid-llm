import json, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router import route
from bench_local import check
tasks = json.load(open("bench/tasks.json")); tasks = tasks if isinstance(tasks, list) else tasks["tasks"]
LOCAL = sys.argv[1] if len(sys.argv) > 1 else "qwen3.5:4b"
route("ping", model=LOCAL, force="local", log=False)  # warm
out = {"local_model": LOCAL, "scenarios": {}}
if os.environ.get("SKIP_CLOUD"):
    out["scenarios"]["cloud_only"] = json.load(open("results/compare.json"))["scenarios"]["cloud_only"]
for name, force in (("cloud_only", "cloud"), ("hybrid", None)):
    if name in out["scenarios"]: continue
    rows = []
    for t in tasks:
        r = route(t["prompt"], model=LOCAL, force=force, log=False)
        ok = check(t, r["response"] or "") if r["response"] else False
        rows.append({"id": t["id"], "route": r["route"], "escalated": r["escalated"], "wall": r["wall_seconds"],
                     "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
                     "cost_usd": r.get("cost_usd") or 0.0, "ok": ok, "error": r["error"]})
        print(name, t["id"], rows[-1]["route"], rows[-1]["wall"], rows[-1]["ok"], flush=True)
    out["scenarios"][name] = rows
json.dump(out, open("results/compare.json", "w"), indent=1)
