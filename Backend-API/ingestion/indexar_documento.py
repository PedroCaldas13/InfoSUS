import argparse
import json
from dotenv import dotenv_values
from datetime import datetime
from pathlib import Path
from uuid import UUID

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from gerar_embeddings import GeradorDeEmbeddings

# Pega um arquitov .txt e adiciona no pgvector
def indexar_documento(manifesto: dict, trechos: list[str]) -> None:
    if not trechos or any(not texto.strip() for texto in trechos):
        raise ValueError("Informe pelo menos um trecho e remova os trechos vazios.")

    # Pega o id do documento
    documento_id = UUID(manifesto["id"])
    data_documento = datetime.strptime(manifesto["date"], "%d/%m/%Y").date()

    caminho_env = Path(__file__).resolve().parents[2] / ".env"
    config = dotenv_values(caminho_env)

    senha = config.get("INFOSUS_VECTOR_PASSWORD")
    if not senha:
        raise ValueError(f"Defina INFOSUS_VECTOR_PASSWORD em {caminho_env}")

    porta = int(config.get("INFOSUS_VECTOR_PORT") or "5433")

    # Gera embeddings
    gerador = GeradorDeEmbeddings()
    registros = [
        (documento_id, posicao, texto, gerador.nome_modelo,
         Vector(gerador.gerar_trecho(texto)))
        for posicao, texto in enumerate(trechos)
    ]
    
    # Conexao com o pgvector
    with psycopg.connect(
        host="127.0.0.1",
        port = porta,
        dbname="infosus_vetorial",
        user="infosus",
        password = senha,
    ) as conn:
        register_vector(conn)
        # Query de insert
        conn.execute(
            """
            INSERT INTO documentos (id, titulo, url, data_documento)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                titulo = EXCLUDED.titulo,
                url = EXCLUDED.url,
                data_documento = EXCLUDED.data_documento
            """,
            (documento_id, manifesto["title"], manifesto["url"], data_documento),
        )

        # Se exclui documentos repetidos
        conn.execute("DELETE FROM trechos WHERE documento_id = %s", (documento_id,))

        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO trechos
                    (documento_id, posicao, texto, modelo_embedding, embedding)
                VALUES (%s, %s, %s, %s, %s)
                """,
                registros,
            )

    print(f"{len(registros)} trecho(s) gravado(s) para {documento_id}.")

# Comando de exemplo para inserir um arquivo txt
# python Backend-API/ingestion/indexar_documento.py \
#  dados/manifestos/portaria_1.json trecho1.txt trecho2.txt
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifesto", type=Path)
    parser.add_argument("trechos", type=Path, nargs="+")
    args = parser.parse_args()

    manifesto = json.loads(args.manifesto.read_text(encoding="utf-8"))
    trechos = [arquivo.read_text(encoding="utf-8").strip() for arquivo in args.trechos]
    indexar_documento(manifesto, trechos)
