"""Testes do pipeline de ingestão, migrações SQL (DT03), OCR único (DT04) e atomicidade (CA-05).

Executam 100% offline no CI (sem Docker, PyTorch pesado ou Docling real).
"""
import sys
import types
from uuid import UUID

import pytest
import spacy

from knowledge.services import ingestao, leitor
from scripts.popular_base import popular_base


class GeradorFalso:
    nome_modelo = "intfloat/multilingual-e5-small"

    def gerar_trecho(self, texto: str) -> list[float]:
        return [0.25, 0.5, 0.75]


class ConexaoVetorialSimulada:
    """Simula conexão transacional do PostgreSQL/pgvector com rollback em caso de falha."""

    def __init__(self, migracoes_iniciais=(), falhar_no_insert: bool = False):
        self.migracoes: set[str] = set(migracoes_iniciais)
        self.falhar_no_insert = falhar_no_insert
        self.documentos: dict[UUID, tuple] = {}
        self.trechos: dict[UUID, list[tuple]] = {}
        self.sqls_executados: list[str] = []
        self._snapshot = None

    def __enter__(self):
        self._snapshot = (
            set(self.migracoes),
            dict(self.documentos),
            { doc_id: list(itens) for doc_id, itens in self.trechos.items() },
        )
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None and self._snapshot is not None:
            self.migracoes, self.documentos, self.trechos = self._snapshot
        self._snapshot = None
        return False

    def transaction(self):
        return self

    def execute(self, sql: str, params=None):
        compacto = " ".join(sql.split())
        self.sqls_executados.append(compacto)

        if "SELECT arquivo FROM schema_migrations" in compacto:
            itens = [(nome,) for nome in sorted(self.migracoes)]
            return types.SimpleNamespace(fetchall=lambda: itens)
        if "SELECT id FROM documentos WHERE url" in compacto:
            url, doc_id = params
            achados = [(i,) for i, (_, u, _) in self.documentos.items() if u == url and str(i) != str(doc_id)]
            return types.SimpleNamespace(fetchone=lambda: achados[0] if achados else None)
        if "INSERT INTO schema_migrations" in compacto:
            self.migracoes.add(params[0])
        elif "INSERT INTO documentos" in compacto:
            doc_id, titulo, url, data_doc = params
            self.documentos[doc_id] = (titulo, url, data_doc)
        elif "DELETE FROM trechos" in compacto:
            self.trechos[params[0]] = []
        return self

    def cursor(self):
        conn = self

        class CursorSimulado:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def executemany(self, sql: str, registros: list[tuple]):
                if conn.falhar_no_insert:
                    raise RuntimeError("Interrupção simulada durante gravação de trechos (CA-05)")
                for reg in registros:
                    conn.trechos.setdefault(reg[0], []).append(reg)

        return CursorSimulado()


def test_criar_converter_desabilita_segundo_ocr_por_padrao(monkeypatch):
    """DT04: o PDF já passa pelo ocrmypdf, então o Docling não deve repetir o OCR por padrão."""
    capturado = {}

    class PdfPipelineOptionsFalso:
        def __init__(self):
            self.do_ocr = True
            self.do_table_structure = False

    class PdfFormatOptionFalso:
        def __init__(self, pipeline_options):
            capturado["do_ocr"] = pipeline_options.do_ocr
            capturado["do_table_structure"] = pipeline_options.do_table_structure

    class DocumentConverterFalso:
        def __init__(self, format_options):
            self.format_options = format_options

    monkeypatch.setattr(leitor, "_forcar_cpu_torch", lambda: None)
    monkeypatch.setitem(sys.modules, "docling", types.ModuleType("docling"))
    monkeypatch.setitem(
        sys.modules,
        "docling.datamodel",
        types.ModuleType("docling.datamodel"),
    )
    monkeypatch.setitem(
        sys.modules,
        "docling.datamodel.base_models",
        types.SimpleNamespace(InputFormat=types.SimpleNamespace(PDF="pdf")),
    )
    monkeypatch.setitem(
        sys.modules,
        "docling.datamodel.pipeline_options",
        types.SimpleNamespace(PdfPipelineOptions=PdfPipelineOptionsFalso),
    )
    monkeypatch.setitem(
        sys.modules,
        "docling.document_converter",
        types.SimpleNamespace(DocumentConverter=DocumentConverterFalso, PdfFormatOption=PdfFormatOptionFalso),
    )

    leitor.criar_converter()
    assert capturado == {"do_ocr": False, "do_table_structure": True}

    leitor.criar_converter(fazer_ocr=True)
    assert capturado["do_ocr"] is True


def test_obfuscator_da_ingestao_mascara_cpf_cns_e_telefone_preservando_portaria():
    assert spacy.util.is_package("pt_core_news_sm")
    obfuscator = leitor.PresidioPIIObfuscator()
    texto = (
        "Portaria GM/MS nº 9.262/2025, Art. 29, registro 700 0000 0000 0000. "
        "Telefone (61) 3315-2425, CPF 123.456.789-09 e CNS 700 0000 0000 0005."
    )
    anonimizado, entidades = obfuscator.obfuscate_text(texto, method="replace")

    assert "123.456.789-09" not in anonimizado and "<CPF>" in anonimizado
    assert "700 0000 0000 0005" not in anonimizado and "<CNS>" in anonimizado
    assert "3315-2425" not in anonimizado and "<PHONE>" in anonimizado
    assert "700 0000 0000 0000" in anonimizado
    assert "Portaria GM/MS nº 9.262/2025, Art. 29" in anonimizado
    tipos_detectados = {(e["entity_type"], e["original_text"]) for e in entidades}
    assert ("BR_CPF", "123.456.789-09") in tipos_detectados
    assert ("BR_CNS", "700 0000 0000 0005") in tipos_detectados
    assert not any(
        e["entity_type"] == "BR_CPF" for e in obfuscator.analyze_text("protocolo 123.456.789-00")
    )


def test_migrador_vetorial_aplica_apenas_sqls_pendentes_e_eh_idempotente():
    """DT03: volumes antigos recebem automaticamente 003_busca_textual.sql sem reaplicar 001/002."""
    volume_antigo = ConexaoVetorialSimulada(migracoes_iniciais={"001_init.sql", "002_indice_hnsw.sql"})
    aplicadas = ingestao.aplicar_migracoes_vetoriais(volume_antigo)
    assert aplicadas == ["003_busca_textual.sql"]
    assert any("texto_busca" in sql for sql in volume_antigo.sqls_executados)

    segunda_rodada = ingestao.aplicar_migracoes_vetoriais(volume_antigo)
    assert segunda_rodada == []


def test_reindexacao_interrompida_faz_rollback_e_repeticao_nao_duplica_trechos():
    """CA-05: falha entre DELETE e INSERT reverte para a versão íntegra anterior."""
    doc_id = UUID("f47ac10b-58cc-4372-a567-0e02b2c3d479")
    manifesto_v1 = {
        "id": str(doc_id),
        "title": "Portaria Original v1",
        "url": "https://bvsms.saude.gov.br/portaria.html",
        "date": "03/10/2017",
    }
    conn = ConexaoVetorialSimulada()
    gerador = GeradorFalso()

    gravados = ingestao.indexar_documento(manifesto_v1, ["Trecho 1 original", "Trecho 2 original"], gerador=gerador, conexao=conn)
    assert gravados == 2

    conn.falhar_no_insert = True
    manifesto_v2 = {**manifesto_v1, "title": "Portaria Atualizada v2"}
    with pytest.raises(RuntimeError):
        ingestao.indexar_documento(manifesto_v2, ["Trecho novo parcial"], gerador=gerador, conexao=conn)

    # Rollback preservou integralmente o título e os 2 trechos da v1
    assert conn.documentos[doc_id][0] == "Portaria Original v1"
    assert [t[2] for t in conn.trechos[doc_id]] == ["Trecho 1 original", "Trecho 2 original"]

    # Repetição após restabelecimento substitui limpa e sem duplicados
    conn.falhar_no_insert = False
    ingestao.indexar_documento(manifesto_v2, ["Trecho 1 v2", "Trecho 2 v2", "Trecho 3 v2"], gerador=gerador, conexao=conn)
    assert conn.documentos[doc_id][0] == "Portaria Atualizada v2"
    assert [t[2] for t in conn.trechos[doc_id]] == ["Trecho 1 v2", "Trecho 2 v2", "Trecho 3 v2"]


def test_popular_base_indexa_todos_os_quatro_documentos_oficiais(tokenizer):
    """Garante que o comando único de seed lê os 4 manifestos e Markdowns reais sem erros."""
    conn = ConexaoVetorialSimulada()
    resumo = popular_base(conexao=conn, tokenizer=tokenizer, gerador=GeradorFalso())

    assert resumo["migracoes_aplicadas"] == ["001_init.sql", "002_indice_hnsw.sql", "003_busca_textual.sql"]
    assert resumo["documentos"] == 4
    assert resumo["trechos"] >= 100
    assert len(conn.documentos) == 4
    assert sum(len(v) for v in conn.trechos.values()) == resumo["trechos"]


def test_f04_popular_base_nao_duplica_documento_enviado_pelo_painel(tokenizer):
    """A CaSAPS entrou pelo painel (outro id, mesma URL): a carga pula o manifesto dela."""
    from uuid import uuid4
    conn = ConexaoVetorialSimulada()
    url_casaps = "https://bvsms.saude.gov.br/bvs/publicacoes/carteira_servicos_atencao_primaria_saude_populacao.pdf"
    conn.documentos[uuid4()] = ("carteira (painel)", url_casaps, None)
    resumo = popular_base(conexao=conn, tokenizer=tokenizer, gerador=GeradorFalso())
    assert resumo["documentos"] == 3 and len(resumo["ja_na_base"]) == 1
    assert len(conn.documentos) == 4  # 3 do seed + o do painel, sem duplicar


def test_f04_popular_base_pula_manifesto_sem_markdown_e_avisa(tokenizer, tmp_path):
    import json
    import shutil
    from scripts.popular_base import PASTA_MANIFESTOS_PADRAO
    pasta = tmp_path / "manifestos"
    shutil.copytree(PASTA_MANIFESTOS_PADRAO, pasta)
    (pasta / "novo.json").write_text(json.dumps({"id": "00000000-0000-0000-0000-000000000001", "title": "Novo",
                                                 "url": "https://www.gov.br/x", "date": "01/01/2020",
                                                 "path": "dados/originais/novo.pdf"}), encoding="utf-8")
    resumo = popular_base(pasta_manifestos=pasta, conexao=ConexaoVetorialSimulada(), tokenizer=tokenizer,
                          gerador=GeradorFalso())
    assert "novo.json" in resumo["sem_markdown"] and resumo["documentos"] >= 4


def test_lei_enviada_pelo_painel_nao_aparece_como_pendente(tokenizer):
    """A Lei 8.080 entrou pelo painel e não tem Markdown: é "já na base", não "rode o leitor"."""
    from uuid import uuid4
    conn = ConexaoVetorialSimulada()
    conn.documentos[uuid4()] = ("Lei 8.080 (painel)", "https://www.planalto.gov.br/ccivil_03/leis/l8080.htm", None)
    resumo = popular_base(conexao=conn, tokenizer=tokenizer, gerador=GeradorFalso())
    assert "lei_8080.json" not in resumo["sem_markdown"]
    assert any("8.080" in titulo for titulo in resumo["ja_na_base"])


class ConexaoQueExigeCommit(ConexaoVetorialSimulada):
    """Como o psycopg com autocommit=False: o que não teve commit some quando a conexão fecha."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.commits = 0
        self.fechada = False

    def commit(self):
        self.commits += 1
        self.confirmado = (set(self.migracoes), dict(self.documentos), {k: list(v) for k, v in self.trechos.items()})

    def rollback(self):
        pass

    def close(self):
        self.fechada = True
        self.migracoes, self.documentos, self.trechos = getattr(self, "confirmado", (set(), {}, {}))


@pytest.fixture
def conexao_propria(monkeypatch):
    """popular_base abrindo a própria conexão, como no terminal (python scripts/popular_base.py)."""
    import scripts.popular_base as modulo
    conn = ConexaoQueExigeCommit()
    monkeypatch.setattr(modulo, "conectar_ingestao", lambda: conn)
    monkeypatch.setattr(modulo, "register_vector", lambda c: None)
    return conn


def test_popular_base_confirma_a_gravacao_antes_de_fechar(tokenizer, conexao_propria):
    """Achado em 04/12: o script dizia "Base populada com sucesso" e fechava a conexão sem commit,
    o que desfaz tudo. A Portaria 9.262 nunca era reindexada."""
    resumo = popular_base(tokenizer=tokenizer, gerador=GeradorFalso())
    assert conexao_propria.fechada and conexao_propria.commits == 1
    assert len(conexao_propria.documentos) == resumo["documentos"] == 4
    assert sum(len(v) for v in conexao_propria.trechos.values()) == resumo["trechos"]


def test_so_migracoes_tambem_confirma(conexao_propria):
    resumo = popular_base(so_migracoes=True)
    assert conexao_propria.fechada and conexao_propria.commits == 1
    assert set(resumo["migracoes_aplicadas"]) <= conexao_propria.migracoes


def test_popular_base_com_erro_nao_confirma_nada(tokenizer, conexao_propria):
    class GeradorQuebrado(GeradorFalso):
        def gerar_trecho(self, texto):
            raise RuntimeError("modelo fora do ar")

    with pytest.raises(RuntimeError):
        popular_base(tokenizer=tokenizer, gerador=GeradorQuebrado())
    assert conexao_propria.fechada and conexao_propria.commits == 0 and not conexao_propria.documentos
