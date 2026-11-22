import uuid
from django.conf import settings
from django.db import models

class Conversa(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE)
    sessao = models.CharField(max_length=64, blank=True)
    titulo = models.CharField(max_length=100)
    atualizada = models.DateTimeField(auto_now=True)

class Interacao(models.Model):
    class Meta:
        ordering = ["pk"]

    conversa = models.ForeignKey(Conversa, on_delete=models.CASCADE, related_name="interacoes")
    pergunta = models.TextField()
    resposta = models.TextField()
    fontes = models.JSONField()
    quando = models.DateTimeField(auto_now_add=True)
    util = models.BooleanField(null=True)
    motivo = models.CharField(max_length=120, blank=True)
    comentario = models.TextField(blank=True)

class Documento(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    nome = models.CharField(max_length=255)
    enviado = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=16, default="processando")
