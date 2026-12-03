"""Envio de documentos pelo painel: grava o arquivo, extrai o texto e indexa na base vetorial."""
import logging
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from chat.models import Documento
from knowledge.services.validacao import EnvioValido

log = logging.getLogger(__name__)

STATUS_INDEXADO, STATUS_ERRO = "indexado", "erro"


@lru_cache(maxsize=1)
def recursos_ingestao():
    """Carrega conversor Docling (sem segundo OCR), Presidio, tokenizer e embeddings uma única vez."""
    from transformers import AutoTokenizer
    from knowledge.services.embeddings import GeradorDeEmbeddings
    from knowledge.services.leitor import PresidioPIIObfuscator, criar_converter

    gerador = GeradorDeEmbeddings()
    tokenizer = AutoTokenizer.from_pretrained(gerador.nome_modelo, use_fast=True)
    return PresidioPIIObfuscator(), criar_converter(fazer_ocr=False), tokenizer, gerador


def _indexar(arquivo, envio: EnvioValido, documento: Documento) -> None:
    """Grava o arquivo, extrai o texto, divide em trechos e indexa no banco vetorial."""
    # imports aqui: o painel só carrega Docling, OCR e spaCy quando há envio de fato
    from knowledge.services.ingestao import indexar_documento
    from knowledge.services.leitor import PREPARADORES, process_document
    from knowledge.services.separador import separar_por_secoes

    ofuscador, conversor, tokenizer, gerador = recursos_ingestao()
    with TemporaryDirectory() as pasta:
        raiz = Path(pasta)
        original = raiz / ("original" + envio.extensao)
        with original.open("wb") as destino:
            for parte in arquivo.chunks():
                destino.write(parte)
        preparado = PREPARADORES[envio.extensao](original, raiz, str(documento.pk))
        texto, _ = process_document(preparado, ofuscador, conversor)
        indexar_documento(
            {"id": str(documento.pk), "title": documento.nome, "date": envio.data_documento, "url": envio.url},
            separar_por_secoes(texto, tokenizer),
            gerador=gerador,
        )


def registrar_documento(arquivo, envio: EnvioValido) -> Documento:
    """Cria o registro e indexa o arquivo. O status final é `indexado` ou `erro`
    (a causa vai só para o log, sem o conteúdo do documento)."""
    documento = Documento.objects.create(nome=arquivo.name[:255])
    try:
        _indexar(arquivo, envio, documento)
        documento.status = STATUS_INDEXADO
    except Exception as exc:
        log.error("Falha na ingestão (%s)", type(exc).__name__)
        documento.status = STATUS_ERRO
    documento.save(update_fields=["status"])
    return documento
