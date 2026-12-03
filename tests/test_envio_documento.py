"""Validação do envio de documentos (sem Django: usa um arquivo de mentira)."""
from types import SimpleNamespace

import pytest

from knowledge.services.validacao import EXTENSOES_ACEITAS, EnvioInvalido, EnvioValido, validar_envio

URL = "https://www.gov.br/saude/portaria.pdf"


def arquivo(nome="portaria.pdf", tamanho=1000):
    return SimpleNamespace(name=nome, size=tamanho)


def test_envio_valido_devolve_url_extensao_e_data():
    assert validar_envio(URL, arquivo("Portaria.PDF"), "05/03/2024") == EnvioValido(URL, ".pdf", "05/03/2024")


@pytest.mark.parametrize("url", [
    "", "http://www.gov.br/x", "https://exemplo.com/x", "https://gov.br.evil.com/x", None, 123, "https://[::1/x",
])
def test_url_que_nao_e_oficial_e_recusada(url):
    with pytest.raises(EnvioInvalido, match="gov.br"):
        validar_envio(url, arquivo(), "05/03/2024")


@pytest.mark.parametrize("arq", [None, arquivo("x.docx"), arquivo("x.pdf", 0), arquivo("x.pdf", 10 * 1024 * 1024 + 1)])
def test_arquivo_ausente_de_outro_tipo_ou_fora_do_tamanho_e_recusado(arq):
    with pytest.raises(EnvioInvalido, match="10 MB"):
        validar_envio(URL, arq, "05/03/2024")


@pytest.mark.parametrize("data", ["", None, "2024-03-05", "31/02/2024"])
def test_data_invalida_e_recusada(data):
    with pytest.raises(EnvioInvalido, match="Data"):
        validar_envio(URL, arquivo(), data)


def test_extensoes_aceitas_sao_as_que_o_leitor_sabe_preparar():
    from knowledge.services.leitor import PREPARADORES
    assert EXTENSOES_ACEITAS == set(PREPARADORES)
