"""Quem administra o InfoSUS: primeiros administradores pelo .env e promoção pelo painel.

Regras:
- Um e-mail de INFOSUS_ADMINS_INICIAIS vira administrador ao entrar ou se cadastrar.
  Esse acesso é fixo: removê-lo pelo painel não adiantaria, pois voltaria no próximo login.
- Um administrador promove ou rebaixa outras contas na tela Usuários.
- Ninguém remove o próprio acesso (o painel nunca fica sem quem o estava usando).
"""
from django.conf import settings
from django.contrib.auth import get_user_model


class AlteracaoNegada(Exception):
    """A mudança de perfil não é permitida; a mensagem pode ser mostrada no painel."""


def admin_fixo(user) -> bool:
    """True se o acesso de administrador vem do .env ou do createsuperuser."""
    return user.is_superuser or (user.email or "").casefold() in settings.INFOSUS_ADMINS_INICIAIS


def promover_admin_inicial(user) -> None:
    """Dá acesso de administrador a quem está em INFOSUS_ADMINS_INICIAIS."""
    if not user.is_staff and (user.email or "").casefold() in settings.INFOSUS_ADMINS_INICIAIS:
        user.is_staff = True
        user.save(update_fields=["is_staff"])


def _data(valor):
    """Data e hora em ISO 8601, ou None quando a pessoa nunca entrou."""
    return valor.isoformat() if valor else None


def resumo(user, quem_pergunta) -> dict:
    """Uma linha da tabela de usuários do painel (sem senha nem dados de conversa)."""
    return {
        "id": user.pk,
        "nome": user.first_name or user.username,
        "email": user.email,
        "admin": user.is_staff,
        "fixo": admin_fixo(user),
        "voce": user.pk == quem_pergunta.pk,
        "cadastro": _data(user.date_joined),
        "ultimo_acesso": _data(user.last_login),
    }


def listar_usuarios(quem_pergunta) -> list[dict]:
    """Administradores primeiro, depois as demais contas ativas por nome."""
    contas = get_user_model().objects.filter(is_active=True).order_by("-is_staff", "first_name", "email")
    return [resumo(user, quem_pergunta) for user in contas]


def definir_admin(id_alvo: int, admin: bool, quem_pede):
    """Promove (admin=True) ou rebaixa (admin=False) a conta `id_alvo`.
    Levanta DoesNotExist se a conta não existir e AlteracaoNegada se a regra impedir."""
    alvo = get_user_model().objects.get(pk=id_alvo, is_active=True)
    if not admin:
        if alvo.pk == quem_pede.pk:
            raise AlteracaoNegada("Você não pode remover o seu próprio acesso de administrador.")
        if admin_fixo(alvo):
            raise AlteracaoNegada(
                "Este administrador é fixo (definido no .env ou criado no terminal) e não pode ser removido pelo painel."
            )
    if alvo.is_staff != admin:
        alvo.is_staff = admin
        alvo.save(update_fields=["is_staff"])
    return alvo
