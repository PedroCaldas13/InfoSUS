"""Chat de linha de comando para testar o RAG de ponta a ponta (manual)."""
import logging
import os
from time import perf_counter

from dotenv import load_dotenv

from cliente_llm import ClienteLLM
from filtro_anonimizacao import criar_filtro
from gerar_embeddings import GeradorDeEmbeddings
from orquestrador_chat import OrquestradorDeChat
from recuperador import Recuperador, conectar, ler_distancia_maxima


def main():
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
            print(resultado["resposta"])
            print(f"Tempo de resposta: {duracao:.2f} s")

            if resultado["fontes"]:
                print("\nFontes:")
                for fonte in resultado["fontes"]:
                    numeros = ", ".join(f"[{n}]" for n in fonte["trechos"])
                    print(f"{numeros} {fonte['titulo']} — {fonte['url']}")


if __name__ == "__main__":
    main()
