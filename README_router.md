# Roteador hibrido (local Ollama / cloud Claude)

`router.py` escolhe por prompt, sem chamar LLM, entre Ollama (`localhost:11434`) e `claude -p --model haiku`.

## Regras
- **Cloud**: prompt > 6000 chars; palavras como arquitetura, multi-arquivo, debug, bug sutil, race condition, revisao de seguranca, trade-offs; 3+ arquivos de codigo citados.
- **Local**: resumir, classificar, extrair, reescrever, formatar, Q&A simples, snippets/boilerplate, commit message, docstring, traducao; prompts curtos (<600 chars) sem sinais de complexidade.
- `--force local|cloud` ignora a heuristica.
- **Escalonamento**: resposta local vazia (ou JSON invalido com `--json`) ou erro do Ollama -> cai para cloud (`--no-escalate` desliga).

## Uso
```
python3 router.py "Resuma: ..." [--model qwen3.5:9b] [--force cloud] [--json] [--dry-run]
```
```python
from router import route
r = route("Escreva uma docstring...", force=None)
```
Cada chamada anexa uma linha em `results/router_log.jsonl` (route, model, wall_seconds, prompt_tokens, completion_tokens, tokens_per_second, cloud_tokens_avoided, escalated, cost_usd).
