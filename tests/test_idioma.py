"""F19: política de idioma. O InfoSUS responde sempre em português, mas aceita perguntas
em inglês e espanhol (a base é em português; o modelo de embeddings é multilíngue)."""
import pytest

from chat.services.idioma import AVISO_OUTRO_IDIOMA, detectar_idioma


@pytest.mark.parametrize("pergunta", [
    "O que é o Tratamento Fora de Domicílio?",
    "Quais são os direitos da pessoa usuária do SUS?",
    "Como faço para tomar a vacina da gripe?",
    "Onde fica a UBS mais próxima?",
    "Posso ser atendido sem o Cartão SUS?",
    "TFD",  # curta demais para decidir: fica em português
    "",
])
def test_portugues(pergunta):
    assert detectar_idioma(pergunta) == "pt"


@pytest.mark.parametrize("pergunta", [
    "What is the Out-of-Home Treatment (TFD)?",
    "What are the rights of SUS users?",
    "How do I get a free vaccine at the health unit?",
    "Who coordinates health regulation in SUS?",
])
def test_ingles(pergunta):
    assert detectar_idioma(pergunta) == "en"


@pytest.mark.parametrize("pergunta", [
    "¿Qué es el Tratamiento Fuera de Domicilio?",
    "¿Cuáles son los derechos del usuario del SUS?",
    "Cómo me vacuno gratis en la unidad de salud",
    "¿Para qué sirve la Tarjeta Nacional de Salud?",
])
def test_espanhol(pergunta):
    assert detectar_idioma(pergunta) == "es"


def test_aviso_esta_em_portugues():
    assert AVISO_OUTRO_IDIOMA == "Respondo em português."
