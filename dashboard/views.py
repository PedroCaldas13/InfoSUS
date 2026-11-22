from datetime import timedelta
from django.utils import timezone
from django.db.models import Count, F
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from chat.models import Interacao

@api_view(["GET"])
@permission_classes([IsAdminUser])
def indicadores(request):
    try:
        dias = int(request.query_params.get("dias", 7))
        if not 1 <= dias <= 365:
            raise ValueError
    except ValueError:
        return Response({"erro": "Período inválido."}, status=400)
    inicio = timezone.now() - timedelta(days=dias)
    atual = Interacao.objects.filter(quando__gte=inicio)
    anterior = Interacao.objects.filter(quando__gte=inicio-timedelta(days=dias), quando__lt=inicio).count()
    total = atual.count()
    temas = atual.values(tema=F("pergunta")).annotate(quantidade=Count("id")).order_by("-quantidade", "tema")[:5]
    return Response({"total_perguntas": total, "variacao_percentual": round(100*(total-anterior)/anterior) if anterior else None,
                     "avaliacoes_positivas": atual.filter(util=True).count(), "avaliacoes_negativas": atual.filter(util=False).count(),
                     "perguntas_frequentes": list(temas)})
