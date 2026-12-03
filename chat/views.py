"""Camada HTTP do chat: lê a requisição, chama os serviços e monta a resposta."""
import logging

from django.core.cache import cache
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Interacao
from .serializers import AlteracaoConversa, Avaliacao, Pergunta
from .services import composicao
from .services.avaliacao import InteracaoNaoAvaliavel, registrar_avaliacao
from .services.consulta import ConsultaIndisponivel
from .services.escopo import VerificadorEscopo
from .services.falhas import FalhaDoFiltro, ServicoOcupado
from .services.fonte import com_rodape_de_fonte
from .services.historico import SEM_BASE, conversas_de, gravar_interacao, mensagens_de, trocas_anteriores
from .services.limitador import LimitadorDeRequisicoes, chaves_cliente


# F9: segundos sugeridos ao cidadão (e no Retry-After) quando a fila do LLM está cheia.
ESPERA_SE_OCUPADO_S = 5


def minhas(request):
    """Conversas do usuário logado ou, para visitante, da sessão do navegador."""
    if not request.user.is_authenticated and not request.session.session_key:
        request.session.create()
    return conversas_de(request.user, request.session.session_key)


def filtrar_com_tema(filtro, pergunta: str) -> tuple[str, str]:
    """(texto para gravar, texto para consultar). Filtros sem a versão "com tema" (dublês, outras
    implementações) usam o mesmo texto anonimizado nos dois (F20)."""
    if hasattr(filtro, "filtrar_com_tema"):
        return filtro.filtrar_com_tema(pergunta)
    texto = filtro.filtrar(pergunta)
    return texto, texto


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
        texto, texto_consulta = filtrar_com_tema(composicao.filtro_de_anonimizacao(), dados["pergunta"])
    except Exception as exc:
        logging.getLogger(__name__).error("Falha no filtro de anonimização (%s)", type(exc).__name__)
        return Response({"erro": "Não foi possível processar sua pergunta com segurança. Tente novamente."}, status=503)

    # 2. Escopo: ofensa, prompt injection, pedido clínico ou pergunta vazia (RN03, RN05).
    #    Bloqueada sem busca, sem LLM e sem gravar a pergunta.
    motivo = VerificadorEscopo().verificar(texto)
    if motivo:
        return fora_do_escopo(motivo, conversa)

    # 3. Busca na base oficial e geração com citações (RN01, RN04).
    try:
        resultado = composicao.servico_de_consulta().consultar(texto_consulta, trocas_anteriores(conversa))
    except ServicoOcupado:
        # F9: fila do LLM cheia. Nada é gravado; o front avisa e devolve a pergunta ao campo.
        return Response({"erro": "Muitas pessoas estão perguntando agora. Tente de novo em instantes.",
                         "ocupado": True, "esperar_s": ESPERA_SE_OCUPADO_S}, status=503,
                        headers={"Retry-After": str(ESPERA_SE_OCUPADO_S)})
    except ConsultaIndisponivel:
        return Response({"erro": "Serviço de consulta indisponível."}, status=503)

    fontes = [f.registro() for f in resultado.fontes]
    conversa, item = gravar_interacao(request.user, request.session.session_key, conversa,
                                      texto, resultado.resposta, fontes)
    # Sem base oficial para responder: fica no histórico (o painel mostra os temas
    # sem documento), mas o cidadão vê a recusa padrão, sem fontes nem avaliação.
    if resultado.fora_escopo:
        return fora_do_escopo(SEM_BASE, conversa, item)
    return Response({"tipo": "resposta", "id": item.pk, "conversa_id": conversa.pk,
                     "resposta": com_rodape_de_fonte(item.resposta, fontes), "fontes": fontes})


def resumo_da_conversa(conversa, com_mensagens=True):
    """Conversa no formato que o front desenha (lista lateral e página de conversas)."""
    dados = {"id": conversa.pk, "titulo": conversa.titulo, "fixada": conversa.fixada, "atualizada": conversa.atualizada}
    if com_mensagens:
        dados["mensagens"] = mensagens_de(conversa)
    return dados


@api_view(["GET", "DELETE", "PATCH"])
def historico(request, id=None):
    """Lista, abre, altera (fixar/renomear) ou exclui definitivamente conversas do próprio usuário (RF012, RN02)."""
    conversas = minhas(request)
    if request.method == "DELETE":
        if id is None:
            conversas.delete()
        else:
            get_object_or_404(conversas, pk=id).delete()
        return Response({"ok": True})
    if request.method == "PATCH":
        if id is None:
            return Response({"erro": "Informe a conversa."}, status=405)
        return alterar_conversa(request, get_object_or_404(conversas, pk=id))
    if id is None:
        return Response([resumo_da_conversa(c) for c in conversas.order_by("-atualizada").prefetch_related("interacoes")])
    return Response(resumo_da_conversa(get_object_or_404(conversas, pk=id)))


def alterar_conversa(request, conversa):
    """Fixa/desafixa ou renomeia. O novo título passa pelo filtro LGPD, como a pergunta (RN02);
    usa update() para não mexer em "atualizada": fixar não deve reordenar as recentes."""
    entrada = AlteracaoConversa(data=request.data)
    entrada.is_valid(raise_exception=True)
    mudancas = dict(entrada.validated_data)
    if "titulo" in mudancas:
        try:
            mudancas["titulo"] = composicao.filtro_de_anonimizacao().filtrar(mudancas["titulo"])[:100]
        except Exception as exc:
            logging.getLogger(__name__).error("Falha no filtro de anonimização (%s)", type(exc).__name__)
            return Response({"erro": "Não foi possível renomear com segurança. Tente novamente."}, status=503)
        if not mudancas["titulo"].strip():
            return Response({"titulo": ["O título não pode ficar vazio."]}, status=400)
    type(conversa).objects.filter(pk=conversa.pk).update(**mudancas)
    conversa.refresh_from_db()
    return Response(resumo_da_conversa(conversa, com_mensagens=False))


@api_view(["POST"])
def feedback(request):
    """Registra a avaliação de utilidade da resposta (RF007), já anonimizada."""
    entrada = Avaliacao(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    item = get_object_or_404(Interacao, pk=dados["resposta_id"], conversa__in=minhas(request))
    try:
        atualizada = registrar_avaliacao(item, composicao.filtro_de_anonimizacao(), dados["util"],
                                         dados.get("motivo"), dados.get("comentario", ""))
    except InteracaoNaoAvaliavel:
        return Response({"erro": "Esta interação não tem resposta para avaliar."}, status=400)
    except FalhaDoFiltro:
        return Response({"erro": "Não foi possível registrar o comentário com segurança."}, status=503)
    return Response({"ok": True, "atualizada": atualizada})
