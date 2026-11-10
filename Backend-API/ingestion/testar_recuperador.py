from recuperador import recuperar_documento


def testar_recuperacao():
    pergunta = "Para que serve o transporte sanitário eletivo no SUS?"
    resultados = recuperar_documento(pergunta)

    assert resultados, "A consulta não retornou nenhum trecho."
    assert len(resultados) <= 3, "A consulta retornou mais de três trechos."

    # SELECT texto retorna uma tupla (texto,) por linha.
    textos = [texto for (texto,) in resultados]

    for posicao, texto in enumerate(textos, start=1):
        print(f"{posicao}. {texto}\n")

    assert any(
        "transporte sanitário eletivo" in " ".join(texto.casefold().split())
        for texto in textos
    ), "O trecho esperado não apareceu entre os resultados."

    print("Teste passou.")


if __name__ == "__main__":
    testar_recuperacao()
