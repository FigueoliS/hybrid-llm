# Arquitetura híbrida com escalonamento (local → Claude) — teste de estresse

**Hardware:** RTX 5050 8 GB, Ryzen 7 5800X, WSL2. **Local:** `qwen3:8b` (Ollama 0.30.10). **Nuvem:** Claude Haiku e, se o Haiku falhar, Sonnet.
**Carga:** 12 apps Spring Boot 3.5 / Java 21 (dificuldade 1–5; 5 tarefas novas, mais difíceis), nota por testes JUnit ocultos. Execução ao vivo ponta a ponta, 1 passada por política, temperatura 0.

## Arquitetura (`spring/hybrid_arch.py`)
```
tarefa → L1 local (streaming com orçamento) → gate → L2 reparo local (log do build) → gate
       → C1 Claude Haiku → gate → C2 Claude Sonnet
```
Gatilhos de escalonamento: **lentidão** (tempo > orçamento, taxa de tokens < 15 tok/s, ou > 4096 tokens), **sem arquivos extraíveis**, **erro de compilação** e **teste falhando**.
Políticas: `cloud` (só nuvem), `h_tests` (gate = testes, orçamento 60 s, com reparo), `h_ctx` (igual, mas o Claude recebe a tentativa local e o log), `h_compile` (gate = só compila), `h_fast` (orçamento 25 s, sem reparo).

## Tabela 1 - por politica (todas as tarefas, testes ocultos como oraculo da nota)

| Politica | Tarefas | 100% corretas | Score medio | Resolvidas local (sem nuvem) | Tempo total | Tokens saida nuvem | Tokens entrada nuvem | Custo |
|---|---|---|---|---|---|---|---|---|
| cloud | 12 | 12/12 | 100% | 0/12 | 493 s | 82,481 | 253,933 | $0.332 |
| h_tests | 12 | 12/12 | 100% | 2/12 | 1056 s | 74,817 | 284,586 | $0.220 |
| h_ctx | 12 | 12/12 | 100% | 2/12 | 1031 s | 66,769 | 144,335 | $0.128 |
| h_compile | 12 | 7/12 | 79% | 6/12 | 816 s | 46,492 | 154,711 | $0.156 |
| h_fast | 12 | 12/12 | 100% | 2/12 | 737 s | 75,007 | 390,243 | $0.234 |

## Tabela 2 - tempo (s) e onde cada tarefa foi resolvida

| Tarefa | Dif | cloud | h_tests | h_ctx | h_compile | h_fast |
|---|---|---|---|---|---|---|
| discount_service | 1 | 16s C1 100% | 15s L1 100% | 17s L1 100% | 17s L1 100% | 17s L1 100% |
| book_crud | 2 | 30s C1 100% | 67s L1x>L2x>C1 100% | 72s L1x>L2x>C1 100% | 76s L1x>L2x>C1 100% | 50s L1x>C1 100% |
| validation_advice | 2 | 21s C1 100% | 63s L1x>L2x>C1 100% | 69s L1x>L2x>C1 100% | 44s L1x>L2 33% | 40s L1x>C1 100% |
| bugfix_orders | 3 | 32s C1 100% | 89s L1x>L2x>C1 100% | 94s L1x>L2x>C1 100% | 29s L1 64% | 67s L1x>C1 100% |
| jpa_queries | 3 | 20s C1 100% | 23s L1 100% | 23s L1 100% | 24s L1 100% | 24s L1 100% |
| event_sourcing_account | 4 | 30s C1 100% | 86s L1x>L2x>C1 100% | 84s L1x>L2x>C1 100% | 88s L1x>L2x>C1 100% | 48s L1x>C1 100% |
| order_state_machine | 4 | 57s C1 100% | 137s L1x>L2x>C1 100% | 129s L1x>L2x>C1 100% | 44s L1 57% | 69s L1x>C1 100% |
| pagination_search | 4 | 59s C1 100% | 103s L1x>L2x>C1 100% | 102s L1x>L2x>C1 100% | 105s L1x>L2x>C1 100% | 70s L1x>C1 100% |
| rate_limiter | 4 | 45s C1x>C2 100% | 98s L1x>L2x>C1x>C2 100% | 77s L1x>L2x>C1 100% | 100s L1x>L2x>C1x>C2 100% | 65s L1x>C1x>C2 100% |
| cache_ttl_service | 5 | 70s C1x>C2 100% | 141s L1x>L2x>C1x>C2 100% | 135s L1x>L2x>C1x>C2 100% | 99s L1x>L2x>C1 90% | 106s L1x>C1x>C2 100% |
| csv_import_service | 5 | 50s C1 100% | 124s L1x>L2x>C1 100% | 116s L1x>L2x>C1 100% | 67s L1x>L2 0% | 68s L1x>C1 100% |
| inventory_concurrency | 5 | 63s C1 100% | 112s L1x>L2x>C1 100% | 113s L1x>L2x>C1 100% | 123s L1x>L2x>C1 100% | 112s L1x>C1x>C2 100% |

(`x` = estagio falhou o gate; L=local, C1=Haiku, C2=Sonnet)

## Tabela 3 - motivos de escalonamento

| Politica | slow:budget | slow:tps | no_files | compile | test | resolvido no L1 | resolvido no L2 | resolvido C1 | precisou C2 |
|---|---|---|---|---|---|---|---|---|---|
| cloud | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 10 | 2 |
| h_tests | 0 | 0 | 0 | 16 | 6 | 2 | 0 | 8 | 2 |
| h_ctx | 0 | 0 | 0 | 15 | 6 | 2 | 0 | 9 | 1 |
| h_compile | 0 | 0 | 0 | 15 | 0 | 4 | 2 | 5 | 1 |
| h_fast | 1 | 0 | 0 | 10 | 2 | 2 | 0 | 7 | 3 |

## Tabela 4 - delta contra so-nuvem

| Politica | Tempo | Tokens saida nuvem | Tokens entrada nuvem | Custo | Score medio |
|---|---|---|---|---|---|
| cloud | +0% | +0% | +0% | +0% | 100% |
| h_tests | +114% | -9% | +12% | -34% | 100% |
| h_ctx | +109% | -19% | -43% | -62% | 100% |
| h_compile | +65% | -44% | -39% | -53% | 79% |
| h_fast | +49% | -9% | +54% | -30% | 100% |

## Leitura dos resultados
- **Precisão:** todas as políticas com gate por testes terminam 12/12. `h_compile` cai para 79%: código que compila nem sempre está certo (`csv_import_service` 0%, `order_state_machine` 57%, `validation_advice` 33%).
- **O local resolve pouco:** só `discount_service` (dif. 1) e `jpa_queries` (dif. 3). Nas outras 10 ele gasta tempo antes de a nuvem assumir. **Por isso o híbrido é mais lento** (+49% a +114%).
- **O reparo local não funcionou com o gate por testes:** em `h_tests` e `h_ctx` o L2 resolveu 0 de 12. Só ajudou com o gate de compilação, e aí entregou código errado (2 casos). `h_fast`, sem reparo, é 30% mais rápido que `h_tests` com o mesmo resultado.
- **O gatilho de lentidão disparou 1 vez em 12** (`order_state_machine`, 25 s). O `qwen3:8b` quase nunca é lento (cerca de 50 tok/s); o problema é a correção, não a velocidade. O gatilho de lentidão pesa mais com modelos como o 9b (22 tok/s, 81% na GPU).
- **Melhor política: `h_ctx`.** Mandar ao Claude a tentativa local e o log deu −19% de tokens de saída, −43% de entrada e −62% de custo, ainda 12/12 (o Haiku fez menos tarefas passarem pelo Sonnet). Em compensação, o tempo é +109%.
- **Economia real de tokens de nuvem exige aceitar perda de precisão** (`h_compile`: −44% saída, 79%).
- **O Haiku sozinho falhou a compilação em 2 de 12** (`rate_limiter`, `cache_ttl_service`), e o Sonnet resolveu. Sonnet custa cerca de 15–20× mais por chamada, e isso domina o custo total de todas as políticas.

## Recomendação prática
1. Rotear **antes** de gerar: tarefa simples ou de consulta/texto vai para o local; código de dificuldade ≥ 4 (concorrência, máquina de estados, relógio injetável, importação) vai direto ao Haiku, sem passar pelo local.
2. Sem reparo local. Um único L1 com orçamento (25–60 s) e gate por **testes do projeto**; se falhar, escalonar com tentativa e log (`--ctx`).
3. Gate só de compilação é falsa economia.
4. Reduzir o overhead fixo do `claude -p` (~35 mil tokens de entrada por chamada) rende mais do que qualquer roteamento.

## Ressalvas
- 12 tarefas, 1 passada, temperatura 0: indica tendência, não estatística.
- O gate por testes usa os testes ocultos, ou seja, é um oráculo; na prática depende de o seu projeto ter testes.
- O custo em US$ vem do `total_cost_usd` do CLI e oscila com o estado do cache de prompt; compare tokens com mais confiança do que dólares.
- As tarefas rodaram em sequência, mas o Maven e o Ollama dividem a máquina; os tempos incluem builds.
- Os números de `cloud` (Haiku direto, com Sonnet se o gate falhar) são deste mesmo ciclo e podem diferir da rodada anterior.
- Dados brutos em `results/arch/*.json`; log em `results/arch.log`; análise em `spring/analyze_arch.py`.

