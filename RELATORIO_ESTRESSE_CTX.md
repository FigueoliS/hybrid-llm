# Estresse da estratégia `ctx` (local → Claude com contexto da falha)

Segunda rodada do teste híbrido. A estratégia **`ctx`** foi a melhor em custo-benefício na primeira rodada (`RELATORIO_HIBRIDO.md`), então foi estressada: 3 execuções (T=0, T=0,4 seed 1, T=0,4 seed 2) e uma variante que **roteia antes de gerar** (`ctx_route`: tarefas de dificuldade declarada ≥ 4 vão direto ao Claude, sem tentativa local).

**Setup:** `qwen3:8b` local (RTX 5050 8 GB), Claude Haiku → Sonnet se o gate falhar; 12 apps Spring Boot 3.5 / Java 21, nota por testes JUnit ocultos; gate = testes; orçamento local 60 s; 1 rodada de reparo local; o Claude recebe a tentativa local e o log do build.
Políticas desta rodada: `h_ctx` (T=0), `ctx_t04_s1` e `ctx_t04_s2` (T=0,4), `ctx_route` (T=0 + roteamento por dificuldade). `cloud` é a linha de base (só nuvem).

## Tabela 1 - por politica (todas as tarefas, testes ocultos como oraculo da nota)

| Politica | Tarefas | 100% corretas | Score medio | Resolvidas local (sem nuvem) | Tempo total | Tokens saida nuvem | Tokens entrada nuvem | Custo |
|---|---|---|---|---|---|---|---|---|
| cloud | 12 | 12/12 | 100% | 0/12 | 493 s | 82,481 | 253,933 | $0.332 |
| h_tests | 12 | 12/12 | 100% | 2/12 | 1056 s | 74,817 | 284,586 | $0.220 |
| h_ctx | 12 | 12/12 | 100% | 2/12 | 1031 s | 66,769 | 144,335 | $0.128 |
| h_compile | 12 | 7/12 | 79% | 6/12 | 816 s | 46,492 | 154,711 | $0.156 |
| h_fast | 12 | 12/12 | 100% | 2/12 | 737 s | 75,007 | 390,243 | $0.234 |
| ctx_route | 12 | 12/12 | 100% | 2/12 | 617 s | 68,851 | 96,225 | $0.260 |
| ctx_t04_s1 | 12 | 12/12 | 100% | 2/12 | 1011 s | 64,279 | 120,000 | $0.222 |
| ctx_t04_s2 | 12 | 12/12 | 100% | 3/12 | 1029 s | 65,005 | 133,422 | $0.119 |

## Tabela 2 - tempo (s) e onde cada tarefa foi resolvida

| Tarefa | Dif | cloud | h_tests | h_ctx | h_compile | h_fast | ctx_route | ctx_t04_s1 | ctx_t04_s2 |
|---|---|---|---|---|---|---|---|---|---|
| discount_service | 1 | 16s C1 100% | 15s L1 100% | 17s L1 100% | 17s L1 100% | 17s L1 100% | 16s L1 100% | 16s L1 100% | 21s L1 100% |
| book_crud | 2 | 30s C1 100% | 67s L1x>L2x>C1 100% | 72s L1x>L2x>C1 100% | 76s L1x>L2x>C1 100% | 50s L1x>C1 100% | 77s L1x>L2x>C1 100% | 66s L1x>L2x>C1 100% | 77s L1x>L2x>C1 100% |
| validation_advice | 2 | 21s C1 100% | 63s L1x>L2x>C1 100% | 69s L1x>L2x>C1 100% | 44s L1x>L2 33% | 40s L1x>C1 100% | 66s L1x>L2x>C1 100% | 56s L1x>L2x>C1 100% | 43s L1x>L2 100% |
| bugfix_orders | 3 | 32s C1 100% | 89s L1x>L2x>C1 100% | 94s L1x>L2x>C1 100% | 29s L1 64% | 67s L1x>C1 100% | 94s L1x>L2x>C1 100% | 67s L1x>L2x>C1 100% | 85s L1x>L2x>C1 100% |
| jpa_queries | 3 | 20s C1 100% | 23s L1 100% | 23s L1 100% | 24s L1 100% | 24s L1 100% | 24s L1 100% | 23s L1 100% | 25s L1 100% |
| event_sourcing_account | 4 | 30s C1 100% | 86s L1x>L2x>C1 100% | 84s L1x>L2x>C1 100% | 88s L1x>L2x>C1 100% | 48s L1x>C1 100% | 35s C1 100% | 117s L1x>L2x>C1 100% | 108s L1x>L2x>C1 100% |
| order_state_machine | 4 | 57s C1 100% | 137s L1x>L2x>C1 100% | 129s L1x>L2x>C1 100% | 44s L1 57% | 69s L1x>C1 100% | 51s C1 100% | 114s L1x>L2x>C1 100% | 123s L1x>L2x>C1 100% |
| pagination_search | 4 | 59s C1 100% | 103s L1x>L2x>C1 100% | 102s L1x>L2x>C1 100% | 105s L1x>L2x>C1 100% | 70s L1x>C1 100% | 48s C1 100% | 142s L1x>L2x>C1 100% | 120s L1x>L2x>C1 100% |
| rate_limiter | 4 | 45s C1x>C2 100% | 98s L1x>L2x>C1x>C2 100% | 77s L1x>L2x>C1 100% | 100s L1x>L2x>C1x>C2 100% | 65s L1x>C1x>C2 100% | 25s C1 100% | 78s L1x>L2x>C1 100% | 80s L1x>L2x>C1 100% |
| cache_ttl_service | 5 | 70s C1x>C2 100% | 141s L1x>L2x>C1x>C2 100% | 135s L1x>L2x>C1x>C2 100% | 99s L1x>L2x>C1 90% | 106s L1x>C1x>C2 100% | 70s C1x>C2 100% | 121s L1x>L2x>C1x>C2 100% | 126s L1x>L2x>C1x>C2 100% |
| csv_import_service | 5 | 50s C1 100% | 124s L1x>L2x>C1 100% | 116s L1x>L2x>C1 100% | 67s L1x>L2 0% | 68s L1x>C1 100% | 45s C1 100% | 112s L1x>L2x>C1 100% | 113s L1x>L2x>C1 100% |
| inventory_concurrency | 5 | 63s C1 100% | 112s L1x>L2x>C1 100% | 113s L1x>L2x>C1 100% | 123s L1x>L2x>C1 100% | 112s L1x>C1x>C2 100% | 67s C1 100% | 99s L1x>L2x>C1 100% | 108s L1x>L2x>C1 100% |

(`x` = estagio falhou o gate; L=local, C1=Haiku, C2=Sonnet)

## Tabela 3 - motivos de escalonamento

| Politica | slow:budget | slow:tps | no_files | compile | test | resolvido no L1 | resolvido no L2 | resolvido C1 | precisou C2 |
|---|---|---|---|---|---|---|---|---|---|
| cloud | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 10 | 2 |
| h_tests | 0 | 0 | 0 | 16 | 6 | 2 | 0 | 8 | 2 |
| h_ctx | 0 | 0 | 0 | 15 | 6 | 2 | 0 | 9 | 1 |
| h_compile | 0 | 0 | 0 | 15 | 0 | 4 | 2 | 5 | 1 |
| h_fast | 1 | 0 | 0 | 10 | 2 | 2 | 0 | 7 | 3 |
| ctx_route | 0 | 0 | 0 | 3 | 4 | 2 | 0 | 9 | 1 |
| ctx_t04_s1 | 0 | 0 | 0 | 18 | 3 | 2 | 0 | 9 | 1 |
| ctx_t04_s2 | 0 | 0 | 0 | 17 | 3 | 2 | 1 | 8 | 1 |

## Tabela 4 - delta contra so-nuvem

| Politica | Tempo | Tokens saida nuvem | Tokens entrada nuvem | Custo | Score medio |
|---|---|---|---|---|---|
| cloud | +0% | +0% | +0% | +0% | 100% |
| h_tests | +114% | -9% | +12% | -34% | 100% |
| h_ctx | +109% | -19% | -43% | -62% | 100% |
| h_compile | +65% | -44% | -39% | -53% | 79% |
| h_fast | +49% | -9% | +54% | -30% | 100% |
| ctx_route | +25% | -17% | -62% | -22% | 100% |
| ctx_t04_s1 | +105% | -22% | -53% | -33% | 100% |
| ctx_t04_s2 | +109% | -21% | -47% | -64% | 100% |

## Tabela 5 - estabilidade da estrategia ctx (3 execucoes: T=0, T=0.4 seed 1, T=0.4 seed 2)

| Metrica | h_ctx | ctx_t04_s1 | ctx_t04_s2 | media | desvio |
|---|---|---|---|---|---|
| tarefas 100% corretas | 12 | 12 | 12 | 12 | 0 |
| resolvidas so no local | 2 | 2 | 3 | 2 | 0 |
| tempo total (s) | 1,031 | 1,011 | 1,029 | 1,024 | 9 |
| tokens saida nuvem | 66,769 | 64,279 | 65,005 | 65,351 | 1,046 |
| tokens entrada nuvem | 144,335 | 120,000 | 133,422 | 132,586 | 9,952 |
| precisou do Sonnet | 1 | 1 | 1 | 1 | 0 |
| custo US$ | 0.128 | 0.222 | 0.119 | 0.156 | 0.047 |

## Leitura
- **Precisão estável: 12/12 nas 4 execuções com `ctx`**, inclusive com amostragem (T=0,4). O gate por testes é o que garante isso; a variação fica no custo, não na nota.
- **Quem o local resolve é sempre o mesmo grupo:** `discount_service` e `jpa_queries` em todas as execuções; `validation_advice` só em uma (T=0,4 seed 2). As outras 9–10 tarefas dependem da nuvem.
- **O gargalo de tempo é a tentativa local fadada a falhar.** Com `ctx` puro o tempo é ~2,1× o de só nuvem. O reparo local (L2) foi inútil nesta rodada também.
- **Roteamento antes de gerar (`ctx_route`) é a melhor configuração:** 100% de precisão, **+25% de tempo** (contra +105–109% do `ctx` puro), **−62% de tokens de entrada** e −17% de saída contra só nuvem. Ele só tem sentido se a dificuldade é conhecida de antemão (rótulo, heurística ou um classificador barato); aqui foi a dificuldade declarada da tarefa.
- **Ainda é preciso o Sonnet** em `cache_ttl_service` em todas as execuções (o Haiku falha a compilação mesmo recebendo o log). Uma chamada ao Sonnet custa de 15× a 20× uma do Haiku e domina o custo em US$; por isso o custo oscila de US$ 0,12 a 0,26 entre execuções equivalentes (também varia com o estado do cache de prompt). **Compare tokens, não dólares.**
- **Economia de tokens de nuvem é real, mas moderada:** entre −17% e −22% na saída e entre −43% e −62% na entrada, sempre ao custo de tempo. O benefício vem sobretudo de o Claude receber o contexto da falha e errar menos vezes (menos chamadas ao Sonnet), não de o local resolver as tarefas.

## Recomendação
1. Roteie antes: classifique a tarefa e mande código difícil (concorrência, máquina de estados, relógio injetável, importação em lote) direto ao Haiku; deixe o local para o que ele resolve de fato.
2. Para o que ficar no local: 1 tentativa, orçamento de 25–60 s, gate por **testes do projeto**; se falhar, escalone ao Claude **com a tentativa e o log**.
3. Sem rodada de reparo local.
4. Para `cache_ttl_service`-like (dificuldade 5, estado compartilhado), já comece no Sonnet.

## Ressalvas
- 12 tarefas e 3 execuções por política: indica tendência e estabilidade, não é estatística robusta.
- Os testes ocultos são um oráculo do gate; em projeto real o gate depende dos seus testes.
- `ctx_route` usa a dificuldade que o autor das tarefas declarou, o que é uma vantagem que um roteador real precisa substituir por uma heurística.
- Tempos incluem builds Maven na mesma máquina; a atualização automática do binário `claude` interrompeu uma execução, que foi retomada (execução resumível, sem refazer tarefas já salvas).
- Custos em US$ vêm do `total_cost_usd` do CLI.
