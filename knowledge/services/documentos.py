"""Envio de documentos pelo painel: guarda o original, indexa em segundo plano e administra a base.

O original fica em INFOSUS_PASTA_ENVIADOS com o nome `<sha256>.<extensão>`. Assim dá para
reprocessar tudo se o modelo de embeddings ou a divisão em trechos mudar, provar qual versão
foi indexada e recusar o mesmo arquivo enviado de novo. A pasta não é versionada nem servida
pelo site: o original ainda tem os dados pessoais que a ingestão anonimiza.

A indexação (OCR, Docling, Presidio, embeddings) leva de segundos a minutos, então roda numa fila
em segundo plano (relatório F10): o envio responde na hora com o status "processando" e o painel
acompanha até "indexado" ou "erro". Com INFOSUS_INGESTAO_SINCRONA=1 (testes, scripts) roda na hora.
"""
import hashlib
import logging
import os
import queue
import threading
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, connection

from chat.models import Documento
from knowledge.services.validacao import EnvioValido

log = logging.getLogger(__name__)

STATUS_PROCESSANDO, STATUS_INDEXADO, STATUS_ERRO = "processando", "indexado", "erro"


class DocumentoRepetido(Exception):
    """O mesmo arquivo (mesmo SHA-256) já foi indexado antes."""

    def __init__(self, existente: Documento):
        """Guarda o documento que já está na base, para a mensagem citar nome e data."""
        super().__init__(existente.nome)
        self.existente = existente


class BaseIndisponivel(Exception):
    """O banco vetorial não respondeu (listar, excluir ou renomear documentos)."""


@lru_cache(maxsize=1)
def recursos_ingestao():
    """Carrega conversor Docling (sem segundo OCR), Presidio, tokenizer e embeddings uma única vez."""
    from transformers import AutoTokenizer
    from knowledge.services.embeddings import GeradorDeEmbeddings
    from knowledge.services.leitor import PresidioPIIObfuscator, criar_converter

    gerador = GeradorDeEmbeddings()
    tokenizer = AutoTokenizer.from_pretrained(gerador.nome_modelo, use_fast=True)
    return PresidioPIIObfuscator(), criar_converter(fazer_ocr=False), tokenizer, gerador


# ---------- originais ----------
def pasta_enviados() -> Path:
    """Pasta dos originais, criada na primeira vez só com acesso do dono (0700)."""
    pasta = Path(settings.INFOSUS_PASTA_ENVIADOS)
    pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
    return pasta


def guardar_original(arquivo, extensao: str) -> tuple[Path, str, int]:
    """Grava o arquivo como `<sha256><extensão>` e devolve (caminho, hash, tamanho em bytes).

    Escreve primeiro num arquivo temporário da mesma pasta e só então renomeia, para nunca
    deixar um original pela metade com o nome definitivo.
    """
    pasta = pasta_enviados()
    resumo = hashlib.sha256()
    tamanho = 0
    temporario = pasta / f".envio-{os.getpid()}-{id(arquivo)}.tmp"
    try:
        with temporario.open("wb") as destino:
            for parte in arquivo.chunks():
                resumo.update(parte)
                tamanho += len(parte)
                destino.write(parte)
        os.chmod(temporario, 0o600)
        final = pasta / f"{resumo.hexdigest()}{extensao}"
        os.replace(temporario, final)
    finally:
        temporario.unlink(missing_ok=True)
    return final, resumo.hexdigest(), tamanho


def _apagar_original_se_ninguem_usa(documento: Documento) -> None:
    """Apaga o original do documento se nenhum outro registro aponta para o mesmo arquivo."""
    if documento.arquivo and not Documento.objects.filter(arquivo=documento.arquivo).exclude(pk=documento.pk).exists():
        (Path(settings.INFOSUS_PASTA_ENVIADOS) / documento.arquivo).unlink(missing_ok=True)


# ---------- indexação ----------
def _indexar(original: Path, envio: EnvioValido, documento: Documento) -> None:
    """Extrai o texto do original guardado, divide em trechos e indexa no banco vetorial."""
    # imports aqui: o painel só carrega Docling, OCR e spaCy quando há envio de fato
    from tempfile import TemporaryDirectory

    from knowledge.services.ingestao import indexar_documento
    from knowledge.services.leitor import PREPARADORES, process_document
    from knowledge.services.separador import separar_por_secoes

    ofuscador, conversor, tokenizer, gerador = recursos_ingestao()
    with TemporaryDirectory() as pasta:  # arquivos intermediários (OCR, conversão HTML)
        preparado = PREPARADORES[envio.extensao](original, Path(pasta), str(documento.pk))
        texto, _ = process_document(preparado, ofuscador, conversor)
        indexar_documento(
            {"id": str(documento.pk), "title": envio.titulo or documento.nome, "date": envio.data_documento,
             "url": envio.url},
            separar_por_secoes(texto, tokenizer),
            gerador=gerador,
        )


def processar_documento(documento_id) -> Documento:
    """Indexa um documento em "processando" a partir do original guardado. Termina em `indexado`
    ou `erro` (a causa vai só para o log, sem o conteúdo). Com erro, o original é apagado: não há
    o que reprocessar e ele pode ter dados pessoais."""
    documento = Documento.objects.get(pk=documento_id)
    original = Path(settings.INFOSUS_PASTA_ENVIADOS) / documento.arquivo
    envio = EnvioValido(documento.url, original.suffix.lower(), documento.data_documento.strftime("%d/%m/%Y"),
                        documento.titulo)
    try:
        _indexar(original, envio, documento)
        documento.status = STATUS_INDEXADO
    except Exception as exc:
        log.error("Falha na ingestão (%s)", type(exc).__name__)
        documento.status = STATUS_ERRO
        _apagar_original_se_ninguem_usa(documento)
    documento.save(update_fields=["status"])
    return documento


# ---------- fila em segundo plano (relatório F10) ----------
_fila: "queue.Queue" = queue.Queue()
_trava = threading.Lock()
_trabalhador: threading.Thread | None = None
_retomou = False


def _trabalhar() -> None:
    """Processa a fila um documento por vez (a ingestão usa muita memória e CPU)."""
    while True:
        documento_id = _fila.get()
        try:
            close_old_connections()
            processar_documento(documento_id)
        except Exception as exc:  # o trabalhador nunca morre por causa de um documento
            log.error("Falha inesperada na fila de documentos (%s)", type(exc).__name__)
        finally:
            connection.close()
            _fila.task_done()


def agendar(documento_id) -> None:
    """Põe o documento na fila (ou processa na hora, com INFOSUS_INGESTAO_SINCRONA)."""
    global _trabalhador
    if getattr(settings, "INFOSUS_INGESTAO_SINCRONA", False):
        processar_documento(documento_id)
        return
    with _trava:
        if _trabalhador is None or not _trabalhador.is_alive():
            _trabalhador = threading.Thread(target=_trabalhar, name="infosus-ingestao", daemon=True)
            _trabalhador.start()
    _fila.put(documento_id)


def retomar_pendentes() -> int:
    """Na primeira chamada do processo, devolve à fila os documentos que ficaram em "processando"
    (o servidor reiniciou no meio da indexação). Devolve quantos foram retomados."""
    global _retomou
    with _trava:
        if _retomou:
            return 0
        _retomou = True
    pendentes = list(Documento.objects.filter(status=STATUS_PROCESSANDO).values_list("pk", flat=True))
    for documento_id in pendentes:
        agendar(documento_id)
    return len(pendentes)


def registrar_documento(arquivo, envio: EnvioValido) -> Documento:
    """Guarda o original, cria o registro em "processando" e agenda a indexação.

    Levanta DocumentoRepetido se o mesmo arquivo já estiver indexado ou em processamento.
    """
    original, sha256, tamanho = guardar_original(arquivo, envio.extensao)
    existente = (Documento.objects.filter(sha256=sha256, status__in=[STATUS_INDEXADO, STATUS_PROCESSANDO])
                 .order_by("enviado").first())
    if existente:
        raise DocumentoRepetido(existente)
    documento = Documento.objects.create(
        nome=arquivo.name[:255], sha256=sha256, tamanho=tamanho, url=envio.url, arquivo=original.name,
        data_documento=datetime.strptime(envio.data_documento, "%d/%m/%Y").date(), titulo=envio.titulo,
        status=STATUS_PROCESSANDO,
    )
    agendar(documento.pk)
    documento.refresh_from_db()
    return documento


# ---------- base vetorial: listar, renomear, excluir (relatório F27) ----------
def _conectar_base():
    """Conexão com o banco vetorial (separada para os testes trocarem)."""
    from knowledge.services.ingestao import conectar_ingestao
    return conectar_ingestao()


def documentos_da_base() -> list[dict] | None:
    """Documentos indexados na base vetorial, com a quantidade de trechos. None se a base não respondeu."""
    try:
        with _conectar_base() as conn:
            linhas = conn.execute(
                """SELECT d.id, d.titulo, d.url, d.data_documento, count(t.posicao)
                   FROM documentos d LEFT JOIN trechos t ON t.documento_id = d.id
                   GROUP BY d.id, d.titulo, d.url, d.data_documento"""
            ).fetchall()
    except Exception as exc:
        log.warning("Base vetorial indisponível para listar documentos (%s)", type(exc).__name__)
        return None
    return [{"id": str(i), "titulo": t, "url": u, "data_documento": d.isoformat() if d else None, "trechos": n}
            for i, t, u, d, n in linhas]


def listar_documentos() -> dict:
    """O que está na base (inclusive o que entrou por script) junto com os envios do painel.

    Cada item: id, titulo, nome do arquivo (se veio pelo painel), url, data_documento, enviado,
    status e trechos. `base_disponivel` diz se a base vetorial respondeu."""
    base = documentos_da_base()
    envios = {str(d["id"]): d for d in Documento.objects.values()}
    itens = []
    for doc in base or []:
        envio = envios.pop(doc["id"], None)
        itens.append({**doc, "nome": envio["nome"] if envio else "", "origem": "painel" if envio else "script",
                      "enviado": envio["enviado"].isoformat() if envio else None,
                      "status": envio["status"] if envio else STATUS_INDEXADO})
    for envio in envios.values():  # processando, com erro, ou indexado numa base que não respondeu
        itens.append({"id": str(envio["id"]), "titulo": envio["titulo"] or envio["nome"], "nome": envio["nome"],
                      "url": envio["url"], "origem": "painel",
                      "data_documento": envio["data_documento"].isoformat() if envio["data_documento"] else None,
                      "enviado": envio["enviado"].isoformat(), "status": envio["status"], "trechos": None})
    ordem = {STATUS_PROCESSANDO: 0, STATUS_ERRO: 1}
    itens.sort(key=lambda d: (ordem.get(d["status"], 2), -(int(d["enviado"].replace("-", "")) if d["enviado"] else 0),
                              (d["titulo"] or "").casefold()))
    return {"documentos": itens, "base_disponivel": base is not None}


def renomear_documento(documento_id: str, titulo: str) -> None:
    """Troca o título oficial (citado como fonte) na base e no registro do painel."""
    try:
        with _conectar_base() as conn:
            conn.execute("UPDATE documentos SET titulo = %s WHERE id = %s", (titulo, documento_id))
            conn.commit()
    except Exception as exc:
        raise BaseIndisponivel(type(exc).__name__) from None
    Documento.objects.filter(pk=documento_id).update(titulo=titulo)


def excluir_documento(documento_id: str) -> bool:
    """Apaga o documento da base (os trechos vão junto), o registro do painel e o original.
    Devolve False se o id não existe em nenhum dos dois."""
    registro = Documento.objects.filter(pk=documento_id).first()
    try:
        with _conectar_base() as conn:
            apagados = conn.execute("DELETE FROM documentos WHERE id = %s", (documento_id,)).rowcount
            conn.commit()
    except Exception as exc:
        if registro is None or registro.status == STATUS_INDEXADO:
            raise BaseIndisponivel(type(exc).__name__) from None
        apagados = 0  # envio com erro ou ainda sem trechos: não há nada na base
    if registro is not None:
        _apagar_original_se_ninguem_usa(registro)
        registro.delete()
    return bool(apagados) or registro is not None
