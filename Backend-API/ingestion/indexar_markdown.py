import argparse
import json
from pathlib import Path

from transformers import AutoTokenizer

from gerar_embeddings import GeradorDeEmbeddings
from indexar_documento import indexar_documento

# Separar textos do arquivo markdown
def separar_texto(texto: str, tokenizer) -> list[str]:
    offsets = tokenizer(
        texto,
        add_special_tokens=False,
        truncation=False,
        return_offsets_mapping=True,
        verbose=False,
    )["offset_mapping"]

    tamanho = 350
    sobreposicao = 40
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

        inicio_texto=offsets[inicio][0]
        fim_texto=offsets[fim-1][1]
        trechos.append(texto[inicio_texto:fim_texto].strip())

        if fim == len(offsets):
            break

        proximo = max(inicio+1,fim-sobreposicao)

        while proximo > inicio+1:
            posicao = offsets[proximo][0]

            if not 0 < posicao < len(texto):
                break

            dentro_palavra = (
                    texto[posicao-1].isalnum() and texto[posicao].isalnum()
            )

            if not dentro_palavra:
                break

            proximo -= 1
        inicio = proximo


    return trechos

# Comando de exemplo para inserir um markdown
# python Backend-API/ingestion/indexar_markdown.py \
#  dados/manifestos/portaria_1.json \
#  dados/markdowns_extraidos/da70dd71-1c40-4d5d-b9ba-cf3757ca7eb3.md 
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifesto", type=Path)
    parser.add_argument("markdown", type=Path)
    args = parser.parse_args()

    manifesto = json.loads(args.manifesto.read_text(encoding="utf-8"))
    texto = args.markdown.read_text(encoding="utf-8")
    tokenizer = AutoTokenizer.from_pretrained(
        GeradorDeEmbeddings.nome_modelo, use_fast=True
    )

    indexar_documento(manifesto, separar_texto(texto, tokenizer))
