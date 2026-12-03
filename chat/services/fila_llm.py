"""Fila do LLM (F9, RNF001): limita quantas perguntas vão ao Ollama ao mesmo tempo.

O Ollama atende poucas perguntas de cada vez (OLLAMA_NUM_PARALLEL). Sem limite, a 4ª pergunta
simultânea esperava mais de 15 s. Com a fila, cada pergunta espera uma vaga até um tempo
máximo; se não conseguir, recebe ServicoOcupado e o cidadão é avisado para tentar já já.
"""
import os
import threading

from chat.services.falhas import ServicoOcupado
from core.contratos import ClienteDeLLM

VAGAS_PADRAO = 2
ESPERA_MAXIMA_PADRAO_S = 10.0


def ler_configuracao() -> tuple[int, float]:
    """(vagas, espera máxima em segundos), de INFOSUS_LLM_SIMULTANEAS e INFOSUS_LLM_ESPERA_MAXIMA_S.

    As vagas devem ser iguais ao OLLAMA_NUM_PARALLEL do servidor do Ollama. Valor inválido levanta
    ValueError (melhor falhar ao subir do que rodar com um limite que ninguém escolheu).
    """
    vagas = int(os.environ.get("INFOSUS_LLM_SIMULTANEAS", VAGAS_PADRAO))
    espera = float(os.environ.get("INFOSUS_LLM_ESPERA_MAXIMA_S", ESPERA_MAXIMA_PADRAO_S))
    if vagas < 1 or espera <= 0:
        raise ValueError("INFOSUS_LLM_SIMULTANEAS deve ser ≥ 1 e INFOSUS_LLM_ESPERA_MAXIMA_S > 0.")
    return vagas, espera


class FilaDoLLM:
    """Envolve um cliente de LLM com um semáforo: no máximo `vagas` chamadas ao mesmo tempo.

    Segue o mesmo contrato do cliente (gerar_resposta), então entra no lugar dele sem que o
    orquestrador saiba. A vaga é devolvida mesmo quando o LLM falha.
    """

    def __init__(self, cliente: ClienteDeLLM, vagas: int, espera_maxima_s: float):
        """cliente: o LLM de verdade. vagas: chamadas simultâneas permitidas. espera_maxima_s:
        quanto uma pergunta aguarda por uma vaga antes de desistir com ServicoOcupado."""
        self.cliente = cliente
        self.espera_maxima_s = espera_maxima_s
        self._vagas = threading.BoundedSemaphore(vagas)

    @property
    def ultima_medicao(self):
        """Tempos da última chamada, repassados do cliente (usados por scripts/medir_tempo.py)."""
        return getattr(self.cliente, "ultima_medicao", {})

    def gerar_resposta(self, mensagens: list[dict[str, str]]) -> str:
        """Espera uma vaga (até espera_maxima_s) e chama o cliente; sem vaga, levanta ServicoOcupado."""
        if not self._vagas.acquire(timeout=self.espera_maxima_s):
            raise ServicoOcupado()
        try:
            return self.cliente.gerar_resposta(mensagens)
        finally:
            self._vagas.release()
