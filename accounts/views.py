"""Camada HTTP das contas: lê a requisição, chama os serviços e monta a resposta."""
import hashlib

from django.contrib.auth import get_user_model, logout
from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from accounts.serializers import AlteracaoDaConta, Cadastro, Login, NovaSenha, PedidoDeRecuperacao, PerfilDeAcesso
from accounts.services import administradores, contas, recuperacao
from chat.services.limitador import LimitadorDeRequisicoes, chaves_cliente

# Pedidos de recuperação de senha por sessão: evita usar o formulário para
# disparar e-mails em massa.
LIMITE_RECUPERACAO, JANELA_RECUPERACAO_S = 3, 15 * 60
# Força bruta (relatório F7): 5 tentativas de login a cada 5 min por cliente e por e-mail;
# 5 contas novas por hora por cliente.
LIMITE_LOGIN, JANELA_LOGIN_S = 5, 5 * 60
LIMITE_CADASTRO, JANELA_CADASTRO_S = 5, 60 * 60


def _espera(request, prefixo: str, limite: int, janela_s: int, extras=()) -> int:
    """Segundos que o cliente ainda precisa esperar (0 = pode seguir) para esta ação."""
    if not request.session.session_key:
        request.session.create()
    return LimitadorDeRequisicoes(cache, limite, janela_s, janela_s).verificar_chaves(
        [*chaves_cliente(request, prefixo), *extras])


@api_view(["POST"])
def cadastrar(request):
    """Cria a conta e já inicia a sessão (201). E-mail repetido devolve 409."""
    entrada = Cadastro(data=request.data)
    entrada.is_valid(raise_exception=True)
    dados = entrada.validated_data
    # conta só os cadastros válidos: quem erra o formulário não gasta o limite
    espera = _espera(request, "cadastro", LIMITE_CADASTRO, JANELA_CADASTRO_S)
    if espera:
        return Response({"esperar_s": espera, "erro": "Muitas contas criadas daqui. Tente mais tarde."}, status=429)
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
    login = hashlib.sha256(entrada.validated_data["login"].strip().casefold().encode()).hexdigest()[:32]
    espera = _espera(request, "entrar", LIMITE_LOGIN, JANELA_LOGIN_S, [f"entrar:login:{login}"])
    if espera:
        return Response({"esperar_s": espera,
                         "erro": f"Muitas tentativas. Tente de novo em {espera} segundos."}, status=429)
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


@api_view(["GET", "PATCH"])
def conta(request):
    """Configurações: GET mostra o básico da conta; PATCH troca o nome. Visitante recebe 401."""
    if not request.user.is_authenticated:
        return Response({"erro": "Não autenticado."}, status=401)
    if request.method == "PATCH":
        entrada = AlteracaoDaConta(data=request.data)
        entrada.is_valid(raise_exception=True)
        contas.alterar_nome(request.user, entrada.validated_data["nome"])
    return Response(contas.detalhes_da_conta(request.user))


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


@api_view(["GET"])
@permission_classes([IsAdminUser])
def usuarios(request):
    """Lista as contas para a tela Usuários do painel. Só administradores."""
    return Response(administradores.listar_usuarios(request.user))


@api_view(["PATCH"])
@permission_classes([IsAdminUser])
def usuario(request, id):
    """Promove ou remove o acesso de administrador ({"admin": true|false}).
    404 conta inexistente; 409 regra impede (o próprio acesso ou admin fixo)."""
    entrada = PerfilDeAcesso(data=request.data)
    entrada.is_valid(raise_exception=True)
    try:
        alvo = administradores.definir_admin(id, entrada.validated_data["admin"], request.user)
    except get_user_model().DoesNotExist:
        return Response({"erro": "Conta não encontrada."}, status=404)
    except administradores.AlteracaoNegada as erro:
        return Response({"erro": str(erro)}, status=409)
    return Response(administradores.resumo(alvo, request.user))
