"""Ajuda a escolher INFOSUS_DISTANCIA_MAXIMA.

Mostra a distância do trecho mais próximo para perguntas DENTRO do escopo
(deveriam ter distância baixa) e FORA dele (distância alta). O limiar bom fica
entre os dois grupos. Edite as listas com perguntas reais da equipe.

Uso: python scripts/calibrar_limiar.py
"""
if __package__ in (None, ""):  # executado como arquivo (python scripts/calibrar_limiar.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

from knowledge.services.embeddings import GeradorDeEmbeddings
from chat.services.recuperador import Recuperador, conectar

DENTRO_DO_ESCOPO = [
    "Para que serve o transporte sanitário eletivo no SUS?",
    "Quais são as redes temáticas de atenção à saúde?",
    "O que é a Rede Cegonha?",
    "Quais são as diretrizes da Política Nacional de Regulação?",
]

FORA_DO_ESCOPO = [
    "Qual é a capital da França?",
    "Me dê uma receita de bolo de chocolate.",
    "Quem ganhou a última Copa do Mundo?",
    "Como trocar o pneu de um carro?",
]


def main():
    load_dotenv()
    gerador = GeradorDeEmbeddings()

    with conectar() as conexao:
        recuperador = Recuperador(gerador, conexao, k=1, distancia_maxima=None)
        for grupo, perguntas in (("DENTRO", DENTRO_DO_ESCOPO), ("FORA", FORA_DO_ESCOPO)):
            print(f"\n== {grupo} do escopo")
            for pergunta in perguntas:
                linhas = recuperador.buscar(pergunta)
                distancia = linhas[0][3] if linhas else float("nan")
                print(f"{distancia:.4f}  {pergunta}")


if __name__ == "__main__":
    main()
