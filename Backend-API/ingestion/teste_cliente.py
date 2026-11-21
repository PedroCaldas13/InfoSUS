import os
import json

from pathlib import Path
from dotenv import load_dotenv
from time import perf_counter
from cliente_llm import ClienteLLM
from filtro_anonimizacao import criar_filtro
from gerar_embeddings import GeradorDeEmbeddings
from orquestrador_chat import OrquestradorDeChat


def main():
    load_dotenv()

    cliente = ClienteLLM(modelo=os.environ["INFOSUS_LLM_MODEL"])
    filtro = criar_filtro()
    gerador = GeradorDeEmbeddings()
    chat = OrquestradorDeChat(filtro, gerador, cliente)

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
        duracao_chat = perf_counter() - inicio

        caso = {
                "pergunta_filtrada" : resultado["pergunta_filtrada"],
                "resposta" : resultado["resposta"],
                "contextos" : resultado["contextos"],
                }

        arquivo = Path("ultima_resposta.json")
        arquivo.write_text(
                json.dumps(caso, ensure_ascii=False, indent=2),
                encoding="utf-8",
                )


        print(f"Motivo do término: {resultado.get('done_reason')}")
        print(resultado["resposta"])
        print(f"Tempo de resposta: {duracao_chat:.2f} s")


        if resultado["fontes"]:
            fontes_por_url = {}
            for fonte in resultado["fontes"]:
                fontes_por_url.setdefault(fonte["url"], []).append(fonte)

            print("\nTrechos consultados:")
            for url, fontes in fontes_por_url.items():
                print(fontes[0]["titulo"])
                print(url)
                for fonte in fontes:
                    print(f"  [{fonte['numero']}] {fonte['referencia']}")

if __name__ == "__main__":
    main()
