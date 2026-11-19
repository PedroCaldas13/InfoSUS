import pytest

from orquestrador_chat import RESPOSTA_SEM_INFORMACAO, OrquestradorDeChat, agrupar_fontes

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
    assert resultado == {"resposta": RESPOSTA_SEM_INFORMACAO, "fontes": []}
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
