import unicodedata

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from accounts.dominio import dominio_recebe_email
from chat.models import Conversa
from chat.services.limitador import LimitadorDeRequisicoes, chaves_cliente

# Pedidos de recuperação de senha por sessão: evita usar o formulário para
# disparar e-mails em massa.
LIMITE_RECUPERACAO, JANELA_RECUPERACAO_S = 3, 15 * 60


def _contem_emoji_ou_controle(texto: str) -> bool:
    """True se houver caracteres de controle/nulos, seletores de variação ou emojis."""
    for ch in texto:
        cat = unicodedata.category(ch)
        if ord(ch) < 32 or cat.startswith("C") or cat == "So":
            return True
    return False


def _validar_nome_pessoa(valor: str) -> str:
    limpo = " ".join(valor.split())
    permitidos = {" ", "-", "'", "’", "."}
    if len(limpo) < 2 or _contem_emoji_ou_controle(limpo):
        raise serializers.ValidationError("Informe um nome válido (apenas letras, sem emojis ou símbolos especiais).")
    letras = 0
    for ch in limpo:
        cat = unicodedata.category(ch)
        if cat.startswith("L"):
            letras += 1
        elif ch not in permitidos:
            raise serializers.ValidationError("Informe um nome válido (apenas letras, sem emojis ou símbolos especiais).")
    if letras < 2:
        raise serializers.ValidationError("Informe um nome válido (pelo menos 2 letras).")
    return limpo


def _validar_senha_sem_emoji(valor: str) -> str:
    if _contem_emoji_ou_controle(valor):
        raise serializers.ValidationError("A senha não pode conter emojis ou caracteres inválidos.")
    return valor


class Cadastro(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    nome = serializers.CharField(max_length=150)
    senha = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate_email(self, valor):
        if _contem_emoji_ou_controle(valor):
            raise serializers.ValidationError("O e-mail não pode conter emojis ou caracteres inválidos.")
        if not dominio_recebe_email(valor.rsplit("@", 1)[-1]):
            raise serializers.ValidationError("Este domínio de e-mail não existe. Confira o endereço digitado.")
        return valor

    def validate_nome(self, valor):
        return _validar_nome_pessoa(valor)

    def validate_senha(self, valor):
        return _validar_senha_sem_emoji(valor)


class Login(serializers.Serializer):
    login = serializers.CharField(max_length=150)
    senha = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate_login(self, valor):
        if _contem_emoji_ou_controle(valor):
            raise serializers.ValidationError("E-mail ou usuário não pode conter emojis ou caracteres inválidos.")
        return valor

    def validate_senha(self, valor):
        return _validar_senha_sem_emoji(valor)


class PedidoDeRecuperacao(serializers.Serializer):
    email = serializers.EmailField(max_length=150)


class NovaSenha(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    senha = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate_senha(self, valor):
        return _validar_senha_sem_emoji(valor)


def perfil(user):
    return {"nome": user.first_name or user.username, "email": user.email, "admin": user.is_staff}


def entrar_na_conta(request, user):
    """Faz o login e leva para a conta as conversas que a pessoa teve como
    visitante nesta sessão (o Django troca a chave da sessão no login)."""
    sessao_anterior = request.session.session_key
    login(request, user)
    if sessao_anterior:
        Conversa.objects.filter(usuario=None, sessao=sessao_anterior).update(usuario=user, sessao="")


@api_view(["POST"])
def cadastrar(request):
    entrada = Cadastro(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    email = dados["email"].casefold()
    try:
        with transaction.atomic():
            user = get_user_model().objects.create_user(email, email, dados["senha"], first_name=dados["nome"])
    except IntegrityError:
        return Response({"erro": "E-mail já cadastrado."}, status=409)
    entrar_na_conta(request, user)
    return Response(perfil(user), status=201)


@api_view(["POST"])
def entrar(request):
    entrada = Login(data=request.data)
    entrada.is_valid(raise_exception=True)
    nome = entrada.validated_data["login"]
    senha = entrada.validated_data["senha"]
    user = None
    # Aceita e-mail ou nome de usuário, sem diferenciar maiúsculas: contas
    # criadas por `createsuperuser` podem ter o e-mail fora do username.
    modelo = get_user_model()
    candidato = modelo.objects.filter(username__iexact=nome).first() or modelo.objects.filter(email__iexact=nome).first()
    if candidato is not None:
        user = authenticate(request, username=candidato.get_username(), password=senha)
    if user is None:
        return Response({"erro": "Credenciais inválidas."}, status=401)
    entrar_na_conta(request, user)
    return Response(perfil(user))


@api_view(["POST"])
def sair(request):
    logout(request)
    return Response({"ok": True})


@api_view(["GET"])
def eu(request):
    """Quem está logado nesta sessão (o front usa para não confiar só no navegador)."""
    if not request.user.is_authenticated:
        return Response({"erro": "Não autenticado."}, status=401)
    return Response(perfil(request.user))


@api_view(["POST"])
def recuperar(request):
    """Envia por e-mail o link para criar uma senha nova. A resposta é a mesma
    para e-mail cadastrado ou não, para não revelar quem tem conta."""
    entrada = PedidoDeRecuperacao(data=request.data)
    entrada.is_valid(raise_exception=True)
    if not request.session.session_key:
        request.session.create()
    espera = LimitadorDeRequisicoes(
        cache, LIMITE_RECUPERACAO, JANELA_RECUPERACAO_S, JANELA_RECUPERACAO_S
    ).verificar_chaves(chaves_cliente(request, "recuperar"))
    if espera:
        return Response({"esperar_s": espera}, status=429)

    email = entrada.validated_data["email"].casefold()
    user = get_user_model().objects.filter(username=email, is_active=True).first()
    if user is not None:
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        link = request.build_absolute_uri(f"/redefinir.html?uid={uid}&token={token}")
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
    return Response({"ok": True})


@api_view(["POST"])
def redefinir(request):
    entrada = NovaSenha(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    try:
        pk = force_str(urlsafe_base64_decode(dados["uid"]))
        user = get_user_model().objects.get(pk=pk, is_active=True)
    except (ValueError, TypeError, OverflowError, get_user_model().DoesNotExist):
        user = None
    if user is None or not default_token_generator.check_token(user, dados["token"]):
        return Response({"erro": "Link inválido ou expirado. Peça um novo."}, status=400)
    user.set_password(dados["senha"])
    user.save(update_fields=["password"])  # muda o hash: o mesmo link não serve de novo
    return Response({"ok": True})
