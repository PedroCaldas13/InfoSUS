"""Regras de conta: criar usuário, autenticar e levar as conversas de visitante."""
from django.contrib.auth import authenticate, get_user_model, login
from django.db import IntegrityError, transaction

from accounts.services.administradores import admin_fixo, promover_admin_inicial
from chat.models import Conversa


class EmailJaCadastrado(Exception):
    """Já existe uma conta com este e-mail."""


def perfil(user) -> dict:
    """Dados do usuário que o front-end recebe."""
    return {"nome": user.first_name or user.username, "email": user.email, "admin": user.is_staff}


def detalhes_da_conta(user) -> dict:
    """O básico da conta para a página de Configurações: perfil, datas e quantas conversas há."""
    return {
        **perfil(user),
        "admin_fixo": admin_fixo(user),
        "cadastro": user.date_joined,
        "ultimo_acesso": user.last_login,
        "conversas": Conversa.objects.filter(usuario=user).count(),
    }


def alterar_nome(user, nome: str) -> None:
    """Troca o nome mostrado na conta (o e-mail continua sendo o login)."""
    user.first_name = nome
    user.save(update_fields=["first_name"])


def criar_usuario(email: str, nome: str, senha: str):
    """O e-mail (sem diferenciar maiúsculas) é o nome de usuário."""
    email = email.casefold()
    try:
        with transaction.atomic():
            return get_user_model().objects.create_user(email, email, senha, first_name=nome)
    except IntegrityError as erro:
        raise EmailJaCadastrado(email) from erro


def autenticar(request, identificador: str, senha: str):
    """Aceita e-mail ou nome de usuário, sem diferenciar maiúsculas: contas
    criadas por `createsuperuser` podem ter o e-mail fora do username.
    Devolve o usuário ou None."""
    modelo = get_user_model()
    candidato = (
        modelo.objects.filter(username__iexact=identificador).first()
        or modelo.objects.filter(email__iexact=identificador).first()
    )
    if candidato is None:
        return None
    return authenticate(request, username=candidato.get_username(), password=senha)


def entrar_na_conta(request, user) -> None:
    """Faz o login e leva para a conta as conversas que a pessoa teve como
    visitante nesta sessão (o Django troca a chave da sessão no login).
    Quem está em INFOSUS_ADMINS_INICIAIS vira administrador aqui."""
    sessao_anterior = request.session.session_key
    promover_admin_inicial(user)
    login(request, user)
    if sessao_anterior:
        Conversa.objects.filter(usuario=None, sessao=sessao_anterior).update(usuario=user, sessao="")
