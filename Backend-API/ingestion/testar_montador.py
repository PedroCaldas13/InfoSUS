from montador_prompt import montar_prompt

resultados = [
    ("O serviço funciona das 8h às 17h.", "Documento de teste", "https://example.org", 0.12)
]

mensagens = montar_prompt("Qual é o horário do serviço?", resultados)
print(mensagens[1]["content"])
