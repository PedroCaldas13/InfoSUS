"""Envio de documentos pelo painel: guarda o original, extrai o texto e indexa na base vetorial.

O original fica em INFOSUS_PASTA_ENVIADOS com o nome `<sha256>.<extensão>`. Assim dá para
reprocessar tudo se o modelo de embeddings ou a divisão em trechos mudar, provar qual versão
foi indexada e recusar o mesmo arquivo enviado de novo. A pasta não é versionada nem servida
pelo site: o original ainda tem os dados pessoais que a ingestão anonimiza.
"""
import hashlib
import logging
import os
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from django.conf import settings

from chat.models import Documento
from knowledge.services.validacao import EnvioValido

log = logging.getLogger(__name__)

STATUS_INDEXADO, STATUS_ERRO = "indexado", "erro"


class DocumentoRepetido(Exception):
    """O mesmo arquivo (mesmo SHA-256) já foi indexado antes."""

    def __init__(self, existente: Documento):
        """Guarda o documento que já está na base, para a mensagem citar nome e data."""
        super().__init__(existente.nome)
        self.existente = existente


@lru_cache(maxsize=1)
def recursos_ingestao():
    """Carrega conversor Docling (sem segundo OCR), Presidio, tokenizer e embeddings uma única vez."""
    from transformers import AutoTokenizer
    from knowledge.services.embeddings import GeradorDeEmbeddings
    from knowledge.services.leitor import PresidioPIIObfuscator, criar_converter

    gerador = GeradorDeEmbeddings()
    tokenizer = AutoTokenizer.from_pretrained(gerador.nome_modelo, use_fast=True)
    return PresidioPIIObfuscator(), criar_converter(fazer_ocr=False), tokenizer, gerador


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
            {"id": str(documento.pk), "title": documento.nome, "date": envio.data_documento, "url": envio.url},
            separar_por_secoes(texto, tokenizer),
            gerador=gerador,
        )


def registrar_documento(arquivo, envio: EnvioValido) -> Documento:
    """Guarda o original, cria o registro e indexa. O status final é `indexado` ou `erro`
    (a causa vai só para o log, sem o conteúdo do documento).

    Levanta DocumentoRepetido se o mesmo arquivo já estiver indexado. Se a indexação falhar,
    o original é apagado (não há o que reprocessar e ele pode ter dados pessoais), a menos
    que outro registro já indexado use o mesmo arquivo.
    """
    original, sha256, tamanho = guardar_original(arquivo, envio.extensao)
    existente = Documento.objects.filter(sha256=sha256, status=STATUS_INDEXADO).first()
    if existente:
        raise DocumentoRepetido(existente)
    documento = Documento.objects.create(
        nome=arquivo.name[:255], sha256=sha256, tamanho=tamanho, url=envio.url, arquivo=original.name,
        data_documento=datetime.strptime(envio.data_documento, "%d/%m/%Y").date(),
    )
    try:
        _indexar(original, envio, documento)
        documento.status = STATUS_INDEXADO
    except Exception as exc:
        log.error("Falha na ingestão (%s)", type(exc).__name__)
        documento.status = STATUS_ERRO
        original.unlink(missing_ok=True)
    documento.save(update_fields=["status"])
    return documento
