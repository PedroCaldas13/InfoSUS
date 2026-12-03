"""Histórico de conversas: quem vê o quê, retenção (LGPD) e gravação."""
import os
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from chat.models import Conversa, Interacao
from chat.services.fonte import com_rodape_de_fonte
from chat.services.orquestrador import RESPOSTA_SEM_INFORMACAO

SEM_BASE = "sem_base"  # pergunta permitida, mas a base oficial não sustenta resposta
RETENCAO_PADRAO_DIAS = 90


def expurgar_antigas() -> None:
    """Remove conversas sem atividade acima do prazo de retenção da LGPD (ADR04, R10)."""
    valor = os.environ.get("INFOSUS_RETENCAO_DIAS", "").strip()
    dias = int(valor) if valor else RETENCAO_PADRAO_DIAS
    if dias > 0:
        limite = timezone.now() - timedelta(days=dias)
        Conversa.objects.filter(atualizada__lt=limite).delete()


def conversas_de(usuario, sessao: str):
    """Conversas do usuário logado ou, para visitante, da sessão do navegador."""
    expurgar_antigas()
    if usuario.is_authenticated:
        return Conversa.objects.filter(usuario=usuario)
    return Conversa.objects.filter(usuario=None, sessao=sessao)


def gravar_interacao(usuario, sessao: str, conversa, texto: str, resposta: str, fontes: list):
    """Grava a pergunta e a resposta, criando a conversa se for a primeira.
    Devolve (conversa, interacao)."""
    with transaction.atomic():
        if conversa is None:
            logado = usuario.is_authenticated
            conversa = Conversa.objects.create(
                usuario=usuario if logado else None, sessao="" if logado else sessao, titulo=texto[:100])
        item = Interacao.objects.create(conversa=conversa, pergunta=texto, resposta=resposta, fontes=fontes)
        conversa.save(update_fields=["atualizada"])
    return conversa, item


def mensagens_de(conversa):
    """Pares pergunta/resposta de uma conversa, no formato que o front desenha."""
    mensagens = []
    for i in conversa.interacoes.all():
        if i.resposta == RESPOSTA_SEM_INFORMACAO:
            bot = {"autor": "bot", "tipo": "fora_escopo", "motivo": SEM_BASE, "id": i.pk, "quando": i.quando}
        else:
            bot = {"autor": "bot", "tipo": "resposta", "resposta": com_rodape_de_fonte(i.resposta, i.fontes),
                   "id": i.pk, "fontes": i.fontes, "quando": i.quando}
        mensagens.extend([{"autor": "usuario", "texto": i.pergunta, "quando": i.quando}, bot])
    return mensagens
