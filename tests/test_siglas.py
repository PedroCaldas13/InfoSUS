"""F3 (relatório de testes): sigla e nome por extenso levam à mesma busca."""
import pytest

from chat.services.siglas import expandir_para_busca


@pytest.mark.parametrize("pergunta, acrescenta", [
    ("o que é tfd", "Tratamento Fora de Domicílio"),
    ("O que faz o ACS?", "Agente Comunitário de Saúde"),
    ("Qual a diferença entre UPA e UBS?", "Unidade de Pronto Atendimento"),
    ("Como tirar o CNS?", "Cartão Nacional de Saúde"),
])
def test_f03_acrescenta_a_forma_que_falta(pergunta, acrescenta):
    expandida = expandir_para_busca(pergunta)
    assert expandida.startswith(pergunta) and acrescenta in expandida


@pytest.mark.parametrize("pergunta", [
    "Como funciona o SUS?",
    "O que é o TFD, o Tratamento Fora do Domicílio?",  # já tem as duas formas
    "Gosto de rapsódia",  # "raps" dentro de outra palavra não conta
    "O que é o Tratamento Fora de Domicílio?",  # por extenso: a busca já acha (gabarito q70)
])
def test_f03_nao_mexe_quando_nao_precisa(pergunta):
    assert expandir_para_busca(pergunta) == pergunta


def test_f03_recuperador_busca_com_a_pergunta_expandida():
    from chat.services.recuperador import Recuperador

    class Gerador:
        nome_modelo = "falso"
        perguntas = []

        def gerar_pergunta(self, texto):
            Gerador.perguntas.append(texto)
            return [0.0, 1.0]

    class Conexao:
        parametros = None

        def execute(self, sql, parametros):
            Conexao.parametros = parametros
            return type("R", (), {"fetchall": lambda self: []})()

    Recuperador(Gerador(), Conexao(), k=3).buscar("o que é tfd")
    assert "Tratamento Fora de Domicílio" in Gerador.perguntas[0]
    assert "Tratamento Fora de Domicílio" in Conexao.parametros["pergunta"]
