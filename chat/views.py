import logging
import os
from functools import lru_cache

from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Conversa, Interacao
from .services.limitador import LimitadorDeRequisicoes

@lru_cache(maxsize=1)
def recursos():
    from chat.services.anonimizador import criar_filtro
    from chat.services.llm_client import ClienteLLM
    from knowledge.services.embeddings import GeradorDeEmbeddings
    return criar_filtro(), GeradorDeEmbeddings(), ClienteLLM(os.environ["INFOSUS_LLM_MODEL"])

def minhas(request):
    if request.user.is_authenticated:
        return Conversa.objects.filter(usuario=request.user)
    if not request.session.session_key:
        request.session.create()
    return Conversa.objects.filter(usuario=None, sessao=request.session.session_key)

class Pergunta(serializers.Serializer):
    pergunta = serializers.CharField(max_length=4000)
    conversa_id = serializers.UUIDField(required=False, allow_null=True)

@api_view(["POST"])
def perguntar(request):
    entrada = Pergunta(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    conversas = minhas(request)
    conversa = get_object_or_404(conversas, pk=dados["conversa_id"]) if dados.get("conversa_id") else None
    espera = LimitadorDeRequisicoes(cache).segundos_de_espera(
        f"chat:{request.session.session_key or request.user.pk}")
    if espera:
        return Response({"esperar_s": espera}, status=429)
    try:
        from chat.services.recuperador import Recuperador, conectar, ler_distancia_maxima
        from chat.services.orquestrador import OrquestradorDeChat
        filtro, gerador, cliente = recursos()
        with conectar() as conn:
            chat = OrquestradorDeChat(filtro, Recuperador(gerador, conn, distancia_maxima=ler_distancia_maxima()), cliente)
            texto = filtro.filtrar(dados["pergunta"])
            resultado = chat.responder_filtrada(texto)
    except Exception as exc:
        logging.getLogger(__name__).exception("Falha ao responder pelo RAG")
        return Response({"erro": "Serviço de consulta indisponível."}, status=503)
    fontes = [{"titulo": f["titulo"], "url": f["url"], "numeros": f["trechos"]} for f in resultado["fontes"]]
    with transaction.atomic():
        if conversa is None:
            conversa = Conversa.objects.create(usuario=request.user if request.user.is_authenticated else None,
                                               sessao="" if request.user.is_authenticated else request.session.session_key, titulo=texto[:100])
        item = Interacao.objects.create(conversa=conversa, pergunta=texto, resposta=resultado["resposta"], fontes=fontes)
        conversa.save(update_fields=["atualizada"])
    return Response({"tipo": "resposta", "id": item.pk, "conversa_id": conversa.pk, "resposta": item.resposta, "fontes": fontes})

@api_view(["GET"])
def historico(request, id=None):
    conversas = minhas(request)
    if id is None:
        return Response([{"id": c.pk, "titulo": c.titulo, "atualizada": c.atualizada, "mensagens": mensagens_de(c)}
                         for c in conversas.order_by("-atualizada").prefetch_related("interacoes")])
    conversa = get_object_or_404(conversas, pk=id)
    return Response({"id": id, "titulo": conversa.titulo, "mensagens": mensagens_de(conversa)})

def mensagens_de(conversa):
    mensagens = []
    for i in conversa.interacoes.all():
        mensagens.extend([{"autor": "usuario", "texto": i.pergunta, "quando": i.quando},
                          {"autor": "bot", "tipo": "resposta", "resposta": i.resposta, "id": i.pk, "fontes": i.fontes, "quando": i.quando}])
    return mensagens

class Avaliacao(serializers.Serializer):
    resposta_id = serializers.IntegerField(min_value=1)
    util = serializers.BooleanField()
    motivo = serializers.CharField(max_length=120, allow_blank=True, allow_null=True, required=False)
    comentario = serializers.CharField(max_length=2000, allow_blank=True, required=False)

@api_view(["POST"])
def feedback(request):
    entrada = Avaliacao(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    item = get_object_or_404(Interacao, pk=dados["resposta_id"], conversa__in=minhas(request))
    item.util = dados["util"]
    item.motivo = dados.get("motivo") or ""
    item.comentario = recursos()[0].filtrar(dados["comentario"]) if dados.get("comentario") else ""
    item.save(update_fields=["util", "motivo", "comentario"])
    return Response({"ok": True})
