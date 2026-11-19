import os

import psycopg
from pgvector import Vector
from time import perf_counter
from pgvector.psycopg import register_vector

from gerar_embeddings import GeradorDeEmbeddings


def recuperar_documento(
    texto: str,
    gerador: GeradorDeEmbeddings | None = None,
):
    if gerador is None:
        gerador = GeradorDeEmbeddings()

    inicio = perf_counter()
    valores = gerador.gerar_pergunta(texto)
    vetor_consulta = Vector(valores)

    with psycopg.connect(
        host="127.0.0.1",
        port=int(os.environ.get("INFOSUS_VECTOR_PORT", "5433")),
        dbname="infosus_vetorial",
        user="infosus",
        password=os.environ["INFOSUS_VECTOR_PASSWORD"],
    ) as conn:
        register_vector(conn)
        print(f"Duracao recuperar_documento: {perf_counter()-inicio:.2f}")
        return conn.execute(
            """
            SELECT
                t.texto,
                d.titulo,
                d.url,
                t.embedding <=> %s AS distancia
            FROM trechos AS t
            JOIN documentos AS d ON d.id = t.documento_id
            WHERE t.modelo_embedding = %s
              AND vector_dims(t.embedding) = %s
            ORDER BY distancia
            LIMIT 3
            """,
            (vetor_consulta, gerador.nome_modelo, len(valores)),
        ).fetchall()
