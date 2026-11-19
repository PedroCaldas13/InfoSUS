import argparse
import json
from pathlib import Path

from chunking import separar_por_secoes
from gerar_embeddings import GeradorDeEmbeddings
from indexar_documento import indexar_documento

# Comando de exemplo para inserir um markdown
# python Backend-API/ingestion/indexar_markdown.py \
#  dados/manifestos/portaria_1.json \
#  dados/markdowns_extraidos/<id>.md
if __name__ == "__main__":
    from dotenv import load_dotenv
    from transformers import AutoTokenizer

    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("manifesto", type=Path)
    parser.add_argument("markdown", type=Path)
    args = parser.parse_args()

    manifesto = json.loads(args.manifesto.read_text(encoding="utf-8"))
    texto = args.markdown.read_text(encoding="utf-8")
    tokenizer = AutoTokenizer.from_pretrained(
        GeradorDeEmbeddings.nome_modelo, use_fast=True
    )

    indexar_documento(manifesto, separar_por_secoes(texto, tokenizer))
