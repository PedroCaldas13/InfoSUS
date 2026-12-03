"""Camada HTTP das contas: lê a requisição, chama os serviços e monta a resposta."""
from django.contrib.auth import logout
from django.core.cache import cache
from rest_framework.decorators import api_view
from rest_framework.response import Response

from accounts.serializers import Cadastro, Login, NovaSenha, PedidoDeRecuperacao
from accounts.services import contas, recuperacao
from chat.services.limitador import LimitadorDeRequisicoes, chaves_cliente

# Pedidos de recuperação de senha por sessão: evita usar o formulário para
# disparar e-mails em massa.
LIMITE_RECUPERACAO, JANELA_RECUPERACAO_S = 3, 15 * 60


@api_view(["POST"])
def cadastrar(request):
    """Cria a conta e já inicia a sessão (201). E-mail repetido devolve 409."""
    entrada = Cadastro(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    try:
        user = contas.criar_usuario(dados["email"], dados["nome"], dados["senha"])
    except contas.EmailJaCadastrado:
        return Response({"erro": "E-mail já cadastrado."}, status=409)
    contas.entrar_na_conta(request, user)
    return Response(contas.perfil(user), status=201)


@api_view(["POST"])
def entrar(request):
    """Autentica por e-mail ou usuário e senha. Credenciais erradas devolvem 401."""
    entrada = Login(data=request.data)
    entrada.is_valid(raise_exception=True)
    user = contas.autenticar(request, entrada.validated_data["login"], entrada.validated_data["senha"])
    if user is None:
        return Response({"erro": "Credenciais inválidas."}, status=401)
    contas.entrar_na_conta(request, user)
    return Response(contas.perfil(user))


@api_view(["POST"])
def sair(request):
    """Encerra a sessão do usuário."""
    logout(request)
    return Response({"ok": True})


@api_view(["GET"])
def eu(request):
    """Quem está logado nesta sessão (o front usa para não confiar só no navegador)."""
    if not request.user.is_authenticated:
        return Response({"erro": "Não autenticado."}, status=401)
    return Response(contas.perfil(request.user))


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
    recuperacao.enviar_link_de_recuperacao(entrada.validated_data["email"], request.build_absolute_uri)
    return Response({"ok": True})


@api_view(["POST"])
def redefinir(request):
    """Troca a senha a partir do link de recuperação. Link inválido ou expirado devolve 400."""
    entrada = NovaSenha(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    if not recuperacao.redefinir_senha(dados["uid"], dados["token"], dados["senha"]):
        return Response({"erro": "Link inválido ou expirado. Peça um novo."}, status=400)
    return Response({"ok": True})
