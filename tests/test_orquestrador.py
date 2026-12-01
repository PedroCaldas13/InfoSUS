import pytest

from chat.services.orquestrador import RESPOSTA_SEM_INFORMACAO, OrquestradorDeChat, agrupar_fontes

TRECHOS = [
    ("texto a", "Portaria A", "https://a", 0.10),
    ("texto b", "Portaria B", "https://b", 0.12),
    ("texto c", "Portaria A", "https://a", 0.15),
]


class FiltroFalso:
    def filtrar(self, texto):
        return texto.replace("Maria", "<PERSON>")


class RecuperadorFalso:
    def __init__(self, trechos):
        self.trechos = trechos
        self.perguntas = []

    def buscar(self, pergunta):
        self.perguntas.append(pergunta)
        return self.trechos


class ClienteFalso:
    def __init__(self):
        self.chamadas = []

    def gerar_resposta(self, mensagens):
        self.chamadas.append(mensagens)
        return "resposta [1]"


def test_sem_trechos_nao_chama_o_llm():
    cliente = ClienteFalso()
    chat = OrquestradorDeChat(FiltroFalso(), RecuperadorFalso([]), cliente)
    resultado = chat.responder("Qual a capital da França?")
    assert resultado == {"resposta": RESPOSTA_SEM_INFORMACAO, "fontes": [], "fora_escopo": True}
    assert cliente.chamadas == []


def test_busca_e_llm_recebem_a_pergunta_anonimizada():
    recuperador, cliente = RecuperadorFalso(TRECHOS), ClienteFalso()
    OrquestradorDeChat(FiltroFalso(), recuperador, cliente).responder("Maria tem direito?")
    assert recuperador.perguntas == ["<PERSON> tem direito?"]
    assert "Maria" not in cliente.chamadas[0][1]["content"]


def test_pergunta_vazia_e_rejeitada():
    with pytest.raises(ValueError):
        OrquestradorDeChat(FiltroFalso(), RecuperadorFalso([]), ClienteFalso()).responder("   ")


def test_fontes_agrupadas_por_documento_com_numeros_dos_trechos():
    assert agrupar_fontes(TRECHOS) == [
        {"titulo": "Portaria A", "url": "https://a", "trechos": [1, 3]},
        {"titulo": "Portaria B", "url": "https://b", "trechos": [2]},
    ]


def test_validar_citacoes_corrige_formatos_e_remove_inexistentes():
    from chat.services.orquestrador import validar_citacoes
    texto, removidas = validar_citacoes(
        "A APS ordena o acesso [1§2º]. Há cooperação [51 I, 52 I]. Ver [7] e [Art. 21]. Fonte [2V] e [1, 3].", 3
    )
    assert texto == "A APS ordena o acesso [1]. Há cooperação. Ver e. Fonte [2] e [1, 3]."
    assert removidas == 4


def test_validar_citacoes_preserva_colchetes_que_nao_sao_citacao():
    from chat.services.orquestrador import validar_citacoes
    assert validar_citacoes("[Não encontrei informação suficiente.]", 3) == ("[Não encontrei informação suficiente.]", 0)


def test_resposta_final_sai_com_citacoes_validas():
    class ClienteComCitacaoRuim(ClienteFalso):
        def gerar_resposta(self, mensagens):
            return "Resposta [1] e [9]."
    resultado = OrquestradorDeChat(FiltroFalso(), RecuperadorFalso(TRECHOS), ClienteComCitacaoRuim()).responder("p")
    assert resultado["resposta"] == "Resposta [1] e."
    assert resultado["resposta_bruta"] == "Resposta [1] e [9]."
    assert resultado["citacoes_removidas"] == 1


def _com_resposta(texto):
    class Cliente(ClienteFalso):
        def gerar_resposta(self, mensagens):
            return texto
    return OrquestradorDeChat(FiltroFalso(), RecuperadorFalso(TRECHOS), Cliente()).responder("p")


def test_fontes_mostram_so_os_trechos_citados():
    """DT01: o trecho [3] foi recuperado mas a resposta não o cita; não vira fonte."""
    resultado = _com_resposta("Primeiro ponto [1]. Segundo ponto [2].")
    assert resultado["fora_escopo"] is False
    assert resultado["fontes"] == [
        {"titulo": "Portaria A", "url": "https://a", "trechos": [1]},
        {"titulo": "Portaria B", "url": "https://b", "trechos": [2]},
    ]


def test_recusa_do_modelo_vira_fora_do_escopo_sem_fontes():
    resultado = _com_resposta('"Não encontrei informação suficiente nos documentos consultados."')
    assert resultado["fora_escopo"] is True
    assert resultado["fontes"] == []
    assert resultado["resposta"] == RESPOSTA_SEM_INFORMACAO


def test_resposta_sem_citacao_valida_nao_e_exibida():
    """RN04: resposta informativa sem fonte não sai; só citação inexistente também não vale."""
    for texto in ("Resposta sem nenhuma citação.", "Resposta com citação inexistente [9]."):
        resultado = _com_resposta(texto)
        assert resultado["fora_escopo"] is True
        assert resultado["fontes"] == []
        assert resultado["resposta"] == RESPOSTA_SEM_INFORMACAO


def test_citacao_com_palavra_antes_do_numero_e_normalizada():
    from chat.services.orquestrador import validar_citacoes
    texto, removidas = validar_citacoes("Vale para todos [Trecho 1] e gestantes [Fonte 2, 9].", 3)
    assert texto == "Vale para todos [1] e gestantes [2]." and removidas == 1
