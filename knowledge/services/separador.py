"""Divide o markdown de uma portaria em trechos (chunks) para o embedding.

Estratégia:
0. Antes de tudo, remove o ruído típico de OCR (letras soltas, hifenização)
   e descarta parágrafos ilegíveis.
1. Separa o texto em SEÇÕES pelos títulos (linhas "## ..." do Docling ou
   parágrafos que começam com TÍTULO, CAPÍTULO, SEÇÃO, ANEXO). Títulos
   numerados de anexo ("4. ATRIBUTOS") não viram seção: na avaliação, isso
   picotou o Anexo I da Consolidação em trechos genéricos e piorou a busca.
2. Dentro de cada seção, cada ARTIGO é uma unidade: um artigo começa trecho
   novo e não é cortado se couber no limite. Artigos curtos vizinhos se juntam.
3. Artigo que é uma lista de DEFINIÇÕES ("V - protocolo de acesso: ...") vira
   um trecho por definição, com o caput do artigo repetido no começo.
4. Artigo maior que o limite é cortado entre parágrafos, repetindo o caput;
   parágrafo sozinho maior que o limite é cortado por janela de tokens.
5. Cada trecho começa com o título da sua seção: o embedding ganha contexto e a
   citação mostra de onde o trecho veio (RN04).
"""
import re

TAMANHO_PADRAO = 350  # tokens; o multilingual-e5-small aceita até 512
SOBREPOSICAO_PADRAO = 40
# Artigo com menos tokens que isso se junta ao trecho anterior.
ARTIGO_CURTO = 250

_TITULO_MARKDOWN = re.compile(r"^#{1,6}\s+(.*)$")
# Sem \b no fim: o OCR cola o número no título ("CAPÍTULOI DAS REDES").
_TITULO_LEGAL = re.compile(r"^(T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|ANEXO)(?=[\sIVXLC\d]|$)", re.IGNORECASE)
# "Art. 4º", "Art. 17.", "Art. 3°" e o "rt. 17." que a conversão do HTML gerou.
_ARTIGO = re.compile(r"^(?:##\s+)?A?rt\.\s*\d", re.IGNORECASE)
# Inciso que define um termo: "V - protocolo de acesso: documento que ..."
_INCISO_DEFINICAO = re.compile(r"^-?\s*[IVXLC]+\s*[-–]\s*[^:;]{2,90}:\s+\S")
_INCISO = re.compile(r"^-?\s*[IVXLC]+\s*[-–]\s")

# Palavras curtas comuns do português: não contam como ruído de OCR.
_PALAVRAS_CURTAS = {
    "a", "o", "e", "é", "à", "as", "os", "ao", "de", "da", "do", "em", "na", "no",
    "um", "se", "ou", "que", "por", "nos", "nas", "das", "dos", "me", "te", "lhe",
}
_TOKEN = re.compile(r"\S+")


def _eh_ruido(token: str) -> bool:
    """True se o token parece resíduo de OCR: palavra de até 2 letras que não é comum nem inciso romano."""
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
    texto = "\n".join(linhas_limpas)
    # A conversão do HTML da Portaria 9.262 perdeu o "A" de "Art. 17".
    return re.sub(r"(?m)^rt\. (\d)", r"Art. \1", texto)


_VOGAIS = set("aeiouáéíóúâêôãõàAEIOUÁÉÍÓÚÂÊÔÃÕÀ")


def _palavra_ilegivel(token: str) -> bool:
    """True se a palavra parece ilegível: ruído de OCR ou 3 letras ou mais sem nenhuma vogal."""
    palavra = token.strip(".,;:()-–\"'")
    if not palavra.isalpha():
        return False
    return _eh_ruido(palavra) or (len(palavra) >= 3 and not any(c in _VOGAIS for c in palavra))


def eh_ilegivel(paragrafo: str) -> bool:
    """Parágrafo em que boa parte das palavras é lixo de OCR ("om osred o d ree r")."""
    tokens = paragrafo.split()
    if len(tokens) < 6:
        return False
    return sum(map(_palavra_ilegivel, tokens)) / len(tokens) >= 0.3


def contar_tokens(texto: str, tokenizer) -> int:
    """Quantidade de tokens do texto segundo o tokenizer do modelo de embeddings."""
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
        if not paragrafo or eh_ilegivel(paragrafo):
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


def _agrupar_artigos(paragrafos: list[str]) -> list[list[str]]:
    """Agrupa cada artigo com seus incisos e parágrafos. Texto fora de artigos
    (anexos, cartilhas) fica um parágrafo por unidade."""
    unidades: list[list[str]] = []
    dentro_de_artigo = False
    for paragrafo in paragrafos:
        if _ARTIGO.match(paragrafo):
            unidades.append([paragrafo])
            dentro_de_artigo = True
        elif dentro_de_artigo:
            unidades[-1].append(paragrafo)
        else:
            unidades.append([paragrafo])
    return unidades


def _definicoes(unidade: list[str]) -> list[list[str]] | None:
    """Se o artigo é uma lista de definições, devolve [[inciso, alíneas...]]."""
    caput, itens = unidade[0], unidade[1:]
    if not caput.rstrip().endswith(":"):
        return None
    if sum(bool(_INCISO_DEFINICAO.match(item)) for item in itens) < 3:
        return None
    grupos: list[list[str]] = []
    for item in itens:
        if _INCISO.match(item) or not grupos:
            grupos.append([item])
        else:
            grupos[-1].append(item)  # alíneas e parágrafos ficam com o inciso
    return grupos


def separar_por_secoes(
    texto: str,
    tokenizer,
    tamanho: int = TAMANHO_PADRAO,
    sobreposicao: int = SOBREPOSICAO_PADRAO,
) -> list[str]:
    """Divide o texto em trechos de até tamanho tokens, respeitando seções e artigos e repetindo o
    título da seção em cada trecho. Parágrafos muito longos são partidos com sobreposição.
    """
    trechos: list[str] = []

    for titulo, paragrafos in separar_secoes(texto):
        prefixo = f"{titulo}\n\n" if titulo else ""
        espaco = max(tamanho - contar_tokens(prefixo, tokenizer), tamanho // 2)

        atual: list[str] = []
        tokens_atual = 0

        def fechar():
            """Fecha o trecho em montagem e começa um novo."""
            nonlocal atual, tokens_atual
            if atual:
                trechos.append(prefixo + "\n\n".join(atual))
            atual, tokens_atual = [], 0

        def empacotar(paragrafos_da_unidade: list[str], cabecalho: str = "") -> None:
            """Junta parágrafos inteiros até o limite; ao abrir um trecho novo
            no meio de um artigo, repete o caput (cabecalho)."""
            nonlocal tokens_atual
            tokens_cabecalho = contar_tokens(cabecalho, tokenizer) if cabecalho else 0
            for paragrafo in paragrafos_da_unidade:
                tokens = contar_tokens(paragrafo, tokenizer)
                if tokens > espaco - tokens_cabecalho:  # sozinho não cabe: janela
                    fechar()
                    for pedaco in separar_texto(paragrafo, tokenizer, espaco - tokens_cabecalho, sobreposicao):
                        trechos.append(prefixo + (f"{cabecalho}\n\n" if cabecalho else "") + pedaco)
                    continue
                if tokens_atual + tokens > espaco:
                    fechar()
                    if cabecalho and paragrafo != cabecalho:
                        atual.append(cabecalho)
                        tokens_atual += tokens_cabecalho
                atual.append(paragrafo)
                tokens_atual += tokens

        for unidade in _agrupar_artigos(paragrafos):
            eh_artigo = bool(_ARTIGO.match(unidade[0]))
            if not eh_artigo:
                empacotar(unidade)
                continue

            definicoes = _definicoes(unidade)
            if definicoes:
                fechar()
                caput = unidade[0]
                for grupo in definicoes:
                    empacotar([caput, *grupo], cabecalho=caput)
                    fechar()
                continue

            tokens_unidade = sum(contar_tokens(p, tokenizer) for p in unidade)
            # Artigo novo começa trecho novo, salvo se o trecho atual é curto
            # e o artigo inteiro ainda cabe nele.
            if atual and not (tokens_atual < ARTIGO_CURTO and tokens_atual + tokens_unidade <= espaco):
                fechar()
            if tokens_unidade <= espaco - tokens_atual:
                atual.extend(unidade)
                tokens_atual += tokens_unidade
            else:
                fechar()
                caput = unidade[0] if unidade[0].rstrip().endswith(":") else ""
                empacotar(unidade, cabecalho=caput)

        fechar()

    return trechos
