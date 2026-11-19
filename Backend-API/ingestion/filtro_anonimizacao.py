"""Anonimiza a pergunta do cidadão antes da busca e do LLM (RF009/RN02)."""
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import EmailRecognizer
from presidio_anonymizer import AnonymizerEngine

# Só o que identifica o cidadão. LOCATION e ORGANIZATION ficam de fora de
# propósito: o NER do spaCy marca termos do próprio domínio ("SUS", "Sergipe",
# "Atenção Primária", "Política Nacional de Regulação") e a busca perdia
# justamente as palavras-chave da pergunta.
ENTIDADES_PERGUNTA = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER"]


class FiltroAnonimizacao:
    def __init__(self, analisador, anonimizador, entidades=None):
        self.analisador = analisador
        self.anonimizador = anonimizador
        self.entidades = entidades or ENTIDADES_PERGUNTA

    def filtrar(self, texto: str) -> str:
        deteccoes = self.analisador.analyze(
            text=texto,
            language="pt",
            entities=self.entidades,
        )
        resultado = self.anonimizador.anonymize(
            text=texto,
            analyzer_results=deteccoes,
        )
        return resultado.text


def criar_filtro() -> FiltroAnonimizacao:
    configuracao = {
        "nlp_engine_name": "spacy",
        "models": [
            {"lang_code": "pt", "model_name": "pt_core_news_sm"},
        ],
    }

    provedor = NlpEngineProvider(nlp_configuration=configuracao)
    analisador = AnalyzerEngine(
        nlp_engine=provedor.create_engine(),
        supported_languages=["pt"],
    )
    analisador.registry.add_recognizer(EmailRecognizer(supported_language="pt"))

    return FiltroAnonimizacao(analisador, AnonymizerEngine())
