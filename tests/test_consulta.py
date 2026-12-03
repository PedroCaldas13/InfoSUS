"""Resultado tipado, serviço de consulta e composição, sem Django nem banco."""
import pytest

from chat.services import composicao
from chat.services.consulta import ConsultaIndisponivel, ServicoDeConsulta
from chat.services.falhas import FalhaDoLLM
from chat.services.resultado import RESPOSTA_SEM_INFORMACAO, FonteCitada, ResultadoDaConsulta

TRECHOS = [("texto A", "Portaria A", "https://a", 0.1), ("texto B", "Portaria B", "https://b", 0.2)]


class Filtro:
    def filtrar(self, texto):
        return texto


class Buscador:
    def __init__(self, trechos=TRECHOS):
        self.trechos = trechos

    def buscar(self, pergunta):
        return self.trechos


class Cliente:
    def __init__(self, resposta="Vale [1]."):
        self.resposta = resposta

    def gerar_resposta(self, mensagens):
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta


class Conexao:
    fechada = False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        Conexao.fechada = True


def servico(cliente=None, abrir=Conexao, trechos=TRECHOS):
    return ServicoDeConsulta(Filtro(), object(), cliente or Cliente(), abrir, lambda g, c: Buscador(trechos))


def test_fonte_citada_vira_registro_com_numeros():
    assert FonteCitada("T", "https://t", [1, 3]).registro() == {"titulo": "T", "url": "https://t", "numeros": [1, 3]}


def test_recusa_padrao_nao_tem_fontes():
    r = ResultadoDaConsulta.recusa("bruta", 2)
    assert (r.resposta, r.fontes, r.fora_escopo, r.resposta_bruta, r.citacoes_removidas) == (
        RESPOSTA_SEM_INFORMACAO, [], True, "bruta", 2)


def test_servico_devolve_resultado_tipado_e_fecha_a_conexao():
    Conexao.fechada = False
    r = servico().consultar("pergunta")
    assert r.fora_escopo is False and r.resposta == "Vale [1]."
    assert r.fontes == [FonteCitada("Portaria A", "https://a", [1])]
    assert Conexao.fechada


def test_banco_fora_do_ar_vira_consulta_indisponivel():
    def abrir():
        raise OSError("conexao recusada")
    with pytest.raises(ConsultaIndisponivel):
        servico(abrir=abrir).consultar("pergunta")


@pytest.mark.parametrize("erro", [FalhaDoLLM("Ollama fora do ar"), RuntimeError("x"), ValueError("y")])
def test_falha_do_llm_ou_da_busca_vira_consulta_indisponivel(erro):
    with pytest.raises(ConsultaIndisponivel):
        servico(cliente=Cliente(erro)).consultar("pergunta")


def test_falha_do_llm_ainda_e_um_runtime_error():
    assert issubclass(FalhaDoLLM, RuntimeError)


def test_log_traz_o_motivo_so_quando_e_falha_do_llm(caplog):
    with pytest.raises(ConsultaIndisponivel):
        servico(cliente=Cliente(FalhaDoLLM("Ollama fora do ar"))).consultar("p")
    assert "Ollama fora do ar" in caplog.text
    caplog.clear()
    with pytest.raises(ConsultaIndisponivel):
        servico(cliente=Cliente(ValueError("CPF 123 no erro"))).consultar("p")
    assert "CPF" not in caplog.text and "ValueError" in caplog.text


def test_composicao_sem_modelo_configurado_falha_rapido_e_nao_guarda_o_erro(monkeypatch):
    monkeypatch.delenv("INFOSUS_LLM_MODEL", raising=False)
    composicao.servico_de_consulta.cache_clear()
    for _ in range(2):  # a exceção não fica em cache: a segunda tentativa roda de novo
        with pytest.raises(ConsultaIndisponivel):
            composicao.servico_de_consulta()
