import argparse
import json
import re
from pathlib import Path

from transformers import AutoTokenizer

from gerar_embeddings import GeradorDeEmbeddings
from indexar_documento import indexar_documento


ARTIGO = re.compile(r"^Art\.\s*(\d+(?:-[A-Z])?)[º°o]?\s*[.—–-]?\s*", re.I)
PARAGRAFO = re.compile(
    r"^(§\s*\d+[º°o]?|Parágrafo\s+único)\s*[.—–-]?\s*",
    re.I,
)
INCISO = re.compile(r"^([IVXLCDM]+)\s*[-–—]\s+")
CABECALHO = re.compile(r"^#{1,6}\s+")
DIVISAO = re.compile(r"^(?:CAPÍTULO|TÍTULO|SEÇÃO|SUBSEÇÃO)\s+[IVXLCDM]+\b", re.I)


def separar_blocos(texto: str):
    secao = ""
    artigo = ""
    paragrafo = ""
    introducao = ""
    referencia = ""
    linhas = []

    def conteudo():
        return " ".join(linhas).strip()

    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue

        # Aceita, por exemplo, "### Art. 29." e "- § 1º ...".
        tem_cabecalho = bool(CABECALHO.match(linha))
        linha = CABECALHO.sub("", linha)
        linha = re.sub(r"^[-*+]\s+", "", linha)
        linha = linha.replace("**", "").strip()

        art = ARTIGO.match(linha)
        par = PARAGRAFO.match(linha)
        inc = INCISO.match(linha)

        # No Markdown da portaria, há títulos simples como
        # "Do transporte sanitário", sem o marcador Markdown "#".
        titulo_simples = (
            not tem_cabecalho
            and linha.startswith(("Do ", "Da ", "Dos ", "Das "))
            and len(linha.split()) <= 10
            and linha[-1:] not in (".", ",", ";", ":")
        )

        if art or par or inc:
            anterior = conteudo()
            if anterior:
                yield referencia, anterior

            if art:
                artigo = f"Art. {art.group(1)}"
                paragrafo = ""
                introducao = ""
                referencia = " | ".join(filter(None, [secao, artigo]))
                corpo = linha[art.end():]
            elif par:
                paragrafo = par.group(1)
                introducao = ""
                referencia = " | ".join(filter(None, [secao, artigo, paragrafo]))
                corpo = linha[par.end():]
            else:
                if anterior.endswith(":"):
                    introducao = anterior

                referencia = " | ".join(
                    filter(None, [secao, artigo, paragrafo, introducao, inc.group(1)])
                )
                corpo = linha[inc.end():]

            linhas = [corpo] if corpo else []
            continue

        if tem_cabecalho or DIVISAO.match(linha) or titulo_simples:
            if conteudo():
                yield referencia, conteudo()
            secao = linha
            artigo = paragrafo = introducao = ""
            referencia = secao
            linhas = []
            continue

        # Uma quebra de linha no PDF pode ocorrer no meio da frase.
        linhas.append(linha)

    if conteudo():
        yield referencia, conteudo()


def separar_texto(texto: str, tokenizer, tamanho: int = 160) -> list[str]:
    if tamanho < 32:
        raise ValueError("Use um limite de pelo menos 32 tokens.")

    def offsets(valor):
        return tokenizer(
            valor,
            add_special_tokens=False,
            truncation=False,
            return_offsets_mapping=True,
            verbose=False,
        )["offset_mapping"]

    trechos = []

    for referencia, corpo in separar_blocos(texto):
        # Evita que uma introdução longa consuma quase todo o trecho.
        # O texto integral da introdução já aparece no bloco anterior.
        linhas = [
                linha.strip()
                for linha in f"{referencia}\n{corpo}".splitlines()
                if linha.strip()
                ]

        if (
            len(linhas) in (1, 2)
            and linhas[-1].startswith("[Saúde Legis - Sistema de Legislação da Saúde](")
            and (len(linhas) == 1 or linhas[0].isupper())
        ):
            continue
        marcas_ref = offsets(referencia)
        limite_ref = tamanho // 2
        if len(marcas_ref) > limite_ref:
            referencia = referencia[:marcas_ref[limite_ref - 1][1]].rstrip() + "…"

        prefixo = f"{referencia}\n" if referencia else ""
        completo = prefixo + corpo

        if len(offsets(completo)) <= tamanho:
            trechos.append(completo)
            continue

        # Só divide por tokens quando o bloco normativo ultrapassa o teto.
        marcas = offsets(corpo)
        espaco = max(1, tamanho - len(offsets(prefixo)))
        inicio = 0

        while inicio < len(marcas):
            fim = min(inicio + espaco, len(marcas))

            # Prefere terminar antes de uma palavra dividida pelo tokenizer.
            limite = fim
            while fim < len(marcas) and fim > inicio:
                pos = marcas[fim][0]
                if not (0 < pos < len(corpo)
                        and corpo[pos - 1].isalnum()
                        and corpo[pos].isalnum()):
                    break
                fim -= 1
            if fim == inicio:
                fim = limite

            def montar(final):
                parte = corpo[marcas[inicio][0]:marcas[final - 1][1]].strip()
                return prefixo + parte

            trecho = montar(fim)
            while fim > inicio + 1 and len(offsets(trecho)) > tamanho:
                fim -= 1
                trecho = montar(fim)

            trechos.append(trecho)
            inicio = fim

    return trechos


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifesto", type=Path)
    parser.add_argument("markdown", type=Path)
    parser.add_argument("--tamanho", type=int, default=160)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()

    texto = args.markdown.read_text(encoding="utf-8")
    tokenizer = AutoTokenizer.from_pretrained(
        GeradorDeEmbeddings.nome_modelo,
        use_fast=True,
    )
    trechos = separar_texto(texto, tokenizer, args.tamanho)

    if not trechos:
        parser.error("Nenhum trecho foi extraído do Markdown.")

    if args.preview:
        for posicao, trecho in enumerate(trechos):
            print(f"\n--- Trecho {posicao} ---")
            print(trecho)
        print(f"\nTotal: {len(trechos)} trechos")
        return

    manifesto = json.loads(args.manifesto.read_text(encoding="utf-8"))
    indexar_documento(manifesto, trechos)
    print(f"Documento indexado com {len(trechos)} trechos.")


if __name__ == "__main__":
    main()
