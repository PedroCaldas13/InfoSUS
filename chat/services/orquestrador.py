import re

from chat.services.prompt import montar_prompt

RESPOSTA_SEM_INFORMACAO = "Não encontrei informação suficiente nos documentos consultados."


def agrupar_fontes(trechos: list[tuple[str, str, str, float]]) -> list[dict]:
    """Uma fonte por documento, com os números dos trechos que vieram dele.

    Os números são os mesmos que o LLM usa nas citações ([1], [3]...).
    """
    fontes: dict[str, dict] = {}
    for numero, (_, titulo, url, _) in enumerate(trechos, start=1):
        fonte = fontes.setdefault(url, {"titulo": titulo, "url": url, "trechos": []})
        fonte["trechos"].append(numero)
    return list(fontes.values())


_GRUPO_ENTRE_COLCHETES = re.compile(r"\[([^\[\]]*)\]")


def validar_citacoes(resposta: str, quantidade_trechos: int) -> tuple[str, int]:
    """Mantém só citações de trechos que existem e no formato [n] (RN04).

    "[1§2º]" vira "[1]"; "[7]" com 3 trechos, "[Art. 21]" e "[51 I]" são
    removidos. Colchetes sem número nem "Art" não são citação e ficam.
    Devolve o texto corrigido e quantas citações foram removidas.
    """
    removidas = 0

    def corrigir(grupo: re.Match) -> str:
        nonlocal removidas
        conteudo = grupo.group(1)
        if not re.search(r"\d|\bart", conteudo, re.IGNORECASE):
            return grupo.group(0)
        numeros = []
        for parte in conteudo.split(","):
            inicio = re.match(r"\s*(\d+)", parte)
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


class OrquestradorDeChat:
    def __init__(self, filtro, recuperador, cliente):
        self.filtro = filtro
        self.recuperador = recuperador
        self.cliente = cliente

    def responder(self, pergunta: str) -> dict:
        pergunta = pergunta.strip()
        if not pergunta:
            raise ValueError("Digite uma pergunta.")

        return self.responder_filtrada(self.filtro.filtrar(pergunta))

    def responder_filtrada(self, pergunta_filtrada: str) -> dict:
        trechos = self.recuperador.buscar(pergunta_filtrada)

        if not trechos:
            return {"resposta": RESPOSTA_SEM_INFORMACAO, "fontes": []}

        mensagens = montar_prompt(pergunta_filtrada, trechos)
        resposta_bruta = self.cliente.gerar_resposta(mensagens)
        resposta, removidas = validar_citacoes(resposta_bruta, len(trechos))

        return {
            "resposta": resposta,
            "fontes": agrupar_fontes(trechos),
            "resposta_bruta": resposta_bruta,
            "citacoes_removidas": removidas,
        }
