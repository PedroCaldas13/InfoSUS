from django.contrib.auth import authenticate, login, logout, get_user_model
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

class Cadastro(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    nome = serializers.CharField(max_length=150)
    senha = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

def perfil(user):
    return {"nome": user.first_name or user.username, "email": user.email, "admin": user.is_staff}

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
    login(request, user)
    return Response(perfil(user), status=201)

@api_view(["POST"])
def entrar(request):
    nome = request.data.get("login")
    senha = request.data.get("senha")
    user = authenticate(request, username=nome.strip().casefold(), password=senha) if isinstance(nome,str) and isinstance(senha,str) else None
    if user is None:
        return Response({"erro": "Credenciais inválidas."}, status=401)
    login(request, user)
    return Response(perfil(user))

@api_view(["POST"])
def sair(request):
    logout(request)
    return Response({"ok": True})
