"""Verificação de que o domínio de um e-mail existe e recebe mensagens."""
import logging

from django.conf import settings

try:
    import dns.exception
    import dns.resolver
except ImportError:  # dnspython é opcional: sem ele a checagem é pulada
    dns = None

log = logging.getLogger(__name__)


def dominio_recebe_email(dominio: str) -> bool:
    """True se o domínio tem registro MX (ou, na falta dele, A/AAAA).

    Domínios inventados ("kdfakjfdkjas.com") não existem no DNS e são
    recusados. Falha de rede ou timeout NÃO recusa o cadastro: não dá para
    culpar a pessoa por uma indisponibilidade do DNS.
    """
    if dns is None or not getattr(settings, "INFOSUS_VALIDAR_DOMINIO_EMAIL", True):
        return True
    dominio = dominio.strip().rstrip(".")
    for tipo in ("MX", "A", "AAAA"):
        try:
            dns.resolver.resolve(dominio, tipo, lifetime=3.0)
            return True
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers):
            continue
        except dns.resolver.LifetimeTimeout:
            return True
        except dns.exception.DNSException as erro:
            log.warning("DNS indisponível ao validar e-mail: %s", type(erro).__name__)
            return True
    return False
