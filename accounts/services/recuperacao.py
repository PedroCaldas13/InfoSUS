"""Recuperação de senha: gera o link, envia o e-mail e troca a senha."""
from typing import Callable

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode


def enviar_link_de_recuperacao(email: str, montar_url: Callable[[str], str]) -> None:
    """Se o e-mail tiver conta ativa, envia o link; senão não faz nada (quem
    chama responde igual nos dois casos, para não revelar quem tem conta).
    `montar_url` recebe o caminho relativo e devolve a URL completa."""
    email = email.casefold()
    user = get_user_model().objects.filter(username=email, is_active=True).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = montar_url(f"/redefinir.html?uid={uid}&token={token}")
    minutos = settings.PASSWORD_RESET_TIMEOUT // 60
    send_mail(
        "InfoSUS: criar uma senha nova",
        f"Olá, {user.first_name or user.username}.\n\n"
        f"Para criar uma senha nova no InfoSUS, abra o link abaixo (vale por {minutos} minutos):\n"
        f"{link}\n\nSe você não pediu isso, ignore esta mensagem; sua senha continua a mesma.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )
    if settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
        # no terminal o corpo do e-mail sai codificado (quoted-printable) e o
        # link copiado de lá não funciona; mostra o link limpo para testar
        print(f"[InfoSUS] link de recuperação de {email}: {link}", flush=True)


def redefinir_senha(uid: str, token: str, senha: str) -> bool:
    """True se o link era válido e a senha foi trocada."""
    modelo = get_user_model()
    try:
        user = modelo.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (ValueError, TypeError, OverflowError, modelo.DoesNotExist):
        return False
    if not default_token_generator.check_token(user, token):
        return False
    user.set_password(senha)
    user.save(update_fields=["password"])  # muda o hash: o mesmo link não serve de novo
    return True
