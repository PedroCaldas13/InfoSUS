"""Divide o markdown de uma portaria em trechos (chunks) para o embedding.

Estratégia:
1. Separa o texto em SEÇÕES pelos títulos (linhas "## ..." do Docling ou
   parágrafos que começam com TÍTULO, CAPÍTULO, SEÇÃO, ANEXO).
2. Dentro de cada seção, junta PARÁGRAFOS inteiros (artigos, incisos) até o
   limite de tokens, para não cortar um artigo no meio quando ele cabe.
3. Parágrafo maior que o limite é cortado por janela de tokens com sobreposição.
0. Antes de tudo, remove o ruído típico de OCR (letras soltas, hifenização).
4. Cada trecho começa com o título da sua seção: o embedding ganha contexto e a
   citação mostra de onde o trecho veio (RN04).
"""
import re

TAMANHO_PADRAO = 350  # tokens; o multilingual-e5-small aceita até 512
SOBREPOSICAO_PADRAO = 40

_TITULO_MARKDOWN = re.compile(r"^#{1,6}\s+(.*)$")
# Sem \b no fim: o OCR cola o número no título ("CAPÍTULOI DAS REDES").
_TITULO_LEGAL = re.compile(r"^(T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|ANEXO)(?=[\sIVXLC\d]|$)", re.IGNORECASE)

# Palavras curtas comuns do português: não contam como ruído de OCR.
_PALAVRAS_CURTAS = {
    "a", "o", "e", "é", "à", "as", "os", "ao", "de", "da", "do", "em", "na", "no",
    "um", "se", "ou", "que", "por", "nos", "nas", "das", "dos", "me", "te", "lhe",
}
_TOKEN = re.compile(r"\S+")


def _eh_ruido(token: str) -> bool:
    palavra = token.strip(".,;:()")
    return (
        palavra.isalpha()
        and len(palavra) <= 2
        and palavra.lower() not in _PALAVRAS_CURTAS
        and not re.fullmatch(r"[IVXLC]+", palavra)   # incisos romanos
    )


def limpar_ruido_ocr(texto: str) -> str:
    """Remove sequências de letras soltas que o OCR gera em carimbos e
    marcas ("Ao   o  Ss s      dd es") e junta palavras hifenizadas na
    quebra de linha ("neces- sidades" -> "necessidades")."""
    texto = re.sub(r"([a-zà-ú])- ([a-zà-ú])", r"\1\2", texto)

    linhas_limpas = []
    for linha in texto.split("\n"):
        tokens = list(_TOKEN.finditer(linha))
        remover = []
        inicio = 0
        while inicio < len(tokens):
            fim = inicio
            ruidos = 0
            # sequência de tokens curtos (ruído ou palavras curtas comuns)
            while fim < len(tokens) and len(tokens[fim].group().strip(".,;:()")) <= 2:
                ruidos += _eh_ruido(tokens[fim].group())
                fim += 1
            if fim - inicio >= 4 and ruidos >= 2:
                remover.append((tokens[inicio].start(), tokens[fim - 1].end()))
            inicio = fim + 1 if fim == inicio else fim
        for comeco, final in reversed(remover):
            linha = linha[:comeco] + linha[final:]
        linhas_limpas.append(re.sub(r"[ \t]{2,}", " ", linha).rstrip())
    return "\n".join(linhas_limpas)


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

    for bloco in re.split(r"\n\s*\n", limpar_ruido_ocr(texto)):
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
        elif _TITULO_LEGAL.match(paragrafo) and len(paragrafo) <= 200 and not paragrafo.endswith((";", ",")):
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
