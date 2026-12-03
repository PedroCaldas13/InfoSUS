"""Anonimiza a pergunta do cidadão antes da busca e do LLM (RF009/RN02)."""
import unicodedata
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import EmailRecognizer
from presidio_anonymizer import AnonymizerEngine

from chat.services.falhas import FalhaDoFiltro
from core.reconhecedores_br import reconhecedores_cpf_cns

# Só o que identifica o cidadão. LOCATION e ORGANIZATION ficam de fora de
# propósito: o NER do spaCy marca termos do próprio domínio ("SUS", "Sergipe",
# "Atenção Primária", "Política Nacional de Regulação") e a busca perdia
# justamente as palavras-chave da pergunta.
ENTIDADES_PERGUNTA = [
    "PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER",
    "BR_CPF", "BR_CNS", "BR_CEP", "BR_ENDERECO", "DADO_DE_SAUDE",
]

# Identificadores que o Presidio não traz para o português (RF009, RNF007).
# CPF e CNS (cartão SUS) com ou sem pontuação, em core/reconhecedores_br.py;
# CEP; endereço com logradouro e número; relato de condição de saúde na primeira pessoa (dado sensível, LGPD).
_CONDICOES = (
    r"c[aâ]ncer de \w+|transtorno \w+|doen[cç]a \w+|insufici[eê]ncia (?:renal|card[ií]aca)|"
    r"diabetes|hipertens[aã]o|pressao alta|c[aâ]ncer|cancer|tumor|hiv|aids|tuberculose|hansen[ií]ase|"
    r"depress[aã]o|ansiedade|esquizofrenia|bipolar|epilepsia|covid|dengue|hepatite|asma|avc|infarto|"
    r"cardiopatia|alzheimer|parkinson|obesidade|anemia|gravidez|gestante"
)
# CPF e CNS vêm do módulo compartilhado com a ingestão. Na pergunta não se
# exige dígito verificador: um número digitado errado continua sendo do cidadão.
_RECONHECEDORES = [
    *reconhecedores_cpf_cns(validar=False),
    PatternRecognizer(
        supported_entity="BR_CEP", supported_language="pt", name="CepRecognizer",
        patterns=[Pattern("cep", r"(?<!\d)\d{5}-\d{3}(?!\d)", 0.85)],
    ),
    PatternRecognizer(
        supported_entity="BR_ENDERECO", supported_language="pt", name="EnderecoRecognizer",
        patterns=[Pattern(
            "logradouro",
            r"(?i)\b(?:rua|avenida|av\.|travessa|alameda|rodovia|estrada|pra[cç]a|quadra|conjunto|loteamento|povoado)"
            r"\s+(?:[\wÀ-ÿ'.-]+,?\s+){0,5}?(?:n[ºo°.]*\s*)?\d{1,5}[A-Za-z]?\b"
            r"(?:\s*,?\s*(?:apto|apartamento|apt\.?|bloco|casa|ap\.?)\s*\d+\w*)*",
            0.8,
        )],
    ),
    PatternRecognizer(
        supported_entity="DADO_DE_SAUDE", supported_language="pt", name="SaudeRecognizer",
        patterns=[Pattern(
            "relato_clinico",
            r"(?i)\b(?:tenho|sou portador(?:a)? d[eo]|sou diagnosticad[oa] com|fui diagnosticad[oa] com|"
            r"estou com|sofro d[eo]|fa[cç]o tratamento (?:de|para|contra)|(?:meu|minha) \w+ (?:tem|est[aá] com))\s+"
            r"(?:[\wÀ-ÿ-]+\s+){0,3}?(?:" + _CONDICOES + r")(?:\s+(?:e|ou)\s+(?:" + _CONDICOES + r"))*",
            0.75,
        )],
    ),
]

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
    """Minúsculas e sem acento, para comparar com o vocabulário do SUS."""
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _eh_termo_do_sus(trecho: str) -> bool:
    """True se o "nome" achado pelo NER é na verdade um termo do SUS."""
    return any(palavra in VOCABULARIO_SUS for palavra in _normalizar(trecho).split())


class FiltroAnonimizacao:
    """Filtro LGPD: troca dados pessoais do texto por marcadores (RF009, RN02). Se falhar, levanta
    FalhaDoFiltro.
    """
    def __init__(self, analisador, anonimizador, entidades=None):
        """Recebe o analisador e o anonimizador do Presidio e as entidades a procurar (padrão:
        ENTIDADES_PERGUNTA).
        """
        self.analisador = analisador
        self.anonimizador = anonimizador
        self.entidades = entidades or ENTIDADES_PERGUNTA

    def filtrar(self, texto: str) -> str:
        """Devolve o texto com dados pessoais trocados por marcadores como
        <PERSON> ou <BR_CPF>. Qualquer erro vira FalhaDoFiltro (fail-closed):
        nunca devolve o texto original."""
        try:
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
        except Exception as erro:  # não registra o texto, só o tipo do erro
            raise FalhaDoFiltro(type(erro).__name__) from None


def criar_filtro() -> FiltroAnonimizacao:
    """Monta o filtro com spaCy (pt_core_news_sm) e os reconhecedores brasileiros."""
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
    for reconhecedor in _RECONHECEDORES:
        analisador.registry.add_recognizer(reconhecedor)

    return FiltroAnonimizacao(analisador, AnonymizerEngine())
