#!/usr/bin/env python3
"""Self-repair stage: for local runs that failed grading, feed the compiler/test log back to the SAME
local model once and re-grade. Stored as results/spring/<cand>__<task>__r1__repair.json.

python3 spring/repair_bench.py --cands ollama:qwen3.5:4b,ollama:qwen3:8b
"""
import argparse, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from runner import evaluate
from extract2 import extract_files
from gen_bench import gen_ollama, OUT

def repair_prompt(task_prompt, prev_answer, log_tail):
    return (task_prompt + "\n\n--- YOUR PREVIOUS ANSWER ---\n" + prev_answer +
            "\n\n--- BUILD/TEST OUTPUT (failed) ---\n" + log_tail[-3500:] +
            "\n\nFix every problem above. Answer ONLY with the complete corrected Java source files, "
            "same format as before (`// File: ...` first line, one ```java block per file).")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cands", required=True); a = ap.parse_args()
    for cand in a.cands.split(","):
        kind, name = cand.split(":", 1); tag = cand.replace(":", "_")
        gen_ollama(name, "Reply with: ok")
        for fn in sorted(os.listdir(OUT)):
            if not fn.startswith(tag + "__") or fn.endswith("__repair.json") or not fn.endswith("__r1.json"):
                continue
            rec = json.load(open(os.path.join(OUT, fn)))
            if rec.get("error") or rec.get("eval_v2", rec["eval"]).get("passed"):
                continue
            outf = os.path.join(OUT, fn.replace(".json", "__repair.json"))
            if os.path.exists(outf):
                continue
            task = json.load(open(os.path.join(HERE, "tasks", rec["task"], "task.json")))
            p = repair_prompt(task["prompt"], rec["response"], rec.get("eval_v2", rec["eval"]).get("log_tail", ""))
            g = gen_ollama(name, p)
            files = extract_files(g["text"])
            ev = evaluate(os.path.join(HERE, "tasks", rec["task"]), files) if files else \
                {"passed": False, "score": 0, "seconds": 0, "error_kind": "no_files", "log_tail": ""}
            out = {"cand": tag, "task": rec["task"], "difficulty": rec["difficulty"], "stage": "repair",
                   "gen": {k: v for k, v in g.items() if k != "text"}, "eval": ev, "response": g["text"]}
            json.dump(out, open(outf, "w"), indent=1, ensure_ascii=False)
            print(f"{tag:22s} {rec['task']:22s} repair gen={g['wall']:5.1f}s out={g['out_tokens']:5d} "
                  f"{ev.get('error_kind')} score={ev.get('score', 0):.2f} (before {rec.get("eval_v2", rec["eval"]).get("score", 0):.2f})", flush=True)
        urllib_free = None
if __name__ == "__main__":
    main()
