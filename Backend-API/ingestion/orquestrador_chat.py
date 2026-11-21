import re
import unicodedata

from recuperador import recuperar_documento


SEM_EVIDENCIA = "Não encontrei informação suficiente nos documentos consultados."


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.split())


def corpo_do_trecho(texto: str) -> str:
    # O indexador do InfoSUS põe a referência na primeira linha.
    primeira, quebra, restante = texto.strip().partition("\n")
    if quebra and re.search(r"\bArt\.\s*\d+", primeira, re.IGNORECASE):
        return restante.strip()
    return texto.strip()


def buscar_definicao(
    pergunta: str,
    corpos: list[str],
) -> tuple[int, str] | None:
    if not re.search(r"\b(para que serve|qual (?:e )?a finalidade)\b", normalizar(pergunta)):
        return None

    # Na pergunta de teste, captura TFD de "(TFD)".
    siglas = re.findall(r"\(([A-Z][A-Z0-9-]{1,11})\)", pergunta)
    if len(siglas) != 1:
        return None

    sigla = re.escape(siglas[0])

    # Exige que a sigla seja o sujeito da definição.
    # Uma enumeração que apenas mencione a sigla não satisfaz o padrão.
    padrao = re.compile(
        rf"(?:^|(?<=[.!?])\s+|\n+)"
        rf"(?:§\s*\d+[º°o]?\s*)?"
        rf"(?P<frase>(?:(?:O|A)\s+)?{sigla}\s+"
        rf"(?:constitui|serve para|destina-se a|tem por finalidade|"
        rf"tem como finalidade|é destinado a|é destinada a)\b"
        rf"[^.!?\n]*(?:[.!?]|$))",
        re.IGNORECASE,
    )

    definicoes = []
    for numero, corpo in enumerate(corpos, start=1):
        for trecho in padrao.finditer(corpo):
            definicoes.append((numero, trecho.group("frase").strip()))

    if len(definicoes) == 1:
        return definicoes[0]
    return None


class OrquestradorDeChat:
    def __init__(self, filtro, gerador, cliente):
        self.filtro = filtro
        self.gerador = gerador
        self.cliente = cliente

    def responder(self, pergunta: str) -> dict:
        pergunta = pergunta.strip()
        if not pergunta:
            raise ValueError("Digite uma pergunta.")

        filtrada = self.filtro.filtrar(pergunta)
        trechos = recuperar_documento(filtrada, self.gerador)

        fontes = []
        contextos = []

        for numero, (texto, titulo, url, _) in enumerate(trechos, start=1):
            contextos.append(texto)
            fontes.append({
                "numero": numero,
                "titulo": titulo,
                "url": url,
                "referencia": texto.partition("\n")[0].strip(),
            })

        resultado = {
            "resposta": SEM_EVIDENCIA,
            "fontes": fontes,
            "pergunta_filtrada": filtrada,
            "contextos": contextos,
        }

        if not contextos:
            return resultado

        pergunta_normalizada = normalizar(filtrada)

        # No chat atual, "minha UBS" e "UBS do meu bairro" não identificam
        # uma unidade. Essa pergunta exige identificação antes da consulta.
        pergunta_horario = re.search(
            r"\b(horarios?|horas?|abre|fecha)\b", pergunta_normalizada
        )
        unidade_indefinida = re.search(
            r"\b(minha ubs|ubs do meu bairro|unidade do meu bairro)\b",
            pergunta_normalizada,
        )
        if pergunta_horario and unidade_indefinida:
            return resultado

        corpos = [corpo_do_trecho(texto) for texto in contextos]

        definicao = buscar_definicao(filtrada, corpos)
        if definicao is not None:
            numero, evidencia = definicao
        else:
            numero, evidencia = self.cliente.selecionar_evidencia(filtrada, corpos)
            if numero is None:
                return resultado

            # Aceita diferenças de quebra de linha e espaçamento.
            # As palavras, os números e a pontuação precisam vir da fonte.
            evidencia = " ".join(evidencia.split())
            corpo_escolhido = " ".join(corpos[numero - 1].split())
            if evidencia not in corpo_escolhido:
                return resultado

        resultado["resposta"] = f"[{numero}] {evidencia}"
        return resultado
