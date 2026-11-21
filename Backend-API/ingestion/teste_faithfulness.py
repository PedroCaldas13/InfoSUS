import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv
from openai import OpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness


class FaithfulnessComDiagnostico(Faithfulness):
    async def _create_statements(self, user_input, response):
        afirmacoes = await super()._create_statements(user_input, response)

        print("\nAfirmações extraídas:", flush=True)
        for numero, afirmacao in enumerate(afirmacoes, start=1):
            print(f"  [{numero}] {afirmacao}", flush=True)

        return afirmacoes

    async def _create_verdicts(self, statements, context_str):
        resultado = await super()._create_verdicts(statements, context_str)

        print("\nVereditos:", flush=True)
        for item in resultado.statements:
            print(f"  [{item.verdict}] {item.statement}")
            print(f"      Motivo: {item.reason}", flush=True)

        return resultado


def main():
    parser = argparse.ArgumentParser(
        description="Avalia a fidelidade de uma resposta salva do InfoSUS."
    )
    parser.add_argument("arquivo", type=Path, help="Arquivo JSON da execução")
    args = parser.parse_args()

    caso = json.loads(args.arquivo.read_text(encoding="utf-8"))
    pergunta = caso["pergunta_filtrada"]
    resposta = caso["resposta"]
    contextos = caso["contextos"]

    print(f"Pergunta: {pergunta}")
    print(f"Resposta: {resposta}")
    print(f"Trechos enviados ao avaliador: {len(contextos)}")

    if not contextos:
        print("Sem avaliação: a busca não retornou trechos.")
        return

    load_dotenv()
    modelo = os.getenv("INFOSUS_EVAL_MODEL", "qwen2.5:3b")

    with OpenAI(
        base_url="http://localhost:11434/v1",
        api_key="ollama",
        timeout=120.0,
        max_retries=0,
    ) as cliente:
        llm = llm_factory(modelo, provider="openai", client=cliente)
        scorer = FaithfulnessComDiagnostico(llm=llm)

        scorer.statement_generator_prompt.instruction += (
            "\nEscreva cada afirmação no idioma da resposta avaliada."
            "\nPreserve a grafia de horários, números, unidades e siglas."
            "\nExtraia cada fato uma única vez."
            "\nSe a resposta já contém uma única afirmação simples e independente,"
            " copie essa afirmação como está."
        )

        print(f"\nAvaliando com {modelo}...", flush=True)
        inicio = perf_counter()
        nota = scorer.score(
            user_input=pergunta,
            response=resposta,
            retrieved_contexts=contextos,
        )
        duracao = perf_counter() - inicio

    print(f"\nFaithfulness: {nota.value:.2f}")
    print(f"Tempo de avaliação: {duracao:.2f} s")


if __name__ == "__main__":
    main()
