# hybrid-llm: LLM local (Ollama) + Claude, medido de ponta a ponta

Benchmark e roteador para uma arquitetura **híbrida**: um modelo local tenta primeiro; o Claude assume quando o local é **lento** ou **não resolve**. Medimos velocidade, precisão (testes JUnit ocultos de apps Spring Boot) e uso de tokens/custo.

Hardware de teste: RTX 5050 8 GB, Ryzen 7 5800X, WSL2, Ollama 0.30.10. Modelos locais: `qwen3.5:4b`, `qwen3:8b`, `qwen3.5:9b`. Nuvem: Claude Haiku e Sonnet via `claude -p`.

## Conclusões em uma página
- Em tarefas simples de texto o local acerta 16/16 a 50–70 tok/s, com 0 token de nuvem.
- Em código Spring Boot (12 tarefas, dificuldade 1–5) o local sozinho resolve 2 de 12; o Claude resolve 12/12 (o Haiku erra a compilação em 2, o Sonnet cobre).
- A melhor estratégia foi **local → Claude com a tentativa e o log da falha** (`ctx`), com **roteamento prévio** de tarefas difíceis direto ao Claude: 100% de precisão, −62% de tokens de entrada na nuvem, −17% de saída, +25% de tempo contra só nuvem.
- Reparo local não ajudou; gate só de compilação economiza tokens mas entrega código errado (79%).

## Relatórios
| Arquivo | Conteúdo |
|---|---|
| `RELATORIO.md` | 8 tarefas simples, 4 modelos locais, nuvem × híbrido |
| `RELATORIO_SPRING.md` | 7 apps Spring Boot, 3 modelos locais × Haiku × Sonnet, cascatas simuladas |
| `RELATORIO_HIBRIDO.md` | arquitetura híbrida ao vivo, 5 políticas, 12 tarefas |
| `RELATORIO_ESTRESSE_CTX.md` | estresse da melhor estratégia: 3 execuções + roteamento prévio |

## Estrutura
```
router.py              roteador local/nuvem (heurística, fallback, log)
bench/                 8 tarefas simples + harness de velocidade
spring/
  tasks/<id>/          12 tarefas: prompt, arquivos dados, testes ocultos, referência
  template/            projeto Maven base (Spring Boot 3.5, Java 21)
  runner.py            compila e roda os testes ocultos (--verify valida referências)
  gen_bench.py         gera com candidato local/Claude e avalia
  hybrid_arch.py       arquitetura híbrida ao vivo (orçamento de tempo, gate, reparo, Claude)
  analyze*.py          tabelas dos relatórios
results/               dados brutos (respostas completas, notas, tempos, tokens)
```

## Como rodar
Requisitos: Python 3.10+, JDK 21+, Maven 3.9, Ollama, Claude Code CLI (`claude`).
```bash
ollama pull qwen3:8b
OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 ollama serve &
python3 spring/runner.py --verify                       # referências passam, vazio falha
python3 spring/hybrid_arch.py --policy cloud --local none                       # só nuvem
python3 spring/hybrid_arch.py --policy ctx --budget 60 --ctx                    # local -> Claude com contexto
python3 spring/hybrid_arch.py --policy ctx_route --budget 60 --ctx --skip-hard 4  # roteia difíceis direto
python3 spring/analyze_arch.py                          # gera results/arch_summary.md
```
`MVN=/caminho/mvn` define o Maven se não estiver no PATH.

## Commits
Padrão do projeto: **git-cz** (Conventional Commits). Ver a skill `figueolis-git-commits` em `FigueoliS/skils-figueolis`.

## Licença

MIT, veja [LICENSE](LICENSE). Qualquer pessoa pode baixar, testar e reutilizar; alterações no `master` só entram por Pull Request aprovado pela organização.
