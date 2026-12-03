"""Chat de linha de comando para testar o RAG de ponta a ponta (manual)."""
if __package__ in (None, ""):  # executado como arquivo (python scripts/teste_cliente.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import logging
import os
from time import perf_counter

from dotenv import load_dotenv

from chat.services.llm_client import ClienteLLM
from chat.services.anonimizador import criar_filtro
from knowledge.services.embeddings import GeradorDeEmbeddings
from chat.services.orquestrador import OrquestradorDeChat
from chat.services.recuperador import Recuperador, conectar, ler_distancia_maxima


def main():
    """Loop interativo no terminal: lê perguntas, roda o pipeline completo (filtro, busca e LLM) e
    imprime a resposta, o tempo e as fontes.
    """
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(name)s | %(message)s")

    cliente = ClienteLLM(modelo=os.environ["INFOSUS_LLM_MODEL"])
    filtro = criar_filtro()
    gerador = GeradorDeEmbeddings()

    # Objetos caros e a conexão são criados UMA vez e reaproveitados.
    with conectar() as conexao:
        recuperador = Recuperador(gerador, conexao, distancia_maxima=ler_distancia_maxima())
        chat = OrquestradorDeChat(filtro, recuperador, cliente)

        print("Digite uma pergunta ou 'sair' para encerrar.")

        while True:
            try:
                pergunta = input("\nPergunta: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if pergunta.casefold() == "sair":
                break
            if not pergunta:
                continue

            inicio = perf_counter()
            resultado = chat.responder(pergunta)
            duracao = perf_counter() - inicio
            print(resultado.resposta)
            print(f"Tempo de resposta: {duracao:.2f} s")

            if resultado.fontes:
                print("\nFontes:")
                for fonte in resultado.fontes:
                    numeros = ", ".join(f"[{n}]" for n in fonte.trechos)
                    print(f"{numeros} {fonte.titulo} — {fonte.url}")


if __name__ == "__main__":
    main()
