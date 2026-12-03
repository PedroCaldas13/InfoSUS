"""Cliente do Ollama: envia o prompt ao modelo local e devolve a resposta, tratando falhas como FalhaDoLLM."""
# cliente_llm.py

import json
import logging
import os
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from chat.services.falhas import FalhaDoLLM

logger = logging.getLogger(__name__)


class ClienteLLM:
    """Cliente do Ollama: envia as mensagens ao modelo local e devolve o texto da resposta."""
    def __init__(
        self,
        modelo: str,
        url_base: str | None = None,
        timeout: float = 120,
        max_tokens: int = 300,
    ):
        """modelo: nome no Ollama. url_base: endereço do Ollama (padrão: INFOSUS_LLM_URL). timeout:
        segundos de espera. max_tokens: teto de tokens da resposta.
        """
        self.modelo = modelo
        # Teto de tokens da resposta: cada token custa tempo (RNF001).
        self.max_tokens = max_tokens
        self.url_base = (url_base or os.environ.get("INFOSUS_LLM_URL", "http://localhost:11434")).rstrip("/")
        self.timeout = timeout
        self.ultima_medicao: dict[str, float] = {}

    def gerar_resposta(self, mensagens: list[dict[str, str]]) -> str:
        """Envia o prompt ao Ollama e devolve a resposta, guardando os tempos em ultima_medicao.
        Falha de rede, erro HTTP ou resposta vazia levantam FalhaDoLLM.
        """
        dados = {
            "model": self.modelo,
            "messages": mensagens,
            "stream": False,
            # Desliga o "raciocínio" interno: o modelo gerava ~900 tokens que
            # o usuário nunca via antes de começar a resposta.
            "think": False,
            "options": {"num_predict": self.max_tokens},
            # Mantém o modelo na memória entre perguntas (evita recarregar).
            "keep_alive": "30m",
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
            try:  # só o campo "error" do Ollama (ex.: modelo não encontrado), nunca o corpo todo
                detalhe = str(json.loads(erro.read().decode("utf-8", errors="replace")).get("error", ""))[:200]
            except ValueError:
                detalhe = ""
            raise FalhaDoLLM(f"Ollama retornou HTTP {erro.code}: {detalhe}") from erro
        except (URLError, TimeoutError) as erro:
            raise FalhaDoLLM(f"Falha ao consultar o Ollama em {self.url_base}.") from erro

        def segundos(chave: str) -> float:
            """Converte uma duração do Ollama, em nanossegundos, para segundos."""
            return resultado.get(chave, 0) / 1_000_000_000

        tokens_gerados = resultado.get("eval_count", 0)
        self.ultima_medicao = {
            "carregar_modelo_s": segundos("load_duration"),
            "ler_prompt_s": segundos("prompt_eval_duration"),
            "tokens_prompt": resultado.get("prompt_eval_count", 0),
            "gerar_s": segundos("eval_duration"),
            "tokens_gerados": tokens_gerados,
        }
        logger.info(
            "carregar modelo: %.2f s | ler prompt: %.2f s (%d tokens) | "
            "gerar: %.2f s (%d tokens, %.1f tokens/s)",
            segundos("load_duration"),
            segundos("prompt_eval_duration"), resultado.get("prompt_eval_count", 0),
            segundos("eval_duration"), tokens_gerados,
            tokens_gerados / segundos("eval_duration") if segundos("eval_duration") else 0,
        )

        texto = resultado["message"]["content"].strip()
        if not texto:
            raise FalhaDoLLM("O modelo retornou uma resposta vazia.")

        logger.info("chamada ao LLM: %.2f s", perf_counter() - inicio)
        return texto
