#!/usr/bin/env python3
"""Resume results/arch/*.json em results/arch_summary.md"""
import glob, json, os, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = collections.defaultdict(dict)
for f in glob.glob(os.path.join(ROOT, "results", "arch", "*.json")):
    d = json.load(open(f)); R[d["policy"]][d["task"]] = d
order = [p for p in ["cloud", "h_tests", "h_ctx", "h_compile", "h_fast", "ctx_route", "ctx_t04_s1", "ctx_t04_s2"] if p in R]
tasks = sorted({t for p in R.values() for t in p}, key=lambda t: (next(iter(R[order[0]].values())) and R[order[0]].get(t, {}).get("difficulty", 9), t))
L = []
L.append("## Tabela 1 - por politica (todas as tarefas, testes ocultos como oraculo da nota)\n")
L.append("| Politica | Tarefas | 100% corretas | Score medio | Resolvidas local (sem nuvem) | Tempo total | Tokens saida nuvem | Tokens entrada nuvem | Custo |")
L.append("|---|---|---|---|---|---|---|---|---|")
for p in order:
    v = list(R[p].values()); n = len(v)
    full = sum(1 for x in v if x["final_passed"]); avg = sum(x["final_score"] for x in v) / n
    loc = sum(1 for x in v if x["claude_out"] == 0 and x["claude_in"] == 0)
    L.append(f"| {p} | {n} | {full}/{n} | {avg:.0%} | {loc}/{n} | {sum(x['total_s'] for x in v):.0f} s | "
             f"{sum(x['claude_out'] for x in v):,} | {sum(x['claude_in'] for x in v):,} | ${sum(x['cost_usd'] for x in v):.3f} |")
L.append("\n## Tabela 2 - tempo (s) e onde cada tarefa foi resolvida\n")
L.append("| Tarefa | Dif | " + " | ".join(order) + " |")
L.append("|---|---|" + "---|" * len(order))
for t in tasks:
    row = []
    dif = ""
    for p in order:
        x = R[p].get(t)
        if not x: row.append("-"); continue
        dif = x["difficulty"]
        path = ">".join(s["stage"] + ("" if s["reason"] == "ok" else "x") for s in x["stages"])
        row.append(f"{x['total_s']:.0f}s {path} {x['final_score']:.0%}")
    L.append(f"| {t} | {dif} | " + " | ".join(row) + " |")
L.append("\n(`x` = estagio falhou o gate; L=local, C1=Haiku, C2=Sonnet)\n")
L.append("## Tabela 3 - motivos de escalonamento\n")
L.append("| Politica | slow:budget | slow:tps | no_files | compile | test | resolvido no L1 | resolvido no L2 | resolvido C1 | precisou C2 |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for p in order:
    c = collections.Counter()
    for x in R[p].values():
        for s in x["stages"]:
            r = s["reason"]
            if r == "ok": continue
            c["slow:budget" if r.startswith("slow:budget") else "slow:tps" if r.startswith("slow:tps") else
              "no_files" if r == "no_files" else "compile" if r == "compile" else "test"] += 1
        c["res_" + str(x["resolved_at"])] += 1
    L.append(f"| {p} | {c['slow:budget']} | {c['slow:tps']} | {c['no_files']} | {c['compile']} | {c['test']} | "
             f"{c['res_L1']} | {c['res_L2']} | {c['res_C1']} | {c['res_C2']} |")
if "cloud" in R:
    b = R["cloud"]; bt = sum(x["total_s"] for x in b.values()); bo = sum(x["claude_out"] for x in b.values())
    bi = sum(x["claude_in"] for x in b.values()); bc = sum(x["cost_usd"] for x in b.values())
    L.append("\n## Tabela 4 - delta contra so-nuvem\n")
    L.append("| Politica | Tempo | Tokens saida nuvem | Tokens entrada nuvem | Custo | Score medio |")
    L.append("|---|---|---|---|---|---|")
    for p in order:
        v = list(R[p].values())
        t = sum(x["total_s"] for x in v); o = sum(x["claude_out"] for x in v)
        i = sum(x["claude_in"] for x in v); c = sum(x["cost_usd"] for x in v)
        L.append(f"| {p} | {t / bt - 1:+.0%} | {o / bo - 1:+.0%} | {i / bi - 1:+.0%} | {c / bc - 1:+.0%} | "
                 f"{sum(x['final_score'] for x in v) / len(v):.0%} |")
ctxr = [p for p in ["h_ctx", "ctx_t04_s1", "ctx_t04_s2"] if p in R]
if len(ctxr) > 1:
    import statistics as st
    L.append("\n## Tabela 5 - estabilidade da estrategia ctx (3 execucoes: T=0, T=0.4 seed 1, T=0.4 seed 2)\n")
    L.append("| Metrica | " + " | ".join(ctxr) + " | media | desvio |")
    L.append("|---|" + "---|" * (len(ctxr) + 2))
    def met(p):
        v = list(R[p].values())
        return {"tarefas 100% corretas": sum(x["final_passed"] for x in v),
                "resolvidas so no local": sum(1 for x in v if x["claude_out"] == 0 and x["claude_in"] == 0),
                "tempo total (s)": sum(x["total_s"] for x in v),
                "tokens saida nuvem": sum(x["claude_out"] for x in v),
                "tokens entrada nuvem": sum(x["claude_in"] for x in v),
                "precisou do Sonnet": sum(1 for x in v if x["resolved_at"] == "C2"),
                "custo US$": sum(x["cost_usd"] for x in v)}
    M = {p: met(p) for p in ctxr}
    for k in M[ctxr[0]]:
        vals = [M[p][k] for p in ctxr]
        f = (lambda x: f"{x:.3f}") if k.startswith("custo") else (lambda x: f"{x:,.0f}")
        L.append(f"| {k} | " + " | ".join(f(x) for x in vals) + f" | {f(st.mean(vals))} | {f(st.pstdev(vals))} |")
open(os.path.join(ROOT, "results", "arch_summary.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
