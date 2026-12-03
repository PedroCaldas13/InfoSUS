"""Citações [n] nas respostas do modelo: validação, fontes e detecção de recusa (RF003, RN01, RN04)."""
import re

from chat.services.resultado import RESPOSTA_SEM_INFORMACAO, FonteCitada

_GRUPO_ENTRE_COLCHETES = re.compile(r"\[([^\[\]]*)\]")


def agrupar_fontes(trechos: list[tuple[str, str, str, float]],
                   citados: set[int] | None = None) -> list[FonteCitada]:
    """Uma fonte por documento, com os números dos trechos que vieram dele.

    Os números são os mesmos que o LLM usa nas citações ([1], [3]...). Com
    `citados`, só entram os trechos que a resposta realmente cita (RF003, RN04):
    um trecho recuperado e não citado não vira cartão de fonte.
    """
    fontes: dict[str, FonteCitada] = {}
    for numero, (_, titulo, url, _) in enumerate(trechos, start=1):
        if citados is not None and numero not in citados:
            continue
        fonte = fontes.setdefault(url, FonteCitada(titulo, url, []))
        fonte.trechos.append(numero)
    return list(fontes.values())


def validar_citacoes(resposta: str, quantidade_trechos: int) -> tuple[str, int]:
    """Mantém só citações de trechos que existem e no formato [n] (RN04).

    "[1§2º]" vira "[1]"; "[7]" com 3 trechos, "[Art. 21]" e "[51 I]" são
    removidos. Colchetes sem número nem "Art" não são citação e ficam.
    Devolve o texto corrigido e quantas citações foram removidas.
    """
    removidas = 0

    def corrigir(grupo: re.Match) -> str:
        """Corrige um grupo entre colchetes: mantém só números de trechos que existem e devolve
        vazio se nenhum for válido.
        """
        nonlocal removidas
        conteudo = grupo.group(1)
        if not re.search(r"\d|\bart", conteudo, re.IGNORECASE):
            return grupo.group(0)
        numeros = []
        for parte in conteudo.split(","):
            inicio = re.match(r"\s*(?:(?:trechos?|fontes?|documentos?)\s*)?(\d+)", parte, re.IGNORECASE)
            if inicio and 1 <= int(inicio.group(1)) <= quantidade_trechos:
                numeros.append(int(inicio.group(1)))
            else:
                removidas += 1
        if not numeros:
            return ""
        return "[" + ", ".join(str(n) for n in dict.fromkeys(numeros)) + "]"

    texto = _GRUPO_ENTRE_COLCHETES.sub(corrigir, resposta)
    texto = re.sub(r"[ \t]+([.,;:])", r"\1", texto)      # espaço que sobrou antes da pontuação
    texto = re.sub(r"[ \t]{2,}", " ", texto).strip()
    return texto, removidas


def numeros_citados(resposta: str) -> set[int]:
    """Números [n] que aparecem na resposta (já validada por validar_citacoes)."""
    numeros: set[int] = set()
    for grupo in _GRUPO_ENTRE_COLCHETES.findall(resposta):
        numeros.update(int(n) for n in re.findall(r"\d+", grupo))
    return numeros


def e_recusa(resposta: str) -> bool:
    """True se o modelo respondeu com a frase padrão de "sem informação"."""
    def limpar(t: str) -> str:
        """Deixa só palavras em minúsculas, para comparar textos sem pontuação."""
        return re.sub(r"\W+", " ", t.lower()).strip()
    return limpar(RESPOSTA_SEM_INFORMACAO)[:30] in limpar(resposta)


# Texto mínimo para uma resposta valer como resposta (F17): "[1], [2], [3]" sozinho, sem nenhuma
# palavra, não informa nada.
MINIMO_DE_TEXTO = 3


def so_citacoes(resposta: str) -> bool:
    """True quando, tirando as citações [n] e a pontuação, sobra quase nada de texto."""
    texto = _GRUPO_ENTRE_COLCHETES.sub(" ", resposta or "")
    return len(re.sub(r"[\W_]+", "", texto)) < MINIMO_DE_TEXTO
