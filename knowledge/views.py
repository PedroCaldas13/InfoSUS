from functools import lru_cache
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from chat.models import Documento


@lru_cache(maxsize=1)
def recursos_ingestao():
    """Carrega conversor Docling (sem segundo OCR), Presidio, tokenizer e embeddings uma única vez."""
    from transformers import AutoTokenizer
    from .services.embeddings import GeradorDeEmbeddings
    from .services.leitor import PresidioPIIObfuscator, criar_converter

    gerador = GeradorDeEmbeddings()
    tokenizer = AutoTokenizer.from_pretrained(gerador.nome_modelo, use_fast=True)
    return PresidioPIIObfuscator(), criar_converter(fazer_ocr=False), tokenizer, gerador

@api_view(["GET", "POST"])
@permission_classes([IsAdminUser])
def documentos(request):
    if request.method == "GET":
        return Response(list(Documento.objects.order_by("-enviado").values()))
    arquivo = request.FILES.get("arquivo")
    url = request.data.get("url", "")
    try:
        fonte = urlsplit(url)
        oficial = fonte.scheme == "https" and (fonte.hostname or "").endswith(".gov.br")
    except ValueError:
        oficial = False
    if not oficial:
        return Response({"erro": "Informe a URL HTTPS oficial do documento em gov.br."}, status=400)
    ext = Path(arquivo.name).suffix.lower() if arquivo else ""
    if ext not in {".pdf", ".html", ".htm"} or not 0 < arquivo.size <= 10*1024*1024:
        return Response({"erro": "Envie um PDF ou HTML de até 10 MB."}, status=400)
    from datetime import datetime
    try:
        datetime.strptime(request.data.get("data_documento", ""), "%d/%m/%Y")
    except (ValueError, TypeError):
        return Response({"erro": "Data de publicação inválida."}, status=400)
    doc = Documento.objects.create(nome=arquivo.name[:255])
    try:
        from .services.ingestao import indexar_documento
        from .services.leitor import PREPARADORES, process_document
        from .services.separador import separar_por_secoes

        obfuscator, converter, tokenizer, gerador = recursos_ingestao()
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            original = raiz / ("original" + ext)
            with original.open("wb") as destino:
                for parte in arquivo.chunks():
                    destino.write(parte)
            preparado = PREPARADORES[ext](original, raiz, str(doc.pk))
            texto, _ = process_document(preparado, obfuscator, converter)
            indexar_documento(
                {"id": str(doc.pk), "title": doc.nome, "date": request.data["data_documento"], "url": url},
                separar_por_secoes(texto, tokenizer),
                gerador=gerador,
            )
        doc.status = "indexado"
    except Exception as exc:
        logging.getLogger(__name__).error("Falha na ingestão (%s)", type(exc).__name__)
        doc.status = "erro"
    doc.save(update_fields=["status"])
    if doc.status == "erro":
        return Response({"erro": "Falha ao indexar documento."}, status=503)
    return Response(Documento.objects.values().get(pk=doc.pk), status=201)
