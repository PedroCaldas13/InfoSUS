# cliente_llm.py

import json
import logging
import os
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)


class ClienteLLM:
    def __init__(self, modelo: str, url_base: str | None = None, timeout: float = 120):
        self.modelo = modelo
        self.url_base = (url_base or os.environ.get("INFOSUS_LLM_URL", "http://localhost:11434")).rstrip("/")
        self.timeout = timeout

    def gerar_resposta(self, mensagens: list[dict[str, str]]) -> str:
        dados = {
            "model": self.modelo,
            "messages": mensagens,
            "stream": False,
        }

        inicio = perf_counter()
        requisicao = Request(
            f"{self.url_base}/api/chat",
            data=json.dumps(dados).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(requisicao, timeout=self.timeout) as resposta:
                resultado = json.load(resposta)
        except HTTPError as erro:
            detalhe = erro.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Ollama retornou HTTP {erro.code}: {detalhe}") from erro
        except (URLError, TimeoutError) as erro:
            raise RuntimeError(f"Falha ao consultar o Ollama em {self.url_base}.") from erro

        tokens_gerados = resultado.get("eval_count", 0)
        segundos_geracao = resultado.get("eval_duration", 0) / 1_000_000_000
        if segundos_geracao > 0:
            logger.info(
                "geração: %.2f s | %d tokens | %.2f tokens/s",
                segundos_geracao, tokens_gerados, tokens_gerados / segundos_geracao,
            )

        texto = resultado["message"]["content"].strip()
        if not texto:
            raise RuntimeError("O modelo retornou uma resposta vazia.")

        logger.info("chamada ao LLM: %.2f s", perf_counter() - inicio)
        return texto
