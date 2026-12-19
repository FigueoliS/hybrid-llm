### Tabela 1 — Precisão por tarefa (fração dos testes ocultos que passam; ✅ = 100%)

| Tarefa (dif.) | ollama_qwen3.5_4b | ollama_qwen3_8b | ollama_qwen3.5_9b | claude_haiku | claude_sonnet |
|---|---|---|---|---|---|
| discount_service (1) | 72% | ✅ | ✅ | ✅ | ✅ |
| book_crud (2) | ❌ compile | ❌ compile | ❌ compile | ✅ | ✅ |
| validation_advice (2) | ❌ compile | ❌ compile | ❌ compile | ✅ | ✅ |
| jpa_queries (3) | ✅ | ✅ | ❌ compile | ✅ | ✅ |
| bugfix_orders (3) | ❌ test | 64% | ❌ compile | ✅ | ✅ |
| order_state_machine (4) | ❌ compile | ❌ compile | ❌ compile | ✅ | ✅ |
| inventory_concurrency (5) | ❌ compile | ❌ compile | ❌ compile | ✅ | ✅ |

### Tabela 2 — Resumo por candidato (1 passada, 7 tarefas)

| Candidato | Tarefas 100% | Score médio | Compila | Tempo de geração total | Tokens saída | Tokens entrada (total/cache) | Custo US$ |
|---|---|---|---|---|---|---|---|
| ollama_qwen3.5_4b | 1/7 | 25% | 3/7 | 246 s | 15,497 | 4,719 / 0 | 0.000 |
| ollama_qwen3_8b | 2/7 | 38% | 3/7 | 102 s | 4,594 | 4,595 / 0 | 0.000 |
| ollama_qwen3.5_9b | 1/7 | 14% | 1/7 | 511 s | 10,183 | 4,719 / 0 | 0.000 |
| claude_haiku | 7/7 | 100% | 7/7 | 167 s | 35,634 | 246,847 / 246,833 | 0.055 |
| claude_sonnet | 7/7 | 100% | 7/7 | 89 s | 12,758 | 247,591 / 247,577 | 0.860 |

### Tabela 3 — Velocidade de geração (s por tarefa) e vazão local

| Tarefa | ollama_qwen3.5_4b | ollama_qwen3_8b | ollama_qwen3.5_9b | claude_haiku | claude_sonnet |
|---|---|---|---|---|---|
| discount_service | 13 | 9 | 38 | 14 | 10 |
| book_crud | 19 | 17 | 17 | 20 | 13 |
| validation_advice | 13 | 13 | 30 | 12 | 10 |
| jpa_queries | 10 | 9 | 20 | 10 | 8 |
| bugfix_orders | 69 | 14 | 32 | 22 | 9 |
| order_state_machine | 96 | 27 | 301 | 41 | 22 |
| inventory_concurrency | 25 | 13 | 74 | 49 | 17 |

- `ollama_qwen3.5_4b`: média 65.8 tok/s

- `ollama_qwen3_8b`: média 48.5 tok/s

- `ollama_qwen3.5_9b`: média 20.1 tok/s

### Tabela 4 — Híbrido (cascata local → [reparo] → Claude Haiku), 7 tarefas

Tempo = geração + build/teste de tudo que foi tentado. Tokens de nuvem só contam as tarefas escaladas.

| Estratégia | Resolvidas local | Escaladas | Tarefas 100% | Score médio | Tempo total | Tokens nuvem (saída) | Tokens nuvem (entrada c/ cache) | Custo US$ |
|---|---|---|---|---|---|---|---|---|
| A. Só Haiku | 0/7 | 7 | 7/7 | 100% | 284 s | 35,634 | 246,847 | 0.055 |
| B. 4b → Haiku (portão = testes) | 1/7 | 6 | 7/7 | 100% | 571 s | 33,660 | 211,695 | 0.049 |
| C. 4b → reparo → Haiku (portão = testes) | 1/7 | 6 | 7/7 | 100% | 741 s | 33,660 | 211,695 | 0.049 |
| D. 8b → reparo → Haiku (portão = testes) | 2/7 | 5 | 7/7 | 100% | 593 s | 31,397 | 176,689 | 0.041 |
| E. 4b → reparo → Haiku (portão = só compila) | 3/7 | 4 | 5/7 | 82% | 624 s | 27,311 | 140,810 | 0.034 |
| F. 8b → reparo → Haiku (portão = só compila) | 5/7 | 2 | 4/7 | 79% | 432 s | 15,575 | 70,220 | 0.018 |

### Tabela 5 — Auto-reparo local (1 rodada com o log do build)

| Candidato | Tarefa | Antes | Depois |
|---|---|---|---|
| ollama_qwen3.5_4b | book_crud | 0% (compile) | 0% (compile) |
| ollama_qwen3.5_4b | bugfix_orders | 0% (test) | 55% (test) |
| ollama_qwen3.5_4b | discount_service | 72% (test) | 72% (test) |
| ollama_qwen3.5_4b | inventory_concurrency | 0% (compile) | 0% (compile) |
| ollama_qwen3.5_4b | order_state_machine | 0% (compile) | 0% (compile) |
| ollama_qwen3.5_4b | validation_advice | 0% (compile) | 0% (compile) |
| ollama_qwen3_8b | book_crud | 0% (compile) | 0% (compile) |
| ollama_qwen3_8b | bugfix_orders | 64% (test) | 64% (test) |
| ollama_qwen3_8b | inventory_concurrency | 0% (compile) | 0% (compile) |
| ollama_qwen3_8b | order_state_machine | 0% (compile) | 57% (test) |
| ollama_qwen3_8b | validation_advice | 0% (compile) | 33% (test) |