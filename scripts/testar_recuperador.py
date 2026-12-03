"""Teste de fumaça da busca: confere, com o banco vetorial e o modelo reais, que uma pergunta de exemplo recupera de 1 a 3 trechos."""
if __package__ in (None, ""):  # executado como arquivo (python scripts/testar_recuperador.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

from chat.services.recuperador import recuperar_documento


def testar_recuperacao():
    """Confere que a pergunta de exemplo recupera de 1 a 3 trechos."""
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
