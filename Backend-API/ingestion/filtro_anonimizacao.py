from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import EmailRecognizer
from presidio_anonymizer import AnonymizerEngine


class FiltroAnonimizacao:
    def __init__(self, analisador, anonimizador):
        self.analisador = analisador
        self.anonimizador = anonimizador

    def filtrar(self, texto: str) -> str:
        deteccoes = self.analisador.analyze(text=texto, language="pt")

        deteccoes = [
            deteccao
            for deteccao in deteccoes
            if not (
                deteccao.entity_type == "ORGANIZATION"
                and texto[deteccao.start:deteccao.end].casefold() == "tfd"
            )
        ]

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
