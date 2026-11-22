from knowledge.services.separador import contar_tokens, limpar_ruido_ocr, separar_por_secoes, separar_secoes, separar_texto

MARKDOWN = """## Portaria GM/MS Nº 1, DE 1 DE JANEIRO DE 2025

Institui a política de teste.

CAPÍTULO I

DAS DISPOSIÇÕES GERAIS

Art. 1º Fica instituída a política de teste.

Art. 2º São diretrizes da política:

CAPÍTULO II

DO FINANCIAMENTO

Art. 3º O financiamento é tripartite.
"""


def test_secoes_seguem_titulos_e_juntam_nome_do_capitulo():
    titulos = [titulo for titulo, _ in separar_secoes(MARKDOWN)]
    assert titulos == [
        "Portaria GM/MS Nº 1, DE 1 DE JANEIRO DE 2025",
        "CAPÍTULO I - DAS DISPOSIÇÕES GERAIS",
        "CAPÍTULO II - DO FINANCIAMENTO",
    ]


def test_trecho_comeca_com_o_titulo_da_secao(tokenizer):
    trechos = separar_por_secoes(MARKDOWN, tokenizer)
    assert any(t.startswith("CAPÍTULO II - DO FINANCIAMENTO") and "Art. 3º" in t for t in trechos)


def test_artigos_de_capitulos_diferentes_nao_se_misturam(tokenizer):
    for trecho in separar_por_secoes(MARKDOWN, tokenizer):
        assert not ("Art. 1º" in trecho and "Art. 3º" in trecho)


def test_artigo_que_cabe_nao_e_cortado(tokenizer):
    trechos = separar_por_secoes(MARKDOWN, tokenizer, tamanho=50)
    assert any("Art. 1º Fica instituída a política de teste." in t for t in trechos)


def test_nenhum_trecho_passa_do_limite(tokenizer):
    longo = "## Seção\n\n" + "Art. 9º " + "palavra " * 1000
    trechos = separar_por_secoes(longo, tokenizer, tamanho=100, sobreposicao=10)
    assert len(trechos) > 1
    assert all(contar_tokens(t, tokenizer) <= 100 for t in trechos)


def test_janela_nao_corta_palavras(tokenizer):
    texto = " ".join(f"palavra{i}" for i in range(300))
    for trecho in separar_texto(texto, tokenizer, tamanho=50, sobreposicao=5):
        for parte in trecho.split():
            assert parte.startswith("palavra")


def test_limpa_ruido_de_ocr_sem_apagar_texto_legitimo():
    assert limpar_ruido_ocr("Ao   o  Ss s      dd es assumidas e metas") .strip() == "assumidas e metas"
    assert limpar_ruido_ocr("Art. 5º, § 1º, I e II, da Constituição") == "Art. 5º, § 1º, I e II, da Constituição"
    assert limpar_ruido_ocr("neces- sidades de saúde") == "necessidades de saúde"
    assert limpar_ruido_ocr("VIII- participação em fóruns") == "VIII- participação em fóruns"


def test_titulo_colado_pelo_ocr_vira_secao():
    titulos = [t for t, _ in separar_secoes("CAPÍTULOI DAS REDES\n\nArt. 3° São Redes Temáticas.")]
    assert titulos == ["CAPÍTULOI DAS REDES"]


def test_referencia_de_publicacao_nao_vira_titulo():
    titulos = [t for t, _ in separar_secoes("## ANEXO\n\nSeção 1, de 26 de janeiro de 2012, p. 45;")]
    assert titulos == ["ANEXO"]


DEFINICOES = """CAPÍTULO I

DAS DISPOSIÇÕES GERAIS

Art. 4º Para fins desta Portaria, adotam-se os seguintes conceitos:

I - microrregulação: conjunto de ações regulatórias no âmbito dos estabelecimentos;

II - navegação do cuidado: conjunto de ações sobre a jornada do usuário;

III - protocolo de acesso: documento que contém diretrizes e regramentos;

Art. 5º São diretrizes da política a equidade e a integralidade.
"""


def test_lista_de_definicoes_vira_um_trecho_por_definicao_com_caput(tokenizer):
    trechos = separar_por_secoes(DEFINICOES, tokenizer)
    definicoes = [t for t in trechos if "conceitos:" in t]
    assert len(definicoes) == 3
    assert all(t.startswith("CAPÍTULO I - DAS DISPOSIÇÕES GERAIS\n\nArt. 4º") for t in definicoes)
    assert sum("navegação do cuidado" in t for t in trechos) == 1


def test_artigo_seguinte_nao_entra_no_trecho_das_definicoes(tokenizer):
    trechos = separar_por_secoes(DEFINICOES, tokenizer)
    assert not any("Art. 5º" in t and "conceitos:" in t for t in trechos)


def test_corrige_artigo_sem_a_da_conversao_do_html():
    from knowledge.services.separador import limpar_ruido_ocr
    assert limpar_ruido_ocr("rt. 17. A regulação deve").startswith("Art. 17.")


def test_descarta_paragrafo_ilegivel():
    from knowledge.services.separador import eh_ilegivel
    assert eh_ilegivel("om osred o d ree r riso r oxt r-s dss rs das implementação da RAS:")
    assert not eh_ilegivel("A Atenção Primária à Saúde é o centro de comunicação da RAS.")
