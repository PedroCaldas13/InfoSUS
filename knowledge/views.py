"""Camada HTTP do painel de documentos (somente administradores)."""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from chat.models import Documento
from knowledge.services.documentos import STATUS_ERRO, DocumentoRepetido, registrar_documento
from knowledge.services.validacao import EnvioInvalido, validar_envio


@api_view(["GET", "POST"])
@permission_classes([IsAdminUser])
def documentos(request):
    """GET lista os documentos enviados. POST valida e indexa um novo (400 dado inválido, 503 falha
    ao indexar, 409 arquivo repetido, 201 sucesso). Só administradores.
    """
    if request.method == "GET":
        return Response(list(Documento.objects.order_by("-enviado").values()))
    arquivo = request.FILES.get("arquivo")
    try:
        envio = validar_envio(request.data.get("url", ""), arquivo, request.data.get("data_documento", ""))
    except EnvioInvalido as erro:
        return Response({"erro": str(erro)}, status=400)
    try:
        documento = registrar_documento(arquivo, envio)
    except DocumentoRepetido as repetido:
        anterior = repetido.existente
        return Response({"erro": f"Este arquivo já está na base: \"{anterior.nome}\", enviado em "
                                 f"{anterior.enviado:%d/%m/%Y}."}, status=409)
    if documento.status == STATUS_ERRO:
        return Response({"erro": "Falha ao indexar documento."}, status=503)
    return Response(Documento.objects.values().get(pk=documento.pk), status=201)
