"""Siglas e nomes por extenso do SUS, para a busca não depender de como o cidadão escreve (F3).

"O que é o TFD?" precisa achar os mesmos trechos que "O que é o Tratamento Fora de Domicílio?".
A expansão vale só para a BUSCA (embedding e busca textual): a pergunta enviada ao LLM e a
gravada no histórico continuam como o cidadão escreveu.
"""
import re
import unicodedata

# sigla -> nome por extenso (como aparece nos documentos oficiais)
SIGLAS = {
    "TFD": "Tratamento Fora de Domicílio",
    "APS": "Atenção Primária à Saúde",
    "RAPS": "Rede de Atenção Psicossocial",
    "CAPS": "Centro de Atenção Psicossocial",
    "UBS": "Unidade Básica de Saúde",
    "UPA": "Unidade de Pronto Atendimento",
    "SAMU": "Serviço de Atendimento Móvel de Urgência",
    "CNS": "Cartão Nacional de Saúde",
    "RAS": "Rede de Atenção à Saúde",
    "PNR-SUS": "Política Nacional de Regulação em Saúde do SUS",
    "CNRAC": "Central Nacional de Regulação de Alta Complexidade",
    "NIR": "Núcleo Interno de Regulação",
    "CaSAPS": "Carteira de Serviços da Atenção Primária",
    "ESF": "Estratégia Saúde da Família",
    "ACS": "Agente Comunitário de Saúde",
    "RUE": "Rede de Atenção às Urgências e Emergências",
}

_LIGACOES = r"(?:\s+(?:de|do|da|dos|das|a|ao|as|às|e)\s+|\s+)"


def _sem_acento(texto: str) -> str:
    """Minúsculas e sem acento, para comparar formas escritas de jeitos diferentes."""
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _padrao_extenso(nome: str) -> re.Pattern:
    """Casa o nome por extenso tolerando a preposição ("Fora do Domicílio" = "Fora de Domicílio")."""
    palavras = [p for p in re.split(r"\s+", _sem_acento(nome)) if p not in {"de", "do", "da", "dos", "das", "a", "ao", "as", "e"}]
    return re.compile(r"\b" + _LIGACOES.join(re.escape(p) for p in palavras) + r"\b")


_PADROES = [(sigla, nome, re.compile(r"(?<![\w-])" + re.escape(sigla.lower()) + r"(?![\w-])"), _padrao_extenso(nome))
            for sigla, nome in SIGLAS.items()]


def expandir_para_busca(pergunta: str) -> str:
    """Acrescenta à pergunta o nome por extenso de cada sigla do SUS que ela usa."""
    normal = _sem_acento(pergunta)
    extras = []
    for sigla, nome, padrao_sigla, padrao_extenso in _PADROES:
        tem_sigla = bool(padrao_sigla.search(normal))
        tem_extenso = bool(padrao_extenso.search(normal))
        # Só sigla -> nome por extenso. O caminho inverso (acrescentar a sigla a quem escreveu por
        # extenso) piorou o gabarito: a busca textual passa a exigir também a sigla.
        if tem_sigla and not tem_extenso:
            extras.append(nome)
    return f"{pergunta} ({'; '.join(extras)})" if extras else pergunta
