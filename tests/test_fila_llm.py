"""F9 (RNF001): perguntas simultâneas não passam de 15 s.

O LLM local atende poucas perguntas de cada vez. A fila limita quantas chamadas vão ao
mesmo tempo e, se a espera passar do máximo, devolve "ocupado" em vez de deixar o cidadão
esperando além do tempo combinado.
"""
import threading
import time

import pytest

from chat.services.falhas import FalhaDoLLM, ServicoOcupado
from chat.services.fila_llm import FilaDoLLM, ler_configuracao


class _LLMLento:
    """Dublê do Ollama: leva `segundos` para responder e conta quantas chamadas correm juntas."""

    def __init__(self, segundos):
        self.segundos = segundos
        self.ao_mesmo_tempo = 0
        self.maximo_visto = 0
        self._trava = threading.Lock()
        self.ultima_medicao = {"gerar_s": segundos}

    def gerar_resposta(self, mensagens):
        with self._trava:
            self.ao_mesmo_tempo += 1
            self.maximo_visto = max(self.maximo_visto, self.ao_mesmo_tempo)
        time.sleep(self.segundos)
        with self._trava:
            self.ao_mesmo_tempo -= 1
        return "ok [1]"


def _disparar(fila, quantas):
    """Faz `quantas` perguntas ao mesmo tempo; devolve (resultado ou exceção, segundos) de cada uma."""
    saidas = [None] * quantas

    def uma(i):
        inicio = time.perf_counter()
        try:
            saidas[i] = (fila.gerar_resposta([]), time.perf_counter() - inicio)
        except Exception as exc:  # noqa: BLE001 - o teste quer ver qual exceção saiu
            saidas[i] = (exc, time.perf_counter() - inicio)

    linhas = [threading.Thread(target=uma, args=(i,)) for i in range(quantas)]
    for t in linhas:
        t.start()
    for t in linhas:
        t.join()
    return saidas


def test_f09_nunca_passa_de_n_chamadas_simultaneas_ao_llm():
    llm = _LLMLento(0.2)
    saidas = _disparar(FilaDoLLM(llm, vagas=2, espera_maxima_s=5), 4)
    assert llm.maximo_visto == 2
    assert all(r == "ok [1]" for r, _ in saidas)


def test_f09_quem_espera_demais_recebe_ocupado_em_vez_de_esperar_para_sempre():
    llm = _LLMLento(0.6)
    saidas = _disparar(FilaDoLLM(llm, vagas=1, espera_maxima_s=0.2), 3)
    respondidas = [r for r, _ in saidas if r == "ok [1]"]
    ocupadas = [r for r, _ in saidas if isinstance(r, ServicoOcupado)]
    assert len(respondidas) == 1 and len(ocupadas) == 2
    # quem recebeu "ocupado" soube logo (espera máxima), sem aguardar a resposta do outro
    assert all(s < 0.5 for r, s in saidas if isinstance(r, ServicoOcupado))


def test_f09_vaga_e_devolvida_mesmo_quando_o_llm_falha():
    class Quebrado:
        def gerar_resposta(self, mensagens):
            raise FalhaDoLLM("fora do ar")

    fila = FilaDoLLM(Quebrado(), vagas=1, espera_maxima_s=0.1)
    for _ in range(3):  # se a vaga vazasse, a 2ª chamada já viria "ocupado"
        with pytest.raises(FalhaDoLLM):
            fila.gerar_resposta([])


def test_f09_fila_repassa_a_medicao_do_cliente():
    """scripts/medir_tempo.py lê ultima_medicao; a fila não pode escondê-la."""
    llm = _LLMLento(0)
    fila = FilaDoLLM(llm, vagas=1, espera_maxima_s=1)
    fila.gerar_resposta([])
    assert fila.ultima_medicao == {"gerar_s": 0}


def test_f09_configuracao_lida_do_ambiente(monkeypatch):
    monkeypatch.delenv("INFOSUS_LLM_SIMULTANEAS", raising=False)
    monkeypatch.delenv("INFOSUS_LLM_ESPERA_MAXIMA_S", raising=False)
    assert ler_configuracao() == (2, 10.0)
    monkeypatch.setenv("INFOSUS_LLM_SIMULTANEAS", "3")
    monkeypatch.setenv("INFOSUS_LLM_ESPERA_MAXIMA_S", "6")
    assert ler_configuracao() == (3, 6.0)
    monkeypatch.setenv("INFOSUS_LLM_SIMULTANEAS", "zero")
    with pytest.raises(ValueError):
        ler_configuracao()
