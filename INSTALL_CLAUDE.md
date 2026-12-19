# Usar a arquitetura híbrida em todo `claude`

1. `claude mcp add --scope user local-llm -- python3 $PWD/mcp_local/server.py`
2. Hook `SessionStart` em `~/.claude/settings.json` chamando `scripts/ensure_ollama.sh` (sobe o Ollama com flash attention e KV q8).
3. Seção "Arquitetura híbrida" em `~/.claude/CLAUDE.md`: delega tarefas simples ao `local_llm` e as difíceis ficam com o Claude.

Variáveis: `HYBRID_MODEL` (qwen3:8b), `HYBRID_BUDGET_S` (60), `HYBRID_MIN_TPS` (8). Log em `results/mcp_log.jsonl`.
Desfazer: `claude mcp remove local-llm` e remover o hook/seção acima.
