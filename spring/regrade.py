import json, os, sys, glob
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from runner import evaluate, extract_files as old_extract
from extract2 import extract_files as new_extract
OUT=os.path.join(os.path.dirname(HERE),"results","spring")
n=0
for f in sorted(glob.glob(OUT+"/*.json")):
    r=json.load(open(f))
    if "response" not in r or r.get("eval_v2") or r.get("error"): continue
    new=new_extract(r["response"]); old=old_extract(r["response"])
    r["n_files_v2"]=len(new)
    if new==old: r["eval_v2"]=r["eval"]
    else:
        r["eval_strict"]=r["eval"]
        r["eval_v2"]=evaluate(os.path.join(HERE,"tasks",r["task"]),new) if new else \
            {"passed":False,"score":0,"seconds":0,"error_kind":"no_files","log_tail":"","compiled":False}
        n+=1; print(os.path.basename(f), "strict",r["eval_strict"].get("error_kind"),"->",r["eval_v2"].get("error_kind"),round(r["eval_v2"].get("score",0),2),flush=True)
    json.dump(r,open(f,"w"),indent=1,ensure_ascii=False)
print("regraded",n)
