import os
import psycopg

from gerar_embeddings import GeradorDeEmbeddings
from pgvector import Vector
from pgvector.psycopg import register_vector

def recuperar_documento(texto : str):

    gerador = GeradorDeEmbeddings()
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
        
        return conn.execute(
                """
                SELECT texto FROM trechos
                WHERE modelo_embedding = %s AND vector_dims(embedding) = %s 
                ORDER BY embedding <=> %s 
                LIMIT 3
                """,
                (gerador.nome_modelo, len(valores), vetor_consulta)
        ).fetchall()
