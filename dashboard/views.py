"""Endpoint dos indicadores do painel administrativo (RF005, RF006)."""
from datetime import timedelta
from django.utils import timezone
from django.db.models import Count
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from chat.models import EventoMetrica
from dashboard.topicos import agrupar

ROTULOS_MOTIVO = {"nao_respondeu": "Não respondeu à minha pergunta", "incorreta": "Informação incorreta",
                  "dificil": "Difícil de entender", "outro": "Outro"}

@api_view(["GET"])
@permission_classes([IsAdminUser])
def indicadores(request):
    """Indicadores do painel no período (?dias=1 a 365): total e variação, avaliações, perguntas
    frequentes por tópico, motivos e comentários. Só administradores.
    """
    try:
        dias = int(request.query_params.get("dias", 7))
        if not 1 <= dias <= 365:
            raise ValueError
    except ValueError:
        return Response({"erro": "Período inválido."}, status=400)
    inicio = timezone.now() - timedelta(days=dias)
    # Eventos de métrica, não as conversas: apagar o histórico não muda o painel (relatório F26).
    atual = EventoMetrica.objects.filter(quando__gte=inicio)
    anterior = EventoMetrica.objects.filter(quando__gte=inicio-timedelta(days=dias), quando__lt=inicio).count()
    total = atual.count()
    # As perguntas já estão anonimizadas; perguntas quase iguais são somadas e agrupadas por tópico (RF008).
    frequentes, topicos = agrupar(list(atual.values_list("pergunta", flat=True)))
    positivas, negativas = atual.filter(util=True).count(), atual.filter(util=False).count()
    avaliadas = positivas + negativas
    return Response({"total_perguntas": total, "variacao_percentual": round(100*(total-anterior)/anterior) if anterior else None,
                     "avaliacoes_positivas": positivas, "avaliacoes_negativas": negativas,
                     # sem avaliações, os dois ficam em 0% (antes o negativo aparecia como 100%: relatório F25)
                     "percentual_positivas": round(100 * positivas / avaliadas, 1) if avaliadas else 0.0,
                     "percentual_negativas": round(100 * negativas / avaliadas, 1) if avaliadas else 0.0,
                     "perguntas_frequentes": frequentes, "topicos": topicos,
                     "motivos": [{"motivo": ROTULOS_MOTIVO.get(m["motivo"], m["motivo"] or "Não informado"), "quantidade": m["quantidade"]}
                                 for m in atual.filter(util=False).values("motivo").annotate(quantidade=Count("id")).order_by("-quantidade", "motivo")],
                     "comentarios": [{"util": c.util, "comentario": c.comentario, "quando": c.quando.isoformat()}
                                     for c in atual.exclude(util=None).exclude(comentario="").order_by("-quando")[:10]]})
