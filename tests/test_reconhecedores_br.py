"""Testes dos reconhecedores compartilhados de CPF e CNS (core/reconhecedores_br.py)."""
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
import pytest
import spacy

from core.reconhecedores_br import cns_valido, cpf_valido, reconhecedores_cpf_cns


def test_cpf_valido_e_invalido():
    assert cpf_valido("111.444.777-35") is True
    assert cpf_valido("52998224725") is True
    assert cpf_valido("123.456.789-09") is True  # 09 é o DV real de 123456789
    assert cpf_valido("111.111.111-11") is False
    assert cpf_valido("123.456.789-00") is False


def test_cns_valido_e_invalido():
    # Provisório válido (7*15 + 5*1 = 110, divisível por 11)
    assert cns_valido("700000000000005") is True
    assert cns_valido("700 0000 0000 0005") is True
    assert cns_valido("700000000000000") is False
    # Definitivo válido (1*15 + 7*1 = 22, divisível por 11, e termina em 000x/001x)
    assert cns_valido("100000000000007") is True
    assert cns_valido("100000000000001") is False


def test_modo_ingestao_exige_digito_verificador_e_chat_mascara_mesmo_errado():
    if not spacy.util.is_package("pt_core_news_sm"):
        pytest.skip("modelo pt_core_news_sm não instalado")

    provedor = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "pt", "model_name": "pt_core_news_sm"}],
    })
    nlp = provedor.create_engine()

    motor_chat = AnalyzerEngine(nlp_engine=nlp, supported_languages=["pt"])
    for r in reconhecedores_cpf_cns(validar=False):
        motor_chat.registry.add_recognizer(r)

    motor_doc = AnalyzerEngine(nlp_engine=nlp, supported_languages=["pt"])
    for r in reconhecedores_cpf_cns(validar=True):
        motor_doc.registry.add_recognizer(r)

    # Número inválido no dígito verificador: chat mascara, ingestão preserva
    texto_invalido = "Processo 123.456.789-00 e registro 700000000000000"
    assert len(motor_chat.analyze(text=texto_invalido, language="pt", entities=["BR_CPF", "BR_CNS"])) == 2
    assert motor_doc.analyze(text=texto_invalido, language="pt", entities=["BR_CPF", "BR_CNS"]) == []

    # Número com dígito verificador válido: ambos detectam
    texto_valido = "CPF 111.444.777-35 e CNS 700 0000 0000 0005"
    assert len(motor_doc.analyze(text=texto_valido, language="pt", entities=["BR_CPF", "BR_CNS"])) == 2


def test_f12_telefone_plausivel_nao_aceita_numero_de_processo():
    from core.reconhecedores_br import telefone_plausivel
    assert telefone_plausivel("(79) 99876-5432") is True
    assert telefone_plausivel("79 3214-5678") is True
    assert telefone_plausivel("123.456.789-00") is False   # formato de CPF/processo
    assert telefone_plausivel("3214-5678") is False        # sem DDD, na ingestão não dá para saber
