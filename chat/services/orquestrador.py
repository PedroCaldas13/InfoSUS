import re

from chat.services.prompt import montar_prompt

RESPOSTA_SEM_INFORMACAO = "Não encontrei informação suficiente nos documentos consultados."


def agrupar_fontes(trechos: list[tuple[str, str, str, float]],
                   citados: set[int] | None = None) -> list[dict]:
    """Uma fonte por documento, com os números dos trechos que vieram dele.

    Os números são os mesmos que o LLM usa nas citações ([1], [3]...). Com
    `citados`, só entram os trechos que a resposta realmente cita (RF003, RN04):
    um trecho recuperado e não citado não vira cartão de fonte.
    """
    fontes: dict[str, dict] = {}
    for numero, (_, titulo, url, _) in enumerate(trechos, start=1):
        if citados is not None and numero not in citados:
            continue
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
        return re.sub(r"\W+", " ", t.lower()).strip()
    return limpar(RESPOSTA_SEM_INFORMACAO)[:30] in limpar(resposta)


class OrquestradorDeChat:
    """Coordena a consulta: busca, prompt, LLM e validação das citações.

    O resultado sempre traz "fora_escopo": True quando nenhuma resposta
    fundamentada pôde ser dada (RF004, RN01) e, nesse caso, nunca traz fontes.
    """

    def __init__(self, filtro, recuperador, cliente):
        self.filtro = filtro
        self.recuperador = recuperador
        self.cliente = cliente

    def responder(self, pergunta: str) -> dict:
        """Filtra a pergunta (LGPD) e responde. Pergunta vazia levanta ValueError."""
        pergunta = pergunta.strip()
        if not pergunta:
            raise ValueError("Digite uma pergunta.")

        return self.responder_filtrada(self.filtro.filtrar(pergunta))

    def responder_filtrada(self, pergunta_filtrada: str) -> dict:
        """Responde uma pergunta que já passou pelo filtro de anonimização."""
        trechos = self.recuperador.buscar(pergunta_filtrada)

        if not trechos:
            return {"resposta": RESPOSTA_SEM_INFORMACAO, "fontes": [], "fora_escopo": True}

        mensagens = montar_prompt(pergunta_filtrada, trechos)
        resposta_bruta = self.cliente.gerar_resposta(mensagens)
        resposta, removidas = validar_citacoes(resposta_bruta, len(trechos))
        citados = numeros_citados(resposta)

        # Sem citação válida a resposta não tem fonte (RN04) e, sem fonte, não
        # há como mostrá-la como informação oficial (RN01): vira recusa.
        if e_recusa(resposta_bruta) or not citados:
            return {
                "resposta": RESPOSTA_SEM_INFORMACAO,
                "fontes": [],
                "fora_escopo": True,
                "resposta_bruta": resposta_bruta,
                "citacoes_removidas": removidas,
            }

        return {
            "resposta": resposta,
            "fontes": agrupar_fontes(trechos, citados),
            "fora_escopo": False,
            "resposta_bruta": resposta_bruta,
            "citacoes_removidas": removidas,
        }
