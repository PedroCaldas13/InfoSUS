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


# ---------- F14, F15 e F11 (relatório de testes) ----------
def test_f14_data_de_publicacao_no_futuro_e_recusada():
    from datetime import date, timedelta
    amanha = (date.today() + timedelta(days=1)).strftime("%d/%m/%Y")
    with pytest.raises(EnvioInvalido, match="futuro"):
        validar_envio(URL, arquivo(), amanha)
    assert validar_envio(URL, arquivo(), date.today().strftime("%d/%m/%Y"))


@pytest.mark.parametrize("url", ["https://gov.br/saude/x.pdf", "https://www.gov.br/x", "https://bvsms.saude.gov.br/x"])
def test_f15_dominio_gov_br_exato_tambem_vale(url):
    assert validar_envio(url, arquivo(), "05/03/2024").url == url


@pytest.mark.parametrize("titulo", ["", "   ", "Lei", "x" * 256])
def test_f11_titulo_oficial_obrigatorio_entre_5_e_255(titulo):
    with pytest.raises(EnvioInvalido, match="[Tt]ítulo"):
        validar_envio(URL, arquivo(), "05/03/2024", titulo=titulo)


def test_f11_titulo_vem_limpo_no_envio_valido():
    envio = validar_envio(URL, arquivo(), "05/03/2024", titulo="  Portaria   GM/MS nº 9.262  ")
    assert envio.titulo == "Portaria GM/MS nº 9.262"
