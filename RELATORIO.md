# Solução híbrida LLM local (Ollama) + Claude — relatório de testes

Data: 2026-12-18 · Hardware real medido no WSL2: **RTX 5050 8 GB**, **Ryzen 7 5800X** (não 7800), **17 GB de RAM visíveis** (não 22). Ollama 0.30.10, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, contexto 4096, temperatura 0, `think=false`.

## 1. Modelos locais testados (8 tarefas × 2 execuções, após warm-up)

| Modelo | Acertos | tok/s (geração) | tok/s (prompt) | Tempo médio/tarefa | % na GPU | VRAM |
|---|---|---|---|---|---|---|
| **qwen3.5:4b** | 16/16 | **69,3** | 1268 | 1,5 s | 100% | 3,7 GB |
| qwen3:8b | 16/16 | 51,4 | 2070 | 1,5 s | 100% | 6,1 GB |
| qwen3.5:9b | 16/16 | 22,9 | 645 | 3,2 s | **81%** (parte vai pra CPU) | 5,8 GB |
| gemma4:e4b | falhou | — | — | — | — | — |

- **Vencedor para o seu hardware: `qwen3.5:4b`.** Mesma taxa de acerto, 3x mais rápido que o 9b, e sobra VRAM para contexto maior.
- `qwen3.5:9b` não cabe inteiro na GPU com folga; o transbordo para CPU derruba a velocidade.
- `qwen3:8b` é a alternativa se você quiser mais "capacidade" mantendo 100% GPU.
- `gemma4:e4b` dá erro 500 no Ollama 0.30.10 (`Gemma4Assistant requires ctx_other`), mesmo sem as flags de flash attention. Bug da versão, não do hardware. Vale retestar após atualizar o Ollama.

## 2. Híbrido vs só nuvem (mesmas 8 tarefas, 1 passada, Claude Haiku como nuvem)

| Cenário | Tempo total | Acertos | Tokens de entrada na nuvem | Tokens de saída na nuvem | Custo |
|---|---|---|---|---|---|
| Só Claude (Haiku) | 54,4 s | 8/8 | 233.194 | 1.180 | US$ 0,031 |
| Híbrido (`qwen3.5:4b` local) | **13,6 s** | 8/8 | **0** | **0** | **US$ 0** |

No híbrido, as 8 tarefas foram resolvidas localmente (entrada 649 + saída 416 tokens, todos locais). Tempo cerca de **4x menor** e **100% dos tokens de nuvem evitados** neste conjunto.

### Ressalvas importantes
- **Os 233 mil tokens de entrada na nuvem são quase todos overhead fixo**: cada `claude -p` carrega ~29 mil tokens (prompt de sistema, ferramentas, MCPs e skills da sua configuração), em sua maioria lidos do cache. As tarefas em si têm poucas centenas de tokens. A economia real depende desse overhead. Reduzi-lo (menos MCPs/skills no uso por script) também baixaria o custo da nuvem.
- **Amostra pequena**: 8 tarefas simples, 1 passada na comparação híbrido/nuvem. Serve como indicação, não como estatística.
- **A tarefa "difícil" passou localmente**, mas o roteador a mandou para o local por heurística (não detectou como difícil). O fallback só escala quando a resposta é vazia ou inválida (ex.: JSON quebrado). **Ele não detecta resposta errada.** Para trabalho crítico, use `--force cloud`.
- Haiku foi o modelo de nuvem. Com Sonnet/Opus o custo e a latência da nuvem seriam maiores, e a vantagem do híbrido aumentaria.

## 3. Problemas encontrados e corrigidos durante o teste
1. **Primeira execução do híbrido ficou lenta (até 66 s/tarefa, 1,3k–4k tokens)**: o roteador não desligava o modo *thinking* do Qwen3.5; respostas vazias disparavam escalonamento desnecessário. Corrigido com `think:false`, `temperature 0`, `num_ctx 4096`. A execução com o defeito está preservada em `results/compare_run1_think_on.json`.
2. `bench_local.py` executava `main()` ao ser importado; adicionado guard `__main__`.

## 4. Como usar

```bash
cd ~/hybrid-llm
OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 ollama serve &   # se não estiver rodando

python3 router.py "Resuma: ..."                       # roteia automaticamente
python3 router.py "..." --force cloud                 # força Claude
python3 router.py "..." --model qwen3:8b              # troca o modelo local
python3 router.py "..." --dry-run                     # só mostra a rota

python3 bench/bench_local.py --models qwen3.5:4b,qwen3:8b --runs 2   # velocidade local
python3 bench/compare.py qwen3.5:4b                                  # nuvem vs híbrido
```

Regras de roteamento e log (`results/router_log.jsonl`) estão em `README_router.md`.

## 5. Recomendação
- Modelo local padrão: **`qwen3.5:4b`** (rápido, 3,7 GB, cabe com folga). Já definido como `DEFAULT_MODEL` em `router.py`.
- Local para: resumo, classificação, extração, commit message, docstring, tradução, snippets pequenos.
- Nuvem para: raciocínio multi-arquivo, arquitetura, depuração sutil, revisão de segurança, contexto longo.

## Arquivos
`router.py`, `README_router.md`, `bench/{tasks.json,bench_local.py,compare.py}`, `results/{local_main.json,compare.json,compare_run1_think_on.json}`
