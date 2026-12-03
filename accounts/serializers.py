"""Formato e validação dos dados que chegam nas rotas de contas."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework import serializers

from accounts.dominio import dominio_recebe_email
from accounts.validadores import contem_emoji_ou_controle, validar_nome_pessoa, validar_senha_sem_emoji


class Cadastro(serializers.Serializer):
    """Dados do cadastro: e-mail com domínio real, nome só com letras e senha de 8 a 128 caracteres."""
    email = serializers.EmailField(max_length=150)
    nome = serializers.CharField(max_length=150)
    senha = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate_email(self, valor):
        """Recusa e-mail com emoji ou caractere de controle e domínio que não recebe e-mail (MX)."""
        if contem_emoji_ou_controle(valor):
            raise ValidationError("O e-mail não pode conter emojis ou caracteres inválidos.")
        if not dominio_recebe_email(valor.rsplit("@", 1)[-1]):
            raise ValidationError("Este domínio de e-mail não existe. Confira o endereço digitado.")
        return valor

    def validate_nome(self, valor):
        """Normaliza os espaços e aceita só letras e separadores comuns de nome."""
        return validar_nome_pessoa(valor)

    def validate_senha(self, valor):
        """Recusa senha com emoji ou caractere de controle."""
        return validar_senha_sem_emoji(valor)

    def validate(self, dados):
        """Senha forte (relatório F8): validadores do Django, comparando com e-mail e nome."""
        provisorio = get_user_model()(username=dados["email"], email=dados["email"], first_name=dados["nome"])
        _exigir_senha_forte(dados["senha"], provisorio)
        return dados


def _exigir_senha_forte(senha: str, usuario=None) -> None:
    """Aplica AUTH_PASSWORD_VALIDATORS; os motivos voltam no campo "senha", em português."""
    try:
        validate_password(senha, usuario)
    except ValidationError as erro:
        raise serializers.ValidationError({"senha": list(erro.messages)}) from None


class Login(serializers.Serializer):
    """Dados do login: e-mail ou nome de usuário e a senha."""
    login = serializers.CharField(max_length=150)
    senha = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate_login(self, valor):
        """Recusa e-mail ou usuário com emoji ou caractere de controle."""
        if contem_emoji_ou_controle(valor):
            raise ValidationError("E-mail ou usuário não pode conter emojis ou caracteres inválidos.")
        return valor

    def validate_senha(self, valor):
        """Recusa senha com emoji ou caractere de controle."""
        return validar_senha_sem_emoji(valor)


class PedidoDeRecuperacao(serializers.Serializer):
    """E-mail para o qual enviar o link de criação de senha nova."""
    email = serializers.EmailField(max_length=150)


class NovaSenha(serializers.Serializer):
    """Dados do link de recuperação (uid e token) e a senha nova."""
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    senha = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate_senha(self, valor):
        """Recusa senha com emoji ou caractere de controle e senha fraca (relatório F8)."""
        valor = validar_senha_sem_emoji(valor)
        _exigir_senha_forte(valor)
        return valor


class PerfilDeAcesso(serializers.Serializer):
    """Corpo do PATCH /api/contas/usuarios/<id>: só aceita true ou false."""
    admin = serializers.BooleanField()


class AlteracaoDaConta(serializers.Serializer):
    """Corpo do PATCH /api/contas/conta (Configurações): por enquanto, só o nome."""
    nome = serializers.CharField(max_length=150)

    def validate_nome(self, valor):
        """Mesma regra do cadastro: só letras e separadores comuns de nome."""
        return validar_nome_pessoa(valor)
