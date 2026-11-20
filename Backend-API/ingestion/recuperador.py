import logging
import os
from time import perf_counter

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

logger = logging.getLogger(__name__)

CONSULTA = """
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
    LIMIT %s
"""


def conectar() -> psycopg.Connection:
    """Abre UMA conexão com o banco vetorial, para ser reaproveitada."""
    conexao = psycopg.connect(
        host=os.environ.get("INFOSUS_VECTOR_HOST", "127.0.0.1"),
        port=int(os.environ.get("INFOSUS_VECTOR_PORT", "5433")),
        dbname="infosus_vetorial",
        user="infosus",
        password=os.environ["INFOSUS_VECTOR_PASSWORD"],
        autocommit=True,
    )
    register_vector(conexao)
    return conexao


def ler_distancia_maxima() -> float | None:
    """Lê o limiar de relevância do .env; vazio = sem limiar."""
    valor = os.environ.get("INFOSUS_DISTANCIA_MAXIMA", "").strip()
    return float(valor) if valor else None


class Recuperador:
    def __init__(self, gerador, conexao, k: int = 3, distancia_maxima: float | None = None):
        self.gerador = gerador
        self.conexao = conexao
        self.k = k
        # Trechos mais distantes que isso são descartados: uma pergunta fora
        # do escopo passa a não recuperar nada, em vez de 3 trechos aleatórios.
        self.distancia_maxima = distancia_maxima
        self.ultimo_tempo_s = 0.0

    def buscar(self, pergunta: str) -> list[tuple[str, str, str, float]]:
        inicio = perf_counter()
        valores = self.gerador.gerar_pergunta(pergunta)
        linhas = self.conexao.execute(
            CONSULTA,
            (Vector(valores), self.gerador.nome_modelo, len(valores), self.k),
        ).fetchall()
        self.ultimo_tempo_s = perf_counter() - inicio
        logger.info("recuperação (embedding + busca): %.2f s", self.ultimo_tempo_s)

        if self.distancia_maxima is not None:
            linhas = [linha for linha in linhas if linha[3] <= self.distancia_maxima]
        return linhas


def recuperar_documento(texto: str, gerador=None):
    """Atalho para scripts: abre uma conexão, busca e fecha."""
    if gerador is None:
        from gerar_embeddings import GeradorDeEmbeddings  # import pesado, só aqui
        gerador = GeradorDeEmbeddings()

    with conectar() as conexao:
        return Recuperador(gerador, conexao, distancia_maxima=ler_distancia_maxima()).buscar(texto)
