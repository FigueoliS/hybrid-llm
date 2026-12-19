import json, glob, os, collections
OUT="results/spring"; T=["discount_service","book_crud","validation_advice","jpa_queries","bugfix_orders","order_state_machine","inventory_concurrency"]
R={}; REP={}
for f in glob.glob(OUT+"/*.json"):
    r=json.load(open(f)); b=os.path.basename(f)
    if r.get("error"): continue
    if b.endswith("__repair.json"): REP[(r["cand"],r["task"])]=r
    else: R[(r["cand"],r["task"])]=r
ev=lambda r: r.get("eval_v2") or r["eval"]
def cloud_tok(g): return g["in_tokens"]+g["cache_read"]+g["cache_create"]
C=["ollama_qwen3.5_4b","ollama_qwen3_8b","ollama_qwen3.5_9b","claude_haiku","claude_sonnet"]
out=[]
out.append("### Tabela 1 — Precisão por tarefa (fração dos testes ocultos que passam; ✅ = 100%)\n")
out.append("| Tarefa (dif.) | "+" | ".join(C)+" |\n|---|"+"---|"*len(C))
dif={t:R[(C[3],t)]["difficulty"] for t in T}
for t in T:
    row=[]
    for c in C:
        r=R.get((c,t)); 
        if not r: row.append("—"); continue
        e=ev(r); s=e.get("score",0)
        row.append("✅" if e.get("passed") else (f"{s:.0%}" if s else f"❌ {e.get('error_kind')}"))
    out.append(f"| {t} ({dif[t]}) | "+" | ".join(row)+" |")
out.append("\n### Tabela 2 — Resumo por candidato (1 passada, 7 tarefas)\n")
out.append("| Candidato | Tarefas 100% | Score médio | Compila | Tempo de geração total | Tokens saída | Tokens entrada (total/cache) | Custo US$ |\n|---|---|---|---|---|---|---|---|")
S={}
for c in C:
    rs=[R[(c,t)] for t in T if (c,t) in R]
    ok=sum(bool(ev(r).get("passed")) for r in rs); sc=sum(ev(r).get("score",0) for r in rs)/len(rs)
    comp=sum(ev(r).get("error_kind") not in ("compile","no_files") for r in rs)
    gw=sum(r["gen"]["wall"] for r in rs); ot=sum(r["gen"]["out_tokens"] for r in rs)
    it=sum(cloud_tok(r["gen"]) for r in rs); ca=sum(r["gen"]["cache_read"]+r["gen"]["cache_create"] for r in rs)
    cost=sum(r["gen"]["cost_usd"] for r in rs); S[c]=dict(ok=ok,sc=sc,gw=gw,ot=ot,cost=cost)
    out.append(f"| {c} | {ok}/7 | {sc:.0%} | {comp}/7 | {gw:.0f} s | {ot:,} | {it:,} / {ca:,} | {cost:.3f} |")
out.append("\n### Tabela 3 — Velocidade de geração (s por tarefa) e vazão local\n")
out.append("| Tarefa | "+" | ".join(C)+" |\n|---|"+"---|"*len(C))
for t in T:
    out.append(f"| {t} | "+" | ".join(f"{R[(c,t)]['gen']['wall']:.0f}" if (c,t) in R else "—" for c in C)+" |")
for c in C[:3]:
    rs=[R[(c,t)]["gen"] for t in T if (c,t) in R and R[(c,t)]["gen"].get("tok_s")]
    out.append(f"\n- `{c}`: média {sum(g['tok_s'] for g in rs)/len(rs):.1f} tok/s")
# Cascades
def cascade(local, repair, gate):
    """gate='tests': escalate unless 100% pass. gate='compile': escalate only if not compiled."""
    rows=[]
    for t in T:
        l=R[(local,t)]; el=ev(l); time=l["gen"]["wall"]+el.get("seconds",0); cin=cout=0; cost=0.0; stage="local"; final=el
        okf=(lambda e: e.get("passed")) if gate=="tests" else (lambda e: e.get("error_kind") not in ("compile","no_files","timeout"))
        lo,li=l["gen"]["out_tokens"],l["gen"]["in_tokens"]
        if not okf(el) and repair and (local,t) in REP:
            rp=REP[(local,t)]; e2=rp["eval"]; time+=rp["gen"]["wall"]+e2.get("seconds",0); lo+=rp["gen"]["out_tokens"]; li+=rp["gen"]["in_tokens"]; stage="local+reparo"; final=e2
            el=e2
        if not okf(el):
            h=R[("claude_haiku",t)]; time+=h["gen"]["wall"]+ev(h).get("seconds",0); cin=cloud_tok(h["gen"]); cout=h["gen"]["out_tokens"]; cost=h["gen"]["cost_usd"]; stage="nuvem"; final=ev(h)
        rows.append(dict(t=t,stage=stage,time=time,cin=cin,cout=cout,cost=cost,lo=lo,li=li,score=final.get("score",0),ok=bool(final.get("passed"))))
    return rows
out.append("\n### Tabela 4 — Híbrido (cascata local → [reparo] → Claude Haiku), 7 tarefas\n")
out.append("Tempo = geração + build/teste de tudo que foi tentado. Tokens de nuvem só contam as tarefas escaladas.\n")
out.append("| Estratégia | Resolvidas local | Escaladas | Tarefas 100% | Score médio | Tempo total | Tokens nuvem (saída) | Tokens nuvem (entrada c/ cache) | Custo US$ |\n|---|---|---|---|---|---|---|---|---|")
def line(name,rows):
    loc=sum(r["stage"]!="nuvem" for r in rows)
    out.append(f"| {name} | {loc}/7 | {7-loc} | {sum(r['ok'] for r in rows)}/7 | {sum(r['score'] for r in rows)/7:.0%} | {sum(r['time'] for r in rows):.0f} s | {sum(r['cout'] for r in rows):,} | {sum(r['cin'] for r in rows):,} | {sum(r['cost'] for r in rows):.3f} |")
H=collections.OrderedDict()
H["A. Só Haiku"]=[dict(t=t,stage="nuvem",time=R[("claude_haiku",t)]["gen"]["wall"]+ev(R[("claude_haiku",t)]).get("seconds",0),cin=cloud_tok(R[("claude_haiku",t)]["gen"]),cout=R[("claude_haiku",t)]["gen"]["out_tokens"],cost=R[("claude_haiku",t)]["gen"]["cost_usd"],score=1,ok=True) for t in T]
H["B. 4b → Haiku (portão = testes)"]=cascade("ollama_qwen3.5_4b",False,"tests")
H["C. 4b → reparo → Haiku (portão = testes)"]=cascade("ollama_qwen3.5_4b",True,"tests")
H["D. 8b → reparo → Haiku (portão = testes)"]=cascade("ollama_qwen3_8b",True,"tests")
H["E. 4b → reparo → Haiku (portão = só compila)"]=cascade("ollama_qwen3.5_4b",True,"compile")
H["F. 8b → reparo → Haiku (portão = só compila)"]=cascade("ollama_qwen3_8b",True,"compile")
for k,v in H.items(): line(k,v)
out.append("\n### Tabela 5 — Auto-reparo local (1 rodada com o log do build)\n")
out.append("| Candidato | Tarefa | Antes | Depois |\n|---|---|---|---|")
for (c,t),rp in sorted(REP.items()):
    out.append(f"| {c} | {t} | {ev(R[(c,t)]).get('score',0):.0%} ({ev(R[(c,t)]).get('error_kind')}) | {rp['eval'].get('score',0):.0%} ({rp['eval'].get('error_kind')}) |")
open("results/spring_summary.md","w").write("\n".join(out)); print("\n".join(out))
