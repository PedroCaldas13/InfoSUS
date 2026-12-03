import pytest

from chat.services.citacoes import agrupar_fontes
from chat.services.orquestrador import OrquestradorDeChat
from chat.services.resultado import RESPOSTA_SEM_INFORMACAO, FonteCitada, ResultadoDaConsulta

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
    assert resultado == ResultadoDaConsulta.recusa()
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
        FonteCitada("Portaria A", "https://a", [1, 3]),
        FonteCitada("Portaria B", "https://b", [2]),
    ]


def test_validar_citacoes_corrige_formatos_e_remove_inexistentes():
    from chat.services.citacoes import validar_citacoes
    texto, removidas = validar_citacoes(
        "A APS ordena o acesso [1§2º]. Há cooperação [51 I, 52 I]. Ver [7] e [Art. 21]. Fonte [2V] e [1, 3].", 3
    )
    assert texto == "A APS ordena o acesso [1]. Há cooperação. Ver e. Fonte [2] e [1, 3]."
    assert removidas == 4


def test_validar_citacoes_preserva_colchetes_que_nao_sao_citacao():
    from chat.services.citacoes import validar_citacoes
    assert validar_citacoes("[Não encontrei informação suficiente.]", 3) == ("[Não encontrei informação suficiente.]", 0)


def test_resposta_final_sai_com_citacoes_validas():
    class ClienteComCitacaoRuim(ClienteFalso):
        def gerar_resposta(self, mensagens):
            return "Resposta [1] e [9]."
    resultado = OrquestradorDeChat(FiltroFalso(), RecuperadorFalso(TRECHOS), ClienteComCitacaoRuim()).responder("p")
    assert resultado.resposta == "Resposta [1] e."
    assert resultado.resposta_bruta == "Resposta [1] e [9]."
    assert resultado.citacoes_removidas == 1


def _com_resposta(texto):
    class Cliente(ClienteFalso):
        def gerar_resposta(self, mensagens):
            return texto
    return OrquestradorDeChat(FiltroFalso(), RecuperadorFalso(TRECHOS), Cliente()).responder("p")


def test_fontes_mostram_so_os_trechos_citados():
    """DT01: o trecho [3] foi recuperado mas a resposta não o cita; não vira fonte."""
    resultado = _com_resposta("Primeiro ponto [1]. Segundo ponto [2].")
    assert resultado.fora_escopo is False
    assert resultado.fontes == [
        FonteCitada("Portaria A", "https://a", [1]),
        FonteCitada("Portaria B", "https://b", [2]),
    ]


def test_recusa_do_modelo_vira_fora_do_escopo_sem_fontes():
    resultado = _com_resposta('"Não encontrei informação suficiente nos documentos consultados."')
    assert resultado.fora_escopo is True
    assert resultado.fontes == []
    assert resultado.resposta == RESPOSTA_SEM_INFORMACAO


def test_resposta_sem_citacao_valida_nao_e_exibida():
    """RN04: resposta informativa sem fonte não sai; só citação inexistente também não vale."""
    for texto in ("Resposta sem nenhuma citação.", "Resposta com citação inexistente [9]."):
        resultado = _com_resposta(texto)
        assert resultado.fora_escopo is True
        assert resultado.fontes == []
        assert resultado.resposta == RESPOSTA_SEM_INFORMACAO


def test_citacao_com_palavra_antes_do_numero_e_normalizada():
    from chat.services.citacoes import validar_citacoes
    texto, removidas = validar_citacoes("Vale para todos [Trecho 1] e gestantes [Fonte 2, 9].", 3)
    assert texto == "Vale para todos [1] e gestantes [2]." and removidas == 1


# ---------- F6 (relatório de testes): a conversa tem memória ----------
def test_f06_pergunta_de_seguimento_busca_junto_com_a_anterior():
    from chat.services.orquestrador import consulta_de_busca
    historico = [("O que é o Tratamento Fora de Domicílio?", "É um instrumento [1].")]
    assert consulta_de_busca("E quem tem direito a ele?", historico).startswith("O que é o Tratamento")
    assert consulta_de_busca("Resuma o que você me respondeu antes.", historico).startswith("O que é o Tratamento")
    nova = "Quais vacinas o SUS oferece para adultos com mais de sessenta anos?"
    assert consulta_de_busca(nova, historico) == nova  # assunto novo, pergunta completa: sem mistura
    assert consulta_de_busca("E quem tem direito a ele?", []) == "E quem tem direito a ele?"


def test_f06_historico_vai_no_prompt_cortado_e_antes_da_pergunta():
    from chat.services.prompt import montar_prompt
    historico = [("O que é o TFD?", "Resposta longa " * 100)]
    usuario = montar_prompt("E quem tem direito a ele?", [("t", "D", "u", 0.1)], historico)[1]["content"]
    assert "Conversa até aqui" in usuario and "O que é o TFD?" in usuario
    assert usuario.index("Conversa até aqui") < usuario.index("Pergunta: E quem tem direito")
    assert len(usuario) < 1200  # a resposta anterior foi cortada
    assert "Conversa até aqui" not in montar_prompt("x", [("t", "D", "u", 0.1)])[1]["content"]


def test_f17_orquestrador_recusa_resposta_que_e_so_citacao():
    from chat.services.orquestrador import OrquestradorDeChat

    class Filtro:
        def filtrar(self, t):
            return t

    class Busca:
        def buscar(self, p):
            return [("t", "D", "u", 0.1), ("t2", "D", "u", 0.2)]

    class LLM:
        def gerar_resposta(self, m):
            return "[1], [2]."

    assert OrquestradorDeChat(Filtro(), Busca(), LLM()).responder("O que é o SUS?").fora_escopo is True


def test_f19_pergunta_em_outro_idioma_recebe_aviso_e_resposta_em_portugues():
    cliente = ClienteFalso()
    resultado = OrquestradorDeChat(FiltroFalso(), RecuperadorFalso(TRECHOS), cliente).responder(
        "What are the rights of SUS users?")
    assert resultado.resposta.startswith("Respondo em português.\n\n")
    assert resultado.resposta.endswith("resposta [1]")
    # o modelo é lembrado de responder em português mesmo com a pergunta em inglês
    assert "português" in cliente.chamadas[0][0]["content"]


def test_f19_pergunta_em_portugues_nao_recebe_aviso():
    resultado = _com_resposta("Primeiro ponto [1].")
    assert not resultado.resposta.startswith("Respondo em português")
