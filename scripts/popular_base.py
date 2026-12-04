"""Aplica as migrações SQL da base vetorial e indexa todos os manifestos oficiais de uma só vez.

Pode rodar quantas vezes quiser: o mesmo manifesto só atualiza o documento (mesmo id), um
documento que já entrou pela tela do painel com a mesma URL é pulado (não duplica), e um
manifesto ainda sem o Markdown extraído é listado como pendente em vez de travar a carga
(rode antes `python knowledge/services/leitor.py`).

Uso:
  python scripts/popular_base.py
  python scripts/popular_base.py --so-migracoes
"""
if __package__ in (None, ""):
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from pgvector.psycopg import register_vector

from knowledge.services.ingestao import aplicar_migracoes_vetoriais, conectar_ingestao, indexar_documento
from knowledge.services.separador import separar_por_secoes

RAIZ = Path(__file__).resolve().parents[1]
PASTA_MANIFESTOS_PADRAO = RAIZ / "dados" / "manifestos"
PASTA_MARKDOWNS_PADRAO = RAIZ / "dados" / "markdowns_extraidos"


def _url_ja_indexada_com_outro_id(conn, manifesto: dict) -> bool:
    """True se a mesma URL já está na base com outro id (o documento entrou pelo painel)."""
    linha = conn.execute(
        "SELECT id FROM documentos WHERE url = %s AND id <> %s LIMIT 1", (manifesto["url"], manifesto["id"])
    ).fetchone()
    return linha is not None


def popular_base(
    *,
    pasta_manifestos: Path = PASTA_MANIFESTOS_PADRAO,
    pasta_markdowns: Path = PASTA_MARKDOWNS_PADRAO,
    pasta_sql: Path | None = None,
    so_migracoes: bool = False,
    conexao=None,
    tokenizer=None,
    gerador=None,
) -> dict:
    """Executa migrações pendentes (DT03) e indexa os documentos de dados/manifestos/."""
    arquivos_manifesto = sorted(pasta_manifestos.glob("*.json"))
    if not so_migracoes and not arquivos_manifesto:
        raise FileNotFoundError(f"Nenhum manifesto JSON encontrado em {pasta_manifestos}")

    fechar_ao_sair = conexao is None
    conn = conectar_ingestao() if conexao is None else conexao
    try:
        migracoes = aplicar_migracoes_vetoriais(conn, pasta_sql=pasta_sql)
        if fechar_ao_sair:
            register_vector(conn)

        if so_migracoes:
            if fechar_ao_sair:
                conn.commit()
            return {"migracoes_aplicadas": migracoes, "documentos": 0, "trechos": 0}

        if gerador is None:
            from knowledge.services.embeddings import GeradorDeEmbeddings

            gerador = GeradorDeEmbeddings()
        if tokenizer is None:
            from transformers import AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(gerador.nome_modelo, use_fast=True)

        total_docs = 0
        total_trechos = 0
        ja_na_base: list[str] = []
        sem_markdown: list[str] = []
        for caminho_manifesto in arquivos_manifesto:
            manifesto = json.loads(caminho_manifesto.read_text(encoding="utf-8"))
            caminho_md = pasta_markdowns / f"{manifesto['id']}.md"
            # Primeiro "já na base": um documento que entrou pelo painel não precisa de Markdown.
            if _url_ja_indexada_com_outro_id(conn, manifesto):
                ja_na_base.append(manifesto["title"])
                continue
            if not caminho_md.is_file():
                sem_markdown.append(caminho_manifesto.name)
                continue
            texto_md = caminho_md.read_text(encoding="utf-8")
            trechos = separar_por_secoes(texto_md, tokenizer)
            gravados = indexar_documento(
                manifesto,
                trechos,
                gerador=gerador,
                conexao=conn,
                aplicar_migracoes=False,
            )
            total_docs += 1
            total_trechos += gravados

        # A conexão é transacional (autocommit=False): fechar sem commit desfaz tudo. Sem esta
        # linha o script dizia "Base populada com sucesso" e não gravava nada (achado em 04/12).
        # Quem passa a própria conexão (testes, outro script) decide o commit.
        if fechar_ao_sair:
            conn.commit()
        return {
            "migracoes_aplicadas": migracoes,
            "documentos": total_docs,
            "trechos": total_trechos,
            "ja_na_base": ja_na_base,
            "sem_markdown": sem_markdown,
        }
    finally:
        if fechar_ao_sair:
            conn.close()


def main() -> None:
    """Lê os argumentos (--so-migracoes), aplica as migrações SQL e popula a base vetorial."""
    load_dotenv(RAIZ / ".env")
    parser = argparse.ArgumentParser(description="Aplica migrações SQL e popula a base vetorial do InfoSUS.")
    parser.add_argument("--so-migracoes", action="store_true", help="Aplica apenas os scripts SQL pendentes em BDvetorial/.")
    args = parser.parse_args()

    resumo = popular_base(so_migracoes=args.so_migracoes)
    if resumo["migracoes_aplicadas"]:
        print(f"Migrações SQL aplicadas: {', '.join(resumo['migracoes_aplicadas'])}")
    else:
        print("Esquema vetorial já estava atualizado.")
    if not args.so_migracoes:
        print(f"Base populada com sucesso: {resumo['documentos']} documento(s), {resumo['trechos']} trecho(s).")
        for titulo in resumo["ja_na_base"]:
            print(f"Pulado (já está na base, enviado pelo painel): {titulo}")
        for nome in resumo["sem_markdown"]:
            print(f"Pendente (falta o Markdown; rode python knowledge/services/leitor.py): {nome}")


if __name__ == "__main__":
    main()
