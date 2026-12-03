"""Mede o tempo de resposta do RAG (RNF001: 90% das respostas em até 15 s, ou seja, p90 <= 15 s).

Roda uma lista fixa de perguntas, descarta a primeira (aquecimento: o Ollama
carrega o modelo) e mostra média, p90, p95 e o tempo de cada etapa. O resultado
também é salvo em medicoes/ na raiz do repositório, como evidência para o P3.

Uso: python scripts/medir_tempo.py
"""
if __package__ in (None, ""):  # executado como arquivo (python scripts/medir_tempo.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import json
import math
import os
import platform
from datetime import datetime
from pathlib import Path
from statistics import mean
from time import perf_counter

from dotenv import load_dotenv

from chat.services.llm_client import ClienteLLM
from chat.services.anonimizador import criar_filtro
from knowledge.services.embeddings import GeradorDeEmbeddings
from chat.services.orquestrador import OrquestradorDeChat
from chat.services.recuperador import Recuperador, conectar, ler_distancia_maxima

AQUECIMENTO = "O que é o SUS?"

PERGUNTAS = [
    "Quem coordena a regulação no SUS?",
    "Para que serve o transporte sanitário eletivo?",
    "O que é a Política Nacional de Regulação em Saúde?",
    "Quais são os eixos da regulação?",
    "Qual o papel da Atenção Primária na regulação do acesso?",
    "O que são as centrais de regulação?",
    "O que é a Rede Cegonha?",
    "Quais são as redes temáticas de atenção à saúde?",
    "Como funciona a regulação de urgência e emergência?",
    "O que faz um Núcleo Interno de Regulação?",
    "Qual a capital da França?",
]

RAIZ = Path(__file__).resolve().parents[1]


# RNF001: pelo menos 90% das respostas em até 15 segundos.
RNF001_PERCENTIL, RNF001_LIMITE_S = 0.90, 15


def percentil(valores: list[float], fracao: float) -> float:
    """Percentil pelo método do posto mais próximo."""
    ordenados = sorted(valores)
    return ordenados[math.ceil(fracao * len(ordenados)) - 1]


def p95(valores: list[float]) -> float:
    """Percentil 95 dos valores."""
    return percentil(valores, 0.95)


def main():
    """Mede o tempo de resposta das perguntas com o modelo configurado no .env e salva o resultado
    em medicoes/.
    """
    load_dotenv(RAIZ / ".env")
    modelo = os.environ["INFOSUS_LLM_MODEL"]

    cliente = ClienteLLM(modelo=modelo)
    filtro = criar_filtro()
    gerador = GeradorDeEmbeddings()

    with conectar() as conexao:
        recuperador = Recuperador(gerador, conexao, distancia_maxima=ler_distancia_maxima())
        chat = OrquestradorDeChat(filtro, recuperador, cliente)

        print(f"Aquecimento (descartado): {AQUECIMENTO}")
        chat.responder(AQUECIMENTO)

        medicoes = []
        for numero, pergunta in enumerate(PERGUNTAS, start=1):
            cliente.ultima_medicao = {}
            inicio = perf_counter()
            resultado = chat.responder(pergunta)
            total = perf_counter() - inicio

            llm = cliente.ultima_medicao
            medicoes.append({
                "pergunta": pergunta,
                "total_s": total,
                "recuperacao_s": recuperador.ultimo_tempo_s,
                **llm,
                "resposta": resultado.resposta,
            })
            print(
                f"[{numero:2}] {total:5.2f} s | busca {recuperador.ultimo_tempo_s:4.2f} s"
                f" | gerar {llm.get('gerar_s', 0):5.2f} s ({llm.get('tokens_gerados', 0)} tokens)"
                f" | {pergunta}"
            )

    totais = [m["total_s"] for m in medicoes]
    com_llm = [m for m in medicoes if m.get("tokens_gerados")]
    resumo = {
        "data": datetime.now().isoformat(timespec="seconds"),
        "modelo": modelo,
        "maquina": f"{platform.system()} {platform.machine()} ({platform.node()})",
        "perguntas": len(totais),
        "media_s": mean(totais),
        "p90_s": percentil(totais, RNF001_PERCENTIL),
        "p95_s": p95(totais),
        "maximo_s": max(totais),
        "cumpre_rnf001": percentil(totais, RNF001_PERCENTIL) <= RNF001_LIMITE_S,
        "media_busca_s": mean(m["recuperacao_s"] for m in medicoes),
        "media_gerar_s": mean(m["gerar_s"] for m in com_llm) if com_llm else 0,
        "media_tokens_gerados": mean(m["tokens_gerados"] for m in com_llm) if com_llm else 0,
        "tokens_por_s": (
            sum(m["tokens_gerados"] for m in com_llm) / sum(m["gerar_s"] for m in com_llm)
            if com_llm else 0
        ),
    }

    print("\n== Resumo")
    for chave, valor in resumo.items():
        print(f"{chave}: {valor:.2f}" if isinstance(valor, float) else f"{chave}: {valor}")

    pasta = RAIZ / "medicoes"
    pasta.mkdir(exist_ok=True)
    arquivo = pasta / f"tempo_{datetime.now():%Y%m%d_%H%M%S}.json"
    arquivo.write_text(
        json.dumps({"resumo": resumo, "medicoes": medicoes}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSalvo em {arquivo.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
