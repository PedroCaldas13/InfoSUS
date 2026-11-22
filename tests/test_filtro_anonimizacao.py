"""Usa o spaCy de verdade (pt_core_news_sm); é pulado se o modelo não existir."""
import pytest

pytest.importorskip("presidio_analyzer")
spacy = pytest.importorskip("spacy")
if not spacy.util.is_package("pt_core_news_sm"):
    pytest.skip("modelo pt_core_news_sm não instalado", allow_module_level=True)

from chat.services.anonimizador import criar_filtro  # noqa: E402


@pytest.fixture(scope="module")
def filtro():
    return criar_filtro()


@pytest.mark.parametrize("pergunta", [
    "Como funciona o SUS em Sergipe?",
    "Quais são as diretrizes da Política Nacional de Regulação?",
    "O que faz a Atenção Primária à Saúde em Aracaju?",
    "Como funciona o TFD no Hospital de Urgência de Sergipe?",
    "Qual é o papel da Atenção Primária na regulação do acesso?",
    "Qual é o papel da Atenção Primária na Rede de Atenção à Saúde?",
    "Como acessar a Farmácia Popular?",
])
def test_termos_do_dominio_sao_preservados(filtro, pergunta):
    assert filtro.filtrar(pergunta) == pergunta


def test_dados_do_cidadao_sao_removidos(filtro):
    pergunta = "Sou Maria de Souza, email maria@gmail.com, telefone (79) 99999-1234. O SUS cobre?"
    filtrada = filtro.filtrar(pergunta)
    for dado in ("Maria de Souza", "maria@gmail.com", "99999-1234"):
        assert dado not in filtrada
    assert "SUS" in filtrada


@pytest.mark.parametrize("pergunta, nome", [
    ("Meu nome é Ana Souza e preciso fazer um exame.", "Ana Souza"),
    ("O doutor João Pereira disse que preciso de cirurgia, como entro na fila?", "João Pereira"),
])
def test_nomes_de_pessoas_continuam_removidos(filtro, pergunta, nome):
    assert nome not in filtro.filtrar(pergunta)
