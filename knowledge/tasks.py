"""Comando de linha para indexar um documento: divide o Markdown em trechos, gera os embeddings e grava no banco vetorial."""
if __package__ in (None, ""):  # executado como arquivo (python knowledge/tasks.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import json
from pathlib import Path

from knowledge.services.separador import separar_por_secoes
from knowledge.services.embeddings import GeradorDeEmbeddings
from knowledge.services.ingestao import indexar_documento

# Comando de exemplo para inserir um markdown
# python knowledge/tasks.py \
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