"""Anonimiza a pergunta do cidadão antes da busca e do LLM (RF009/RN02)."""
import unicodedata
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import EmailRecognizer
from presidio_anonymizer import AnonymizerEngine

# Só o que identifica o cidadão. LOCATION e ORGANIZATION ficam de fora de
# propósito: o NER do spaCy marca termos do próprio domínio ("SUS", "Sergipe",
# "Atenção Primária", "Política Nacional de Regulação") e a busca perdia
# justamente as palavras-chave da pergunta.
ENTIDADES_PERGUNTA = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER"]

# O NER também erra PERSON em nomes de serviços com maiúscula ("Atenção
# Primária", "Farmácia Popular"). Um "nome" que contém uma destas palavras é
# termo do SUS, não pessoa, e fica na pergunta.
VOCABULARIO_SUS = {
    "atencao", "primaria", "basica", "especializada", "domiciliar", "saude",
    "sus", "rede", "redes", "regulacao", "regulador", "central", "complexo",
    "nucleo", "farmacia", "popular", "programa", "politica", "estrategia",
    "familia", "unidade", "hospital", "pronto", "atendimento", "urgencia",
    "emergencia", "vigilancia", "sanitaria", "secretaria", "ministerio",
    "comissao", "intergestores", "cartao", "nacional", "digital", "cegonha",
    "psicossocial", "medicos", "samu", "ubs", "upa", "caps", "aps", "aes",
    "tratamento", "domicilio", "portaria", "consolidacao", "cuidado", "casa",
}


def _normalizar(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _eh_termo_do_sus(trecho: str) -> bool:
    return any(palavra in VOCABULARIO_SUS for palavra in _normalizar(trecho).split())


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
        deteccoes = [
            d for d in deteccoes
            if not (d.entity_type == "PERSON" and _eh_termo_do_sus(texto[d.start:d.end]))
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
