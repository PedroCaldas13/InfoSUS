"""Divide o markdown de uma portaria em trechos (chunks) para o embedding.

Estratégia:
1. Separa o texto em SEÇÕES pelos títulos (linhas "## ..." do Docling ou
   parágrafos que começam com TÍTULO, CAPÍTULO, SEÇÃO, ANEXO).
2. Dentro de cada seção, junta PARÁGRAFOS inteiros (artigos, incisos) até o
   limite de tokens, para não cortar um artigo no meio quando ele cabe.
3. Parágrafo maior que o limite é cortado por janela de tokens com sobreposição.
4. Cada trecho começa com o título da sua seção: o embedding ganha contexto e a
   citação mostra de onde o trecho veio (RN04).
"""
import re

TAMANHO_PADRAO = 350  # tokens; o multilingual-e5-small aceita até 512
SOBREPOSICAO_PADRAO = 40

_TITULO_MARKDOWN = re.compile(r"^#{1,6}\s+(.*)$")
_TITULO_LEGAL = re.compile(r"^(T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|ANEXO)\b", re.IGNORECASE)


def contar_tokens(texto: str, tokenizer) -> int:
    return len(tokenizer(texto, add_special_tokens=False, verbose=False)["input_ids"])


def separar_texto(
    texto: str,
    tokenizer,
    tamanho: int = TAMANHO_PADRAO,
    sobreposicao: int = SOBREPOSICAO_PADRAO,
) -> list[str]:
    """Janela deslizante de tokens que evita cortar palavras no meio."""
    offsets = tokenizer(
        texto,
        add_special_tokens=False,
        truncation=False,
        return_offsets_mapping=True,
        verbose=False,
    )["offset_mapping"]

    trechos = []
    inicio = 0

    while inicio < len(offsets):
        limite = min(inicio + tamanho, len(offsets))
        fim = limite
        while fim > inicio:
            posicao = offsets[fim - 1][1]

            if not 0 < posicao < len(texto):
                break

            dentro_da_palavra = (
                texto[posicao - 1].isalnum() and texto[posicao].isalnum()
            )
            if not dentro_da_palavra:
                break

            fim -= 1
        if fim == inicio:
            fim = limite

        inicio_texto = offsets[inicio][0]
        fim_texto = offsets[fim - 1][1]
        trechos.append(texto[inicio_texto:fim_texto].strip())

        if fim == len(offsets):
            break

        proximo = max(inicio + 1, fim - sobreposicao)

        while proximo > inicio + 1:
            posicao = offsets[proximo][0]

            if not 0 < posicao < len(texto):
                break

            dentro_palavra = (
                texto[posicao - 1].isalnum() and texto[posicao].isalnum()
            )

            if not dentro_palavra:
                break

            proximo -= 1
        inicio = proximo

    return trechos


def _eh_nome_de_secao(paragrafo: str) -> bool:
    """Linha curta toda em maiúsculas, sem ser outro título (ex.: "DAS REDES")."""
    return (
        len(paragrafo) <= 200
        and paragrafo == paragrafo.upper()
        and any(c.isalpha() for c in paragrafo)
        and not _TITULO_LEGAL.match(paragrafo)
        and not _TITULO_MARKDOWN.match(paragrafo)
    )


def separar_secoes(texto: str) -> list[tuple[str, list[str]]]:
    """Devolve [(titulo_da_secao, [paragrafos])] na ordem do documento."""
    secoes: list[tuple[str, list[str]]] = [("", [])]

    for bloco in re.split(r"\n\s*\n", texto):
        paragrafo = bloco.strip()
        if not paragrafo:
            continue

        titulo_atual, paragrafos_atuais = secoes[-1]
        if titulo_atual and not paragrafos_atuais and _eh_nome_de_secao(paragrafo):
            # "CAPÍTULO I" seguido de "DAS DISPOSIÇÕES GERAIS": junta no título
            secoes[-1] = (f"{titulo_atual} - {paragrafo}", paragrafos_atuais)
            continue

        markdown = _TITULO_MARKDOWN.match(paragrafo)
        if markdown:
            secoes.append((markdown.group(1).strip(), []))
        elif _TITULO_LEGAL.match(paragrafo) and len(paragrafo) <= 200:
            secoes.append((paragrafo, []))
        else:
            secoes[-1][1].append(paragrafo)

    return [(titulo, paragrafos) for titulo, paragrafos in secoes if paragrafos]


def separar_por_secoes(
    texto: str,
    tokenizer,
    tamanho: int = TAMANHO_PADRAO,
    sobreposicao: int = SOBREPOSICAO_PADRAO,
) -> list[str]:
    trechos: list[str] = []

    for titulo, paragrafos in separar_secoes(texto):
        prefixo = f"{titulo}\n\n" if titulo else ""
        espaco = max(tamanho - contar_tokens(prefixo, tokenizer), tamanho // 2)

        atual: list[str] = []
        tokens_atual = 0

        def fechar():
            nonlocal atual, tokens_atual
            if atual:
                trechos.append(prefixo + "\n\n".join(atual))
            atual, tokens_atual = [], 0

        for paragrafo in paragrafos:
            tokens = contar_tokens(paragrafo, tokenizer)

            if tokens > espaco:  # parágrafo sozinho não cabe: janela de tokens
                fechar()
                for pedaco in separar_texto(paragrafo, tokenizer, espaco, sobreposicao):
                    trechos.append(prefixo + pedaco)
                continue

            if tokens_atual + tokens > espaco:
                fechar()
            atual.append(paragrafo)
            tokens_atual += tokens

        fechar()

    return trechos
