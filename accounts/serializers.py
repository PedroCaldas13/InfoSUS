"""Formato e validação dos dados que chegam nas rotas de contas."""
from django.core.exceptions import ValidationError
from rest_framework import serializers

from accounts.dominio import dominio_recebe_email
from accounts.validadores import contem_emoji_ou_controle, validar_nome_pessoa, validar_senha_sem_emoji


class Cadastro(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    nome = serializers.CharField(max_length=150)
    senha = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate_email(self, valor):
        if contem_emoji_ou_controle(valor):
            raise ValidationError("O e-mail não pode conter emojis ou caracteres inválidos.")
        if not dominio_recebe_email(valor.rsplit("@", 1)[-1]):
            raise ValidationError("Este domínio de e-mail não existe. Confira o endereço digitado.")
        return valor

    def validate_nome(self, valor):
        return validar_nome_pessoa(valor)

    def validate_senha(self, valor):
        return validar_senha_sem_emoji(valor)


class Login(serializers.Serializer):
    login = serializers.CharField(max_length=150)
    senha = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate_login(self, valor):
        if contem_emoji_ou_controle(valor):
            raise ValidationError("E-mail ou usuário não pode conter emojis ou caracteres inválidos.")
        return valor

    def validate_senha(self, valor):
        return validar_senha_sem_emoji(valor)


class PedidoDeRecuperacao(serializers.Serializer):
    email = serializers.EmailField(max_length=150)


class NovaSenha(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    senha = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate_senha(self, valor):
        return validar_senha_sem_emoji(valor)
