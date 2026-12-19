# Teste de estresse Spring Boot — local (Ollama) vs Claude vs híbrido

Data: 2026-12-18 · RTX 5050 8 GB · Ryzen 7 5800X · 17 GB RAM (WSL2) · Spring Boot 3.5.16, JDK 25 (compilando em nível 21), Maven 3.9.16.

## Como o teste funciona
- **7 tarefas Spring Boot** de dificuldade 1 a 5: `discount_service`, `book_crud`, `validation_advice`, `jpa_queries`, `bugfix_orders`, `order_state_machine`, `inventory_concurrency` (concorrência).
- Cada modelo recebe só o enunciado. O código gerado é **compilado e testado de verdade** com JUnit/MockMvc/`@DataJpaTest`, usando **testes ocultos** (de 6 a 18 por tarefa). As soluções de referência passam em 100% dos testes.
- Precisão = fração dos testes ocultos que passam. "Compila" = o build não falhou na compilação.
- Candidatos: `qwen3.5:4b`, `qwen3:8b`, `qwen3.5:9b` (locais, `think=false`, temperatura 0, `num_ctx` 8192, máximo de 6144 tokens de saída) e Claude **Haiku** e **Sonnet** via `claude -p`.
- Os cenários híbridos são calculados **a partir das execuções reais** de cada etapa (local → reparo → Haiku), somando tempo, tokens e custo do que foi tentado.

## Veredito
1. **Modelos locais de até 9B no seu hardware não são confiáveis para Spring Boot.** Só 1 a 2 tarefas de 7 saíram 100% corretas, quase sempre as simples. A falha dominante é de compilação (imports esquecidos como `@Positive`, APIs inventadas). O Claude acertou **14/14** (Haiku e Sonnet).
2. **O melhor local para Java foi o `qwen3:8b`**: 2/7, o mais rápido e o mais econômico em tokens. Isso **corrige a recomendação do relatório anterior**: o `qwen3.5:4b` continua melhor para tarefas simples de texto, mas aqui ele só acertou 1/7. Ele divagou: estourou o limite de 6144 tokens em `order_state_machine` e gastou 4455 em `bugfix_orders`. O `qwen3.5:9b` foi o pior: 1/7, só 81% na GPU, e levou 301 s numa tarefa.
3. **O híbrido economiza tokens de nuvem, mas custa tempo ou precisão.**
   - Com o **portão por testes** (só aceita o código local se passar nos testes), a precisão fica em 100%. Mas só 1 a 2 tarefas de 7 ficam locais. A economia de tokens de nuvem é de 5% a 28%, e o tempo total **dobra** (de 284 s para 571–741 s), porque cada tentativa local falha antes do Claude assumir.
   - Com o **portão só por compilação** (mais barato, sem testes), a economia chega a 56% da saída e 72% da entrada na nuvem. Mas a precisão cai: 4 a 5 tarefas de 7 ficam 100% corretas. Código que compila nem sempre está certo.
4. **Sonnet foi o mais rápido e o mais enxuto em saída** (89 s e 12,8 mil tokens, contra 167 s e 35,6 mil do Haiku). Foi também o mais caro: US$ 0,86 contra US$ 0,055 pelas 7 tarefas, conforme o `total_cost_usd` do CLI. O Haiku é divagador, e isso aumenta seus tokens de saída.
5. **O overhead de entrada da nuvem é enorme**: cada chamada do `claude -p` carrega ~35 mil tokens de entrada, mais de 99,9% vindos do cache (prompt de sistema, ferramentas, MCPs e skills da sua configuração). Em volume, esse overhead pesa mais que as tarefas em si.

## Resultados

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
## Leitura dos resultados
- **Auto-reparo local (Tabela 5)** ajudou pouco: recuperou parcialmente 3 casos (`bugfix_orders` 0→55% no 4b, `order_state_machine` 0→57% e `validation_advice` 0→33% no 8b), mas nenhum virou 100%. Compensa quando o build falhou por poucos erros; não compensa quando o modelo errou o desenho.
- **Estratégia prática recomendada**: use o local (`qwen3:8b` para Java) com portão por **compilação + os testes do próprio projeto** e escale para o Claude quando falhar. Para tarefas sem testes, considere que o portão por compilação deixa passar código errado (aqui, perda de 18% a 21% na precisão média).
- Para economizar tokens de nuvem **sem perder tempo**, o ganho mais barato é reduzir o overhead de ~35 mil tokens por chamada (menos MCPs/skills no uso por script), não só desviar tarefas para o local.

## Ressalvas
- **Amostra pequena**: 7 tarefas, 1 passada por candidato, temperatura 0. É um indicador forte de tendência, não estatística.
- **O portão por testes usa os testes ocultos como oráculo.** Na prática você só tem isso se o projeto tiver testes. O portão por compilação é o caso realista sem testes.
- **Extrator tolerante**: 5 respostas locais vieram em formato fora do pedido (`// File:` fora do bloco, ou sem cabeçalho). Inferi o caminho pelo `package` e pelo nome do tipo e reavaliei, para não punir formato. Com o extrator estrito, os modelos locais pontuariam ainda menos.
- O reparo local e as rodadas do Claude rodaram **em paralelo**, então os tempos de build podem ter pequena interferência. Os tempos de geração local dependem da GPU e foram pouco afetados.
- `qwen3.5:9b` roda só 81% na GPU (8 GB), o que explica boa parte da lentidão. `gemma4:e4b` segue indisponível (bug do Ollama 0.30.10).
- Custos em US$ são os reportados pelo CLI (`total_cost_usd`).

## Arquivos
`spring/{template,tasks,runner.py,extract2.py,gen_bench.py,repair_bench.py,analyze.py}` · dados brutos por execução em `results/spring/*.json` (com a resposta completa de cada modelo) · tabelas em `results/spring_summary.md`
Reproduzir: `python3 spring/runner.py --verify` · `python3 spring/gen_bench.py --cands ollama:qwen3:8b,claude:haiku` · `python3 spring/analyze.py`
