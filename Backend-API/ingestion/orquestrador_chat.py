from montador_prompt import montar_prompt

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


class OrquestradorDeChat:
    def __init__(self, filtro, recuperador, cliente):
        self.filtro = filtro
        self.recuperador = recuperador
        self.cliente = cliente

    def responder(self, pergunta: str) -> dict:
        pergunta = pergunta.strip()
        if not pergunta:
            raise ValueError("Digite uma pergunta.")

        pergunta_filtrada = self.filtro.filtrar(pergunta)
        trechos = self.recuperador.buscar(pergunta_filtrada)

        if not trechos:
            return {"resposta": RESPOSTA_SEM_INFORMACAO, "fontes": []}

        mensagens = montar_prompt(pergunta_filtrada, trechos)
        resposta = self.cliente.gerar_resposta(mensagens)

        return {"resposta": resposta, "fontes": agrupar_fontes(trechos)}
