"""Endpoints dos documentos do painel: listar a base, enviar, renomear e excluir. Só administradores."""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from chat.models import Documento
from knowledge.services import documentos as servico
from knowledge.services.validacao import EnvioInvalido, validar_envio


@api_view(["GET", "POST"])
@permission_classes([IsAdminUser])
def documentos(request):
    """GET lista a base vetorial com os envios do painel (relatório F27). POST valida, guarda o
    original e agenda a indexação: 202 em processamento, 201 já indexado (modo síncrono), 503 falha
    ao indexar (modo síncrono), 409 arquivo repetido, 400 dado inválido.
    """
    if request.method == "GET":
        servico.retomar_pendentes()
        return Response(servico.listar_documentos())
    arquivo = request.FILES.get("arquivo")
    try:
        envio = validar_envio(request.data.get("url", ""), arquivo, request.data.get("data_documento", ""),
                              titulo=request.data.get("titulo", ""))
    except EnvioInvalido as erro:
        return Response({"erro": str(erro)}, status=400)
    try:
        documento = servico.registrar_documento(arquivo, envio)
    except servico.DocumentoRepetido as repetido:
        anterior = repetido.existente
        return Response({"erro": f"Este arquivo já está na base: \"{anterior.titulo or anterior.nome}\", enviado em "
                                 f"{anterior.enviado:%d/%m/%Y}."}, status=409)
    if documento.status == servico.STATUS_ERRO:
        return Response({"erro": "Falha ao indexar documento."}, status=503)
    return Response(Documento.objects.values().get(pk=documento.pk), status=201 if documento.status == servico.STATUS_INDEXADO else 202)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAdminUser])
def documento(request, id):
    """PATCH {"titulo"} troca o título oficial; DELETE apaga da base, do painel e o original
    (relatório F27). 404 se não existe; 503 se a base vetorial não respondeu."""
    try:
        if request.method == "DELETE":
            if not servico.excluir_documento(str(id)):
                return Response({"erro": "Documento não encontrado."}, status=404)
            return Response({"ok": True})
        titulo = " ".join(str(request.data.get("titulo", "")).split())
        if not 5 <= len(titulo) <= 255:
            return Response({"erro": "Informe o título oficial do documento (de 5 a 255 caracteres)."}, status=400)
        servico.renomear_documento(str(id), titulo)
        return Response({"ok": True, "titulo": titulo})
    except servico.BaseIndisponivel:
        return Response({"erro": "A base de documentos não respondeu. Tente de novo."}, status=503)
