"""Modelos do chat: conversas, interações (pergunta, resposta, fontes e avaliação) e registro dos documentos enviados."""
import uuid
from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

class Conversa(models.Model):
    """Conversa do chat, de um usuário logado ou de um visitante (identificado pela sessão)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE)
    sessao = models.CharField(max_length=64, blank=True)
    titulo = models.CharField(max_length=100)
    fixada = models.BooleanField(default=False)  # aparece no topo da barra lateral
    atualizada = models.DateTimeField(auto_now=True)

class EventoMetrica(models.Model):
    """Pergunta registrada para os indicadores do painel, sem ligação com a conversa (relatório F26).

    O cidadão pode apagar o histórico (RN02) e os indicadores continuam valendo: o evento guarda só o
    texto já anonimizado e a avaliação, não aponta para conta, sessão nem conversa, e é apagado pela
    retenção própria (INFOSUS_RETENCAO_METRICAS_DIAS, padrão 365 dias).
    """
    class Meta:
        """Eventos em ordem de criação."""
        ordering = ["pk"]

    quando = models.DateTimeField(auto_now_add=True, db_index=True)
    pergunta = models.TextField()
    util = models.BooleanField(null=True)
    motivo = models.CharField(max_length=120, blank=True)
    comentario = models.TextField(blank=True)


class Interacao(models.Model):
    """Pergunta e resposta de uma conversa, com as fontes citadas e a avaliação de utilidade."""
    class Meta:
        """Interações em ordem de criação."""
        ordering = ["pk"]

    conversa = models.ForeignKey(Conversa, on_delete=models.CASCADE, related_name="interacoes")
    pergunta = models.TextField()
    resposta = models.TextField()
    fontes = models.JSONField()
    quando = models.DateTimeField(auto_now_add=True)
    util = models.BooleanField(null=True)
    motivo = models.CharField(max_length=120, blank=True)
    comentario = models.TextField(blank=True)
    # cópia anônima para o painel; sobrevive à exclusão da conversa (relatório F26)
    evento = models.ForeignKey(EventoMetrica, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

class Documento(models.Model):
    """Registro de um documento enviado pelo painel, com o status da indexação."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    nome = models.CharField(max_length=255)
    enviado = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=16, default="processando")
    # original guardado em INFOSUS_PASTA_ENVIADOS (fora do Git): permite reprocessar,
    # provar qual versão foi indexada e recusar o mesmo arquivo duas vezes
    sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    tamanho = models.PositiveIntegerField(default=0)
    url = models.URLField(max_length=500, blank=True)
    data_documento = models.DateField(null=True, blank=True)
    arquivo = models.CharField(max_length=255, blank=True)  # nome do arquivo dentro da pasta de enviados
    titulo = models.CharField(max_length=255, blank=True)   # título oficial, citado como fonte (relatório F11)


@receiver(post_save, sender=Interacao)
def _espelhar_no_evento(sender, instance, created, raw=False, **kwargs):
    """Cada interação tem um evento de métrica; a avaliação feita depois é copiada para ele."""
    if raw:
        return
    if instance.evento_id is None:
        evento = EventoMetrica.objects.create(pergunta=instance.pergunta, util=instance.util,
                                              motivo=instance.motivo, comentario=instance.comentario)
        Interacao.objects.filter(pk=instance.pk).update(evento=evento)
        instance.evento_id = evento.pk
        return
    EventoMetrica.objects.filter(pk=instance.evento_id).update(
        util=instance.util, motivo=instance.motivo, comentario=instance.comentario)
