# Avaliação de modelos do InfoSUS

Métricas automáticas (as notas humanas entram com `--consolidar`).

| Modelo | k | Busca ok | Recusa indevida | Recusa sem evidência | Cita fonte | Citação inválida | Recusa correta (fora) | Mediana (s) | p95 (s) | Tokens prompt | Tokens gerados | Tokens/s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4:e2b | 3 | 89% | 0% | 50% | 94% | 6% | 100% | 4.7 | 5.6 | 1155 | 62 | 33.3 |
| gemma4:e4b | 3 | 89% | 0% | 50% | 100% | 6% | 100% | 10.4 | 18.2 | 1155 | 63 | 14.0 |
| qwen2.5:1.5b | 3 | 89% | 25% | 50% | 15% | 0% | 60% | 3.0 | 4.8 | 1303 | 117 | 80.9 |

**Legenda**
- *Busca ok*: entre as perguntas do escopo, % em que algum trecho recuperado contém a evidência do gabarito.
- *Recusa indevida*: entre as perguntas em que a busca trouxe a evidência, % respondidas com "não encontrei" (erro do modelo).
- *Recusa sem evidência*: entre as perguntas em que a busca NÃO trouxe a evidência, % recusadas (o certo; responder aqui é arriscado).
- *Cita fonte*: % das respostas (não recusadas) com referência [n].
- *Citação inválida*: % das respostas que citam um trecho inexistente (ex.: [38] com 3 trechos).
- *Recusa correta*: % das perguntas fora do escopo que foram recusadas.
- Tempo total = busca + anonimização + LLM. O aquecimento de cada modelo é descartado.
