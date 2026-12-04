"""Anonimiza a pergunta do cidadão antes da busca e do LLM (RF009/RN02)."""
import re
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
    "BR_RG", "BR_DATA_NASCIMENTO", "BR_TELEFONE",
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
        patterns=[
            Pattern("cep", r"(?<!\d)\d{5}-\d{3}(?!\d)", 0.85),
            # só dígitos, com a palavra CEP antes (F5): "CEP 49000000"
            Pattern("cep_rotulado", r"(?i)\bcep\s*:?\s*\d{5}\.?-?\d{3}(?!\d)", 0.85),
        ],
    ),
    # F5: RG, data de nascimento e telefone sem DDD só com a palavra que os identifica, para não
    # apagar número de lei, portaria, processo ou valor.
    PatternRecognizer(
        supported_entity="BR_RG", supported_language="pt", name="RgRecognizer",
        patterns=[Pattern(
            "rg",
            r"(?i)\b(?:rg|r\.g\.|identidade|carteira de identidade)(?:\s+(?:n[º°o.]*|n[uú]mero|[ée]|:))*\s*:?\s*"
            r"\d{1,2}\.?\d{3}\.?\d{3}-?[\dxX]?(?!\d)",
            0.85,
        )],
    ),
    PatternRecognizer(
        supported_entity="BR_DATA_NASCIMENTO", supported_language="pt", name="NascimentoRecognizer",
        patterns=[Pattern(
            "nascimento",
            r"(?i)\b(?:nasci(?:do|da)?(?:\s+(?:em|no dia|dia))?|data de nascimento|nascimento|"
            r"anivers[aá]rio)(?:\s+(?:[ée]|:))?\s*:?\s*\d{1,2}(?:/\d{1,2}/\d{2,4}|\s+de\s+[a-zç]+(?:\s+de\s+\d{4})?)",
            0.85,
        )],
    ),
    PatternRecognizer(
        supported_entity="BR_TELEFONE", supported_language="pt", name="TelefoneCurtoRecognizer",
        patterns=[Pattern(
            "telefone_sem_ddd",
            r"(?i)\b(?:tel(?:efone)?|fone|celular|cel|zap|whats(?:app)?|contato|liga[r]?|ligue|n[uú]mero)\b"
            r"\D{0,15}(?<!\d)9?\d{4}[-.\s]?\d{4}(?!\d)",
            0.8,
        )],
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


# Palavras comuns que o NER marca como PERSON quando começam a frase ("Quero", "Tenho": achado na
# correção da Fase 1) e figuras históricas do SUS citadas nos documentos (relatório F20).
PALAVRAS_QUE_NAO_SAO_NOME = {
    "quero", "queria", "tenho", "tinha", "preciso", "precisava", "gostaria", "posso", "pode", "sou",
    "estou", "esta", "estava", "fui", "vou", "moro", "trabalho", "oi", "ola", "bom", "boa", "dia",
    "tarde", "noite", "obrigado", "obrigada", "por", "favor", "como", "qual", "quais", "onde",
    "quando", "quem", "porque", "existe", "existem", "meu", "minha", "nosso", "nossa", "ajuda",
    "duvida", "pergunta", "saber", "explique", "explica", "me", "diga", "fale", "informe",
}
FIGURAS_HISTORICAS = {
    "sergio arouca", "oswaldo cruz", "carlos chagas", "adolfo lutz", "vital brazil", "emilio ribas",
    "zilda arns", "nise da silveira", "david capistrano",
}

# Recorte de "Tenho diabetes" / "minha mãe tem câncer de mama": devolve a condição sem o vínculo.
_CONDICAO_NO_RELATO = re.compile(r"(?i)\b(" + _CONDICOES + r")\b")


def _normalizar(texto: str) -> str:
    """Minúsculas e sem acento, para comparar com o vocabulário do SUS."""
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _eh_termo_do_sus(trecho: str) -> bool:
    """True se o "nome" achado pelo NER é na verdade um termo do SUS."""
    return any(palavra in VOCABULARIO_SUS for palavra in _normalizar(trecho).split())


def _nao_e_nome(trecho: str) -> bool:
    """True se o "nome" achado pelo NER é termo do SUS, palavra comum ou figura histórica."""
    normal = _normalizar(trecho).strip(" ,.!?;:")
    palavras = re.findall(r"[a-z]+", normal)
    return (_eh_termo_do_sus(trecho) or not palavras or all(p in PALAVRAS_QUE_NAO_SAO_NOME for p in palavras)
            or any(figura in normal for figura in FIGURAS_HISTORICAS))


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

    def _detectar(self, texto: str):
        """Dados pessoais achados, sem os falsos nomes (termos do SUS, palavras comuns)."""
        deteccoes = self.analisador.analyze(text=texto, language="pt", entities=self.entidades)
        return [d for d in deteccoes if not (d.entity_type == "PERSON" and (
            _nao_e_nome(texto[d.start:d.end]) or self._palavra_comum_no_comeco(texto, d)))]

    def _palavra_comum_no_comeco(self, texto: str, deteccao) -> bool:
        """True se o "nome" é uma palavra só, no começo de uma frase, e deixa de ser nome quando
        escrito em minúscula. O NER toma por nome qualquer palavra com maiúscula no começo
        ("Quantas", "Consultas", "Enfermeiros"); um nome de verdade ("Maria", "Pedro") continua
        sendo achado em minúscula. Uma lista de palavras nunca cobriria todos os casos.
        """
        palavra = texto[deteccao.start:deteccao.end]
        antes = texto[:deteccao.start].rstrip()
        if not re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ]+", palavra) or (antes and antes[-1] not in ".!?:;\n"):
            return False
        minuscula = texto[:deteccao.start] + palavra.lower() + texto[deteccao.end:]
        nomes = self.analisador.analyze(text=minuscula, language="pt", entities=["PERSON"])
        return not any(n.start < deteccao.end and deteccao.start < n.end for n in nomes)

    def filtrar(self, texto: str) -> str:
        """Devolve o texto com dados pessoais trocados por marcadores como
        <PERSON> ou <BR_CPF>. Qualquer erro vira FalhaDoFiltro (fail-closed):
        nunca devolve o texto original."""
        return self.filtrar_com_tema(texto)[0]

    def filtrar_com_tema(self, texto: str) -> tuple[str, str]:
        """Devolve (texto para gravar, texto para consultar).

        O de gravar é o de sempre, todo anonimizado. No de consultar, o relato de saúde
        ("Tenho diabetes") vira só o tema ("pessoa com diabetes"): a busca e o LLM sabem do que se
        trata, mas nada liga a doença a alguém, e esse texto nunca é gravado (relatório F20).
        Qualquer erro vira FalhaDoFiltro (fail-closed)."""
        try:
            deteccoes = self._detectar(texto)
            gravar = self.anonimizador.anonymize(text=texto, analyzer_results=deteccoes).text
            sem_saude = [d for d in deteccoes if d.entity_type != "DADO_DE_SAUDE"]
            consultar = self.anonimizador.anonymize(text=texto, analyzer_results=sem_saude).text
            for d in sorted((d for d in deteccoes if d.entity_type == "DADO_DE_SAUDE"),
                            key=lambda d: d.start, reverse=True):
                relato = texto[d.start:d.end]
                condicoes = _CONDICAO_NO_RELATO.findall(relato)
                tema = "pessoa com " + " e ".join(condicoes) if condicoes else "<DADO_DE_SAUDE>"
                consultar = consultar.replace(relato, tema, 1)
            return gravar, consultar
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
