import logging
import os
from datetime import timedelta
from functools import lru_cache

from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Conversa, Interacao
from .services.escopo import VerificadorEscopo
from .services.fonte import com_rodape_de_fonte
from .services.falhas import FalhaDoFiltro
from .services.limitador import LimitadorDeRequisicoes, chaves_cliente
from .services.orquestrador import RESPOSTA_SEM_INFORMACAO

SEM_BASE = "sem_base"  # pergunta permitida, mas a base oficial não sustenta resposta
MOTIVOS_FEEDBACK = ["nao_respondeu", "incorreta", "dificil", "outro"]  # PT06
RETENCAO_PADRAO_DIAS = 90

@lru_cache(maxsize=1)
def recursos():
    """Filtro LGPD, gerador de embeddings e cliente do LLM, criados uma vez só."""
    from chat.services.anonimizador import criar_filtro
    from chat.services.llm_client import ClienteLLM
    from knowledge.services.embeddings import GeradorDeEmbeddings
    return criar_filtro(), GeradorDeEmbeddings(), ClienteLLM(os.environ["INFOSUS_LLM_MODEL"])

def expurgar_antigas() -> None:
    """Remove conversas sem atividade acima do prazo de retenção da LGPD (ADR04, R10)."""
    valor = os.environ.get("INFOSUS_RETENCAO_DIAS", "").strip()
    dias = int(valor) if valor else RETENCAO_PADRAO_DIAS
    if dias > 0:
        limite = timezone.now() - timedelta(days=dias)
        Conversa.objects.filter(atualizada__lt=limite).delete()


def minhas(request):
    """Conversas do usuário logado ou, para visitante, da sessão do navegador."""
    expurgar_antigas()
    if request.user.is_authenticated:
        return Conversa.objects.filter(usuario=request.user)
    if not request.session.session_key:
        request.session.create()
    return Conversa.objects.filter(usuario=None, sessao=request.session.session_key)

class Pergunta(serializers.Serializer):
    pergunta = serializers.CharField(max_length=4000)
    conversa_id = serializers.UUIDField(required=False, allow_null=True)

def fora_do_escopo(motivo, conversa=None, interacao=None):
    """Resposta padrão de recusa (PT07): nenhuma resposta nem fonte é exibida."""
    corpo = {"tipo": "fora_escopo", "motivo": motivo, "conversa_id": conversa.pk if conversa else None}
    if interacao is not None:
        corpo["id"] = interacao.pk
    return Response(corpo)


@api_view(["POST"])
def perguntar(request):
    """Responde uma pergunta (RF010). Ordem das etapas, como no DS-01 do P2:
    limite de requisições, anonimização (LGPD), verificação de escopo, busca na
    base oficial e geração. Qualquer falha antes da gravação bloqueia a consulta."""
    entrada = Pergunta(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    conversas = minhas(request)
    conversa = get_object_or_404(conversas, pk=dados["conversa_id"]) if dados.get("conversa_id") else None
    espera = LimitadorDeRequisicoes(cache).verificar_chaves(chaves_cliente(request, "chat"))
    if espera:
        return Response({"esperar_s": espera}, status=429)

    # 1. Anonimização: primeira etapa, antes de busca, LLM e banco (RN02, RF009).
    #    Se o filtro falhar, nada segue e nada é gravado (fail-closed).
    try:
        filtro, gerador, cliente = recursos()
        texto = filtro.filtrar(dados["pergunta"])
    except Exception as exc:
        logging.getLogger(__name__).error("Falha no filtro de anonimização (%s)", type(exc).__name__)
        return Response({"erro": "Não foi possível processar sua pergunta com segurança. Tente novamente."}, status=503)

    # 2. Escopo: ofensa, prompt injection, pedido clínico ou pergunta vazia (RN03, RN05).
    #    Bloqueada sem busca, sem LLM e sem gravar a pergunta.
    motivo = VerificadorEscopo().verificar(texto)
    if motivo:
        return fora_do_escopo(motivo, conversa)

    # 3. Busca na base oficial e geração com citações (RN01, RN04).
    log = logging.getLogger(__name__)
    from chat.services.recuperador import Recuperador, conectar, ler_distancia_maxima
    from chat.services.orquestrador import OrquestradorDeChat
    try:
        conn = conectar()
    except Exception as exc:
        log.error("Banco vetorial indisponível (%s). Confira se o container está de pé "
                  "(docker compose up -d, na pasta BDvetorial) e INFOSUS_VECTOR_HOST/PORT/PASSWORD no .env.",
                  type(exc).__name__)
        return Response({"erro": "Serviço de consulta indisponível."}, status=503)
    try:
        with conn:
            chat = OrquestradorDeChat(filtro, Recuperador(gerador, conn, distancia_maxima=ler_distancia_maxima()), cliente)
            resultado = chat.responder_filtrada(texto)
    except Exception as exc:
        # RuntimeError vem do ClienteLLM e traz só o motivo (Ollama fora do ar, modelo ausente...).
        motivo_llm = str(exc) if isinstance(exc, RuntimeError) else ""
        log.error("Falha ao responder pelo RAG (%s)%s", type(exc).__name__, f": {motivo_llm}" if motivo_llm else "")
        return Response({"erro": "Serviço de consulta indisponível."}, status=503)

    fontes = [{"titulo": f["titulo"], "url": f["url"], "numeros": f["trechos"]} for f in resultado["fontes"]]
    with transaction.atomic():
        if conversa is None:
            conversa = Conversa.objects.create(usuario=request.user if request.user.is_authenticated else None,
                                               sessao="" if request.user.is_authenticated else request.session.session_key, titulo=texto[:100])
        item = Interacao.objects.create(conversa=conversa, pergunta=texto, resposta=resultado["resposta"], fontes=fontes)
        conversa.save(update_fields=["atualizada"])
    # Sem base oficial para responder: fica no histórico (o painel mostra os temas
    # sem documento), mas o cidadão vê a recusa padrão, sem fontes nem avaliação.
    if resultado["fora_escopo"]:
        return fora_do_escopo(SEM_BASE, conversa, item)
    return Response({"tipo": "resposta", "id": item.pk, "conversa_id": conversa.pk,
                     "resposta": com_rodape_de_fonte(item.resposta, fontes), "fontes": fontes})


@api_view(["GET", "DELETE"])
def historico(request, id=None):
    """Lista, abre ou exclui definitivamente conversas do próprio usuário (RF012, RN02)."""
    conversas = minhas(request)
    if request.method == "DELETE":
        if id is None:
            conversas.delete()
        else:
            conversa = get_object_or_404(conversas, pk=id)
            conversa.delete()
        return Response({"ok": True})
    if id is None:
        return Response([{"id": c.pk, "titulo": c.titulo, "atualizada": c.atualizada, "mensagens": mensagens_de(c)}
                         for c in conversas.order_by("-atualizada").prefetch_related("interacoes")])
    conversa = get_object_or_404(conversas, pk=id)
    return Response({"id": id, "titulo": conversa.titulo, "mensagens": mensagens_de(conversa)})

def mensagens_de(conversa):
    """Pares pergunta/resposta de uma conversa, no formato que o front desenha."""
    mensagens = []
    for i in conversa.interacoes.all():
        if i.resposta == RESPOSTA_SEM_INFORMACAO:
            bot = {"autor": "bot", "tipo": "fora_escopo", "motivo": SEM_BASE, "id": i.pk, "quando": i.quando}
        else:
            bot = {"autor": "bot", "tipo": "resposta", "resposta": com_rodape_de_fonte(i.resposta, i.fontes), "id": i.pk, "fontes": i.fontes, "quando": i.quando}
        mensagens.extend([{"autor": "usuario", "texto": i.pergunta, "quando": i.quando}, bot])
    return mensagens

class Avaliacao(serializers.Serializer):
    resposta_id = serializers.IntegerField(min_value=1)
    util = serializers.BooleanField()
    motivo = serializers.ChoiceField(choices=MOTIVOS_FEEDBACK, allow_blank=True, allow_null=True, required=False)
    comentario = serializers.CharField(max_length=2000, allow_blank=True, required=False)

    def validate(self, dados):
        """Avaliação negativa exige o motivo (RF007, PT06)."""
        if not dados["util"] and not dados.get("motivo"):
            raise serializers.ValidationError({"motivo": ["Informe o motivo da avaliação negativa."]})
        return dados

@api_view(["POST"])
def feedback(request):
    """Registra a avaliação de utilidade da resposta (RF007), já anonimizada."""
    entrada = Avaliacao(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    item = get_object_or_404(Interacao, pk=dados["resposta_id"], conversa__in=minhas(request))
    if item.resposta == RESPOSTA_SEM_INFORMACAO:  # só respostas informativas são avaliadas
        return Response({"erro": "Esta interação não tem resposta para avaliar."}, status=400)
    try:
        comentario = recursos()[0].filtrar(dados["comentario"]) if dados.get("comentario") else ""
    except FalhaDoFiltro:
        return Response({"erro": "Não foi possível registrar o comentário com segurança."}, status=503)
    item.util = dados["util"]
    item.motivo = dados.get("motivo") or ""
    item.comentario = comentario
    item.save(update_fields=["util", "motivo", "comentario"])
    return Response({"ok": True})
