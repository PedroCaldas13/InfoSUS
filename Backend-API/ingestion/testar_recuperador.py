from dotenv import load_dotenv

from recuperador import recuperar_documento


def testar_recuperacao():
    pergunta = "Para que serve o transporte sanitário eletivo no SUS?"
    resultados = recuperar_documento(pergunta)

    assert resultados, "A consulta não retornou nenhum trecho."
    assert len(resultados) <= 3, "A consulta retornou mais de três trechos."

    # SELECT texto retorna uma tupla (texto,) por linha.
    for texto, titulo, url, distancia in resultados:
        print(f"{titulo} | distância: {distancia:.4f}")
        print(url)
        print(texto)

    assert any(
        "transporte sanitário eletivo" in " ".join(texto.casefold().split())
        for texto, *_ in resultados
    ), "O trecho esperado não apareceu entre os resultados."

    print("Teste passou.")


if __name__ == "__main__":
    load_dotenv()
    testar_recuperacao()
