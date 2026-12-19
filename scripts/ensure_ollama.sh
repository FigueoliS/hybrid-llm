#!/usr/bin/env bash
# Sobe o Ollama (flash attention + KV q8) em segundo plano se ainda nao estiver rodando. Idempotente e silencioso.
curl -s -m 1 http://localhost:11434/api/tags >/dev/null 2>&1 && exit 0
command -v ollama >/dev/null || exit 0
OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 nohup ollama serve >/tmp/ollama-hybrid.log 2>&1 &
exit 0
