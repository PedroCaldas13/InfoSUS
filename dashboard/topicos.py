"""Agrupamento das perguntas por tópico e por semelhança (RF008)."""
import re
import unicodedata
from collections import Counter

OUTROS = "Outros assuntos"

# Ordem importa: vale o primeiro tópico que combinar. Os mais específicos vêm antes.
# Os padrões rodam sobre o texto sem acentos e em minúsculas.
TOPICOS: list[tuple[str, re.Pattern]] = [(nome, re.compile(padrao)) for nome, padrao in [
    ("Transporte e TFD", r"\btfd\b|fora d[oe] domicilio|transporte sanitario|deslocamento|\bcnrac\b|passagem|ajuda de custo"),
    ("Urgência e emergência", r"urgencia|emergencia|\bsamu\b|\bupa\b|pronto[- ]socorro"),
    ("Saúde da mulher e da criança", r"pre[- ]?natal|gestante|gravidez|gestacao|parto|teste do pezinho|crianca|adolescente|puericultura|mulher"),
    ("Saúde bucal", r"odontolog|dentista|dente|saude bucal"),
    ("Medicamentos", r"medicamento|remedio|farmacia|receita medica"),
    ("Vacinação", r"vacina|imunizacao"),
    ("Direitos e deveres do usuário", r"direito|dever|prontuario|segunda opiniao|reclam|ouvidoria|discrimin|religiao|orientacao sexual|recusad|sem senha"),
    ("Regulação e fila de espera", r"regulac|regulador|fila|lista de espera|tempo de espera|protocolo de acesso|\bnir\b|complexo regulador|contratualizacao|\bmira\b|navegacao do cuidado|prioridade|\bpnr\b|plano operativo|portaria 9|servicos? especializados?|atencao especializada|nao existe na minha regiao|cancelad[oa]"),
    ("Rede de Atenção à Saúde", r"rede de atencao|\bras\b|redes? tematicas?|linha de cuidado|gestao de caso|pontos? de atencao|sistemas? logisticos|integracao|\brenast\b|\brnds\b|redes? de pesquisa|redes? de servico"),
    ("Atenção Primária", r"atencao primaria|atencao basica|\bubs\b|posto de saude|unidade basica|saude da familia|\besf\b|agente comunitario"),
]]


def sem_acentos(texto: str) -> str:
    """Texto em minúsculas e sem acentos."""
    base = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def chave(pergunta: str) -> str:
    """Forma comparável da pergunta: sem acento, pontuação, horas ou espaços repetidos.

    "Para que serve o TFD?" e "para que serve o TFD 18:21" têm a mesma chave.
    """
    texto = re.sub(r"\b\d{1,2}[:h]\d{2}\b", " ", sem_acentos(pergunta))
    texto = re.sub(r"[^\w\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def limpar_para_exibir(pergunta: str) -> str:
    """Tira horários (14h30, 14:30) e espaços repetidos da pergunta, para exibi-la."""
    texto = re.sub(r"\s*\b\d{1,2}[:h]\d{2}\b", "", pergunta.strip())
    return re.sub(r"\s+", " ", texto).strip()


def classificar(pergunta: str) -> str:
    """Devolve o tópico do SUS da pergunta (o primeiro padrão que casar) ou o tópico de outros assuntos."""
    texto = sem_acentos(pergunta)
    for nome, padrao in TOPICOS:
        if padrao.search(texto):
            return nome
    return OUTROS


def agrupar(perguntas: list[str], limite: int = 10) -> tuple[list[dict], list[dict]]:
    """Devolve (ranking geral, ranking por tópico), perguntas parecidas somadas.

    Ranking geral: [{"tema", "topico", "quantidade"}], só `limite` itens.
    Por tópico: [{"topico", "quantidade", "perguntas": [{"tema", "quantidade"}]}].
    """
    contagem: Counter[str] = Counter()
    exibicao: dict[str, Counter] = {}
    for texto in perguntas:
        k = chave(texto)
        if not k:
            continue
        contagem[k] += 1
        exibicao.setdefault(k, Counter())[limpar_para_exibir(texto)] += 1

    itens = []
    for k, qtd in contagem.items():
        # o texto mais usado, preferindo o que termina em "?"
        tema = max(exibicao[k].items(), key=lambda par: (par[1], par[0].endswith("?"), -len(par[0])))[0]
        itens.append({"tema": tema, "topico": classificar(tema), "quantidade": qtd})
    itens.sort(key=lambda i: (-i["quantidade"], i["tema"]))

    por_topico: dict[str, dict] = {}
    for item in itens:
        grupo = por_topico.setdefault(item["topico"], {"topico": item["topico"], "quantidade": 0, "perguntas": []})
        grupo["quantidade"] += item["quantidade"]
        if len(grupo["perguntas"]) < limite:
            grupo["perguntas"].append({"tema": item["tema"], "quantidade": item["quantidade"]})
    topicos = sorted(por_topico.values(), key=lambda g: (g["topico"] == OUTROS, -g["quantidade"], g["topico"]))
    return itens[:limite], topicos
