# Avaliação de modelos do InfoSUS

Métricas automáticas (as notas humanas entram com `--consolidar`).

| Modelo | k | Busca ok | Recusa indevida | Cita fonte | Recusa correta (fora) | Mediana (s) | p95 (s) | Tokens prompt | Tokens gerados | Tokens/s |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma4:e2b | 2 | 78% | 0% | 94% | 100% | 3.3 | 4.7 | 738 | 62 | 35.8 |
| gemma4:e2b | 3 | 83% | 0% | 94% | 100% | 2.8 | 3.8 | 1072 | 63 | 34.8 |
| gemma4:e4b | 2 | 78% | 17% | 100% | 100% | 6.1 | 8.9 | 738 | 54 | 18.0 |
| gemma4:e4b | 3 | 83% | 11% | 100% | 100% | 5.9 | 9.4 | 1072 | 59 | 16.1 |
| qwen3.5:4b | 2 | 78% | 11% | 81% | 100% | 7.1 | 10.2 | 735 | 83 | 21.8 |
| qwen3.5:4b | 3 | 83% | 6% | 88% | 100% | 9.9 | 13.7 | 1064 | 85 | 19.5 |
| qwen3.5:9b | 2 | 78% | 17% | 87% | 100% | 12.2 | 21.6 | 735 | 72 | 12.2 |
| qwen3.5:9b | 3 | 83% | 22% | 86% | 100% | 13.8 | 19.1 | 1064 | 73 | 12.9 |

**Legenda**
- *Busca ok*: entre as perguntas do escopo, % em que algum trecho recuperado contém a evidência do gabarito.
- *Recusa indevida*: % de perguntas do escopo respondidas com "não encontrei".
- *Cita fonte*: % das respostas (não recusadas) com referência [n].
- *Recusa correta*: % das perguntas fora do escopo que foram recusadas.
- Tempo total = busca + anonimização + LLM. O aquecimento de cada modelo é descartado.
