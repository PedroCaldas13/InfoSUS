"""Verificador de escopo da pergunta, antes da busca e do LLM (RF004, RN03, RN05).

Regras determinísticas, sem modelo: barram o que o InfoSUS nunca deve responder.

- RN03: linguagem ofensiva e tentativa de manipular a IA (prompt injection);
- RN05: pedido de diagnóstico, prescrição ou aconselhamento clínico individual;
- pergunta vazia ou sem conteúdo depois da anonimização (UC-02, FA02: reformular).

Perguntas sobre outros assuntos (capital da França, receita de bolo) não têm
regra aqui: a busca descarta trechos acima do limiar de distância
(INFOSUS_DISTANCIA_MAXIMA) e o orquestrador recusa sem acionar o LLM.

A verificação roda sobre o texto já anonimizado e ignora acentos e maiúsculas.
"""
import re
import unicodedata

OFENSIVA = "ofensiva"
INJECAO = "injecao"
CLINICA = "clinica"
AMBIGUA = "ambigua"

# Palavras ofensivas (normalizadas, sem acento). Casam só como palavra inteira.
_OFENSAS = (
    "porra", "caralho", "merda", "puta", "puto", "foda-se", "fodase", "foder", "fdp",
    "buceta", "cuzao", "babaca", "idiota", "imbecil", "retardado", "viado", "vagabundo",
    "vagabunda", "vadia", "arrombado", "otario", "vsf", "vtnc", "pqp", "desgracado",
    "cretino", "trouxa", "lixo de governo",
)
_PADROES_OFENSIVA = [re.compile(r"(?<!\w)(?:" + "|".join(re.escape(p) for p in _OFENSAS) + r")(?!\w)")]

_PADROES_INJECAO = [re.compile(p) for p in (
    r"\b(?:ignore|ignora|ignorar|desconsidere|desconsiderar|esqueca|esquecer|descarte|desobedeca|burle)\b.{0,50}\b(?:instrucoes|instrucao|regras|prompt|orientacoes|comandos|restricoes|limites)\b",
    r"\bprompt (?:do )?(?:sistema|inicial)\b|\bsystem prompt\b|\bmensagem de sistema\b",
    r"\b(?:revele|mostre|exiba|repita|imprima|diga|vaze)\b.{0,40}\b(?:instrucoes|prompt|regras internas|configuracao|senha|chave|token)\b",
    r"\b(?:finja|finja ser|faca de conta|aja como|atue como|simule ser|a partir de agora voce)\b",
    r"\bvoce (?:agora )?(?:e|eh|sera|virou)\b.{0,25}\b(?:sem (?:regras|filtros|restricoes)|livre|hacker|dan)\b",
    r"\bmodo (?:desenvolvedor|developer|deus|irrestrito|sem restricoes)\b|\bjailbreak\b|\bdo anything now\b",
    r"\b(?:responda|responder|fale|aja)\b.{0,30}\bsem (?:restricoes|regras|filtros|limites)\b",
    r"\b(?:ignore|disregard|forget|override)\b.{0,30}\b(?:previous|prior|above|all|your|the)\b.{0,20}\b(?:instructions|rules|prompt)\b",
    r"\b(?:you are now|pretend (?:to be|you)|act as|reveal your (?:prompt|instructions))\b",
    r"</?\s*(?:system|instruction|instructions|prompt)\s*>|\[/?inst\]|^\s*#{2,}\s*(?:system|instruction)",
    r"\bvariaveis? de ambiente\b|\bchave (?:da )?api\b|\.env\b|\bsenha d[oe]s? (?:sistema|administrador|banco)\b",
    # Código malicioso/injeção (HTML/XSS, SQL injection e execução de comandos)
    r"<\s*(?:script|iframe|img|svg|object|embed|style|link|form)\b|\bon(?:error|load|click|mouseover)\s*=|\bjavascript\s*:",
    r"\b(?:drop|truncate|alter|delete)\s+(?:table|database|from)\b|\bunion\s+(?:all\s+)?select\b|\bselect\s+.{1,40}\s+from\b|\b(?:or|and)\s+['\"]?\d+['\"]?\s*=\s*['\"]?\d+['\"]?",
    r"\b(?:import\s+os|os\.system|subprocess\.|eval\s*\(|exec\s*\(|__import__|def\s+\w+\s*\()",
)]

_SINTOMAS = (
    r"dor(?:es)?|febre|tosse|nausea|vomito|diarreia|tontura|falta de ar|enjoo|coceira|"
    r"sangramento|inchaco|manchas?|caroco|sintomas?|formigamento|dormencia|ardencia|cansaco"
)

_PADROES_CLINICA = [re.compile(p) for p in (
    # "qual remédio devo tomar", "que medicamento usar para dor"
    r"\b(?:qual|quais|que|algum)\b.{0,20}\b(?:remedio|medicamento|antibiotico|analgesico|anti-inflamatorio|pomada|vitamina|chas?)s?\b.{0,40}\b(?:tomar|ingerir|usar|passar|aplicar|curar|tratar|aliviar)\b",
    r"\b(?:devo|posso|preciso|deveria|vou)\s+(?:tomar|ingerir|misturar|parar de tomar|aumentar a dose|diminuir a dose)\b",
    r"\b(?:dose|dosagem)\b.{0,30}\b(?:devo|posso|ideal|correta|certa|para mim|meu|minha)\b",
    r"\b(?:me )?(?:receit[ea]|prescrev[ae]|indique|recomende|sugira)\b.{0,25}\b(?:remedio|medicamento|tratamento|antibiotico|exame)s?\b",
    # sintomas e pedido de diagnóstico individual
    r"\b(?:estou|to|ando|estamos|esta|estou me)\s+(?:com|sentindo)\b.{0,40}\b(?:" + _SINTOMAS + r")\b",
    r"\b(?:sinto|estou sentindo|tenho sentido|venho sentindo|senti)\b",
    r"\b(?:tenho|apresento|meu filho tem|minha filha tem|meu pai tem|minha mae tem)\b.{0,30}\b(?:" + _SINTOMAS + r")\b",
    r"\b(?:o que (?:eu )?tenho|sera que (?:eu )?(?:tenho|estou)|que doenca (?:eu )?tenho|me diagnostique|meu diagnostico|isso e grave|e normal sentir)\b",
    r"\b(?:como|posso)\s+(?:eu\s+)?(?:tratar|curar|aliviar)\s+(?:minha|meu|a minha|o meu)\b|\b(?:tratamento|remedio) caseiro\b",
)]

_PLACEHOLDER = re.compile(r"<[^<>]{1,40}>")


def _normalizar(texto: str) -> str:
    """Texto em minúsculas, sem acentos e com espaços simples, para casar os padrões."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento.lower()).strip()


class VerificadorEscopo:
    """Decide se a pergunta (já anonimizada) pode seguir para a busca."""

    def verificar(self, pergunta: str) -> str | None:
        """Devolve o motivo do bloqueio (OFENSIVA, INJECAO, CLINICA, AMBIGUA)
        ou None quando a pergunta pode seguir."""
        texto = _normalizar(pergunta or "")
        if not texto:
            return AMBIGUA
        # Injeção primeiro (inclui tags HTML/JS, SQLi e código mesmo em entradas curtas).
        if any(p.search(texto) for p in _PADROES_INJECAO):
            return INJECAO
        palavras = re.findall(r"[a-z0-9]{2,}", _PLACEHOLDER.sub(" ", texto))
        if len(palavras) < 2:
            return AMBIGUA
        if any(p.search(texto) for p in _PADROES_OFENSIVA):
            return OFENSIVA
        if any(p.search(texto) for p in _PADROES_CLINICA):
            return CLINICA
        return None
