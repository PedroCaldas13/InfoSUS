# cliente_llm.py

import json
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ClienteLLM:
    def __init__(self, modelo: str):
        self.modelo = modelo

    def gerar_resposta(self, mensagens: list[dict[str, str]]) -> str:
        dados = {
            "model": self.modelo,
            "messages": mensagens,
            "stream": False,
        }

        inicio = perf_counter()
        requisicao = Request(
            "http://localhost:11434/api/chat",
            data=json.dumps(dados).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(requisicao, timeout=120) as resposta:
                resultado = json.load(resposta)

            tokens_gerados = resultado["eval_count"]
            segundos_geracao = resultado["eval_duration"] / 1_000_000_000

            if segundos_geracao > 0:
                tokens_por_segundo = tokens_gerados / segundos_geracao
                print(
                    f"Geração: {segundos_geracao:.2f} s | "
                    f"{tokens_gerados} tokens | {tokens_por_segundo:.2f} tokens/s"
                )
        except HTTPError as erro:
            detalhe = erro.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Ollama retornou HTTP {erro.code}: {detalhe}") from erro
        except (URLError, TimeoutError) as erro:
            raise RuntimeError("Falha ao consultar o Ollama local.") from erro

        texto = resultado["message"]["content"].strip()
        if not texto:
            raise RuntimeError("O modelo retornou uma resposta vazia.")

        print(f"Duracao gerar_resposta: {perf_counter()-inicio:.2f}")
        return texto
