"""Gravação dos documentos e trechos no banco vetorial, em uma transação, e controle das migrações SQL."""
if __package__ in (None, ""):  # executado como arquivo (python knowledge/services/ingestao.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

import argparse
from contextlib import nullcontext
from datetime import datetime
import json
import os
from pathlib import Path
from uuid import UUID

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from core.contratos import EmbeddingDeTrecho

PASTA_BD_VETORIAL = Path(__file__).resolve().parents[2] / "BDvetorial"


def conectar_ingestao() -> psycopg.Connection:
    """Abre conexão transacional com o banco vetorial (autocommit=False)."""
    return psycopg.connect(
        host=os.environ.get("INFOSUS_VECTOR_HOST", "127.0.0.1"),
        port=int(os.environ.get("INFOSUS_VECTOR_PORT", "5433")),
        dbname="infosus_vetorial",
        user="infosus",
        password=os.environ["INFOSUS_VECTOR_PASSWORD"],
    )


def _limpar_transacao_externa(sql: str) -> str:
    """Remove BEGIN/COMMIT explícitos para rodar dentro da transação controlada pelo psycopg."""
    linhas = [
        linha
        for linha in sql.splitlines()
        if not linha.strip().startswith("--") and linha.strip().upper() not in ("BEGIN;", "COMMIT;")
    ]
    return "\n".join(linhas).strip()


def _bloco_transacional(conn):
    """Devolve o bloco de transação da conexão ou a própria conexão, se ela não tiver transaction
    (dublês de teste).
    """
    return conn.transaction() if hasattr(conn, "transaction") else conn


def aplicar_migracoes_vetoriais(conn, pasta_sql: Path | None = None) -> list[str]:
    """Registra e aplica de forma idempotente os scripts SQL pendentes da base vetorial (DT03)."""
    diretorio = pasta_sql or PASTA_BD_VETORIAL
    aplicadas_agora: list[str] = []

    with _bloco_transacional(conn):
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                arquivo TEXT PRIMARY KEY,
                aplicada_em TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        ja_aplicadas = {
            linha[0]
            for linha in conn.execute("SELECT arquivo FROM schema_migrations").fetchall()
        }

        for caminho_sql in sorted(diretorio.glob("*.sql")):
            if caminho_sql.name in ja_aplicadas:
                continue
            comandos = _limpar_transacao_externa(caminho_sql.read_text(encoding="utf-8"))
            if comandos:
                conn.execute(comandos)
            conn.execute(
                "INSERT INTO schema_migrations (arquivo) VALUES (%s) ON CONFLICT (arquivo) DO NOTHING",
                (caminho_sql.name,),
            )
            aplicadas_agora.append(caminho_sql.name)

    return aplicadas_agora


def _gravar_documento_e_trechos(conn, documento_id: UUID, manifesto: dict, data_documento, registros: list[tuple]) -> None:
    """Grava ou atualiza o documento e refaz os seus trechos, tudo numa única transação."""
    with _bloco_transacional(conn):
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


def indexar_documento(
    manifesto: dict,
    trechos: list[str],
    *,
    gerador: EmbeddingDeTrecho | None = None,
    conexao=None,
    aplicar_migracoes: bool = True,
) -> int:
    """Vetoriza e grava documento + trechos em transação única (ADR01, ADR03, CA-05)."""
    if not trechos or any(not texto.strip() for texto in trechos):
        raise ValueError("Informe pelo menos um trecho e remova os trechos vazios.")

    documento_id = UUID(manifesto["id"])
    data_documento = datetime.strptime(manifesto["date"], "%d/%m/%Y").date()

    if gerador is None:
        from knowledge.services.embeddings import GeradorDeEmbeddings

        gerador = GeradorDeEmbeddings()

    registros = [
        (documento_id, posicao, texto, gerador.nome_modelo, Vector(gerador.gerar_trecho(texto)))
        for posicao, texto in enumerate(trechos)
    ]

    gerenciador = conectar_ingestao() if conexao is None else nullcontext(conexao)
    with gerenciador as conn:
        if aplicar_migracoes:
            aplicar_migracoes_vetoriais(conn)
        if conexao is None:
            register_vector(conn)
        _gravar_documento_e_trechos(conn, documento_id, manifesto, data_documento, registros)

    print(f"{len(registros)} trecho(s) gravado(s) para {documento_id}.")
    return len(registros)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifesto", type=Path)
    parser.add_argument("trechos", type=Path, nargs="+")
    args = parser.parse_args()

    manifesto = json.loads(args.manifesto.read_text(encoding="utf-8"))
    trechos = [arquivo.read_text(encoding="utf-8").strip() for arquivo in args.trechos]
    indexar_documento(manifesto, trechos)
