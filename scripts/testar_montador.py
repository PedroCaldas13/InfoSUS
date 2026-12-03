"""Teste de fumaça do prompt: monta as mensagens do LLM com trechos de exemplo e imprime o conteúdo
para conferência.
"""
if __package__ in (None, ""):  # executado como arquivo (python scripts/testar_montador.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from chat.services.prompt import montar_prompt

resultados = [
    ("O serviço funciona das 8h às 17h.", "Documento de teste", "https://example.org", 0.12)
]

mensagens = montar_prompt("Qual é o horário do serviço?", resultados)
print(mensagens[1]["content"])
