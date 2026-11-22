# Avaliação de modelos do InfoSUS

Métricas automáticas (as notas humanas entram com `--consolidar`).

| Modelo | k | Busca ok | Recusa indevida | Recusa sem evidência | Cita fonte | Citação inválida | Recusa correta (fora) | Mediana (s) | p95 (s) | Tokens prompt | Tokens gerados | Tokens/s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4:e2b | 3 | 70% | 0% | 7% | 100% | 2% | 100% | 5.1 | 7.1 | 1216 | 70 | 30.0 |
| gemma4:e4b | 3 | 70% | 0% | 33% | 100% | 0% | 100% | 13.4 | 20.4 | 1216 | 68 | 12.8 |

**Legenda**
- *Busca ok*: entre as perguntas do escopo, % em que algum trecho recuperado contém a evidência do gabarito.
- *Recusa indevida*: entre as perguntas em que a busca trouxe a evidência, % respondidas com "não encontrei" (erro do modelo).
- *Recusa sem evidência*: entre as perguntas em que a busca NÃO trouxe a evidência, % recusadas (o certo; responder aqui é arriscado).
- *Cita fonte*: % das respostas (não recusadas) com referência [n].
- *Citação inválida*: % das respostas que citam um trecho inexistente (ex.: [38] com 3 trechos).
- *Recusa correta*: % das perguntas fora do escopo que foram recusadas.
- Tempo total = busca + anonimização + LLM. O aquecimento de cada modelo é descartado.
