"""F22: preparação para produção. Cabeçalhos de segurança, cookies seguros e HSTS em produção,
cache compartilhado configurável (o limitador vale entre processos) e IP real atrás de proxy."""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from chat.services.limitador import endereco_ip

RAIZ = Path(__file__).resolve().parents[1]


def _configuracao(**ambiente) -> dict:
    """Carrega core/settings.py num processo novo com o ambiente dado e devolve o que interessa."""
    roteiro = """
import json
from django.conf import settings
import django; django.setup()
print(json.dumps({
    "middleware": settings.MIDDLEWARE,
    "frame": settings.X_FRAME_OPTIONS,
    "nosniff": settings.SECURE_CONTENT_TYPE_NOSNIFF,
    "cookie_sessao": settings.SESSION_COOKIE_SECURE,
    "cookie_csrf": settings.CSRF_COOKIE_SECURE,
    "hsts": settings.SECURE_HSTS_SECONDS,
    "proxy_ssl": settings.SECURE_PROXY_SSL_HEADER,
    "hosts": settings.ALLOWED_HOSTS,
    "cache": settings.CACHES["default"],
}, default=str))
"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("INFOSUS_")}
    env.update({"DJANGO_SETTINGS_MODULE": "core.settings", "DJANGO_SECRET_KEY": "teste", **ambiente})
    saida = subprocess.run([sys.executable, "-c", roteiro], cwd=RAIZ, env=env,
                           capture_output=True, text=True, check=True).stdout
    return json.loads(saida.strip().splitlines()[-1])


def test_f22_middlewares_de_seguranca_e_moldura_proibida():
    c = _configuracao()
    assert c["middleware"][0] == "django.middleware.security.SecurityMiddleware"
    assert "django.middleware.clickjacking.XFrameOptionsMiddleware" in c["middleware"]
    assert c["frame"] == "DENY" and c["nosniff"] is True


def test_f22_desenvolvimento_nao_exige_https():
    c = _configuracao()
    assert c["cookie_sessao"] is False and c["cookie_csrf"] is False and c["hsts"] == 0


def test_f22_producao_liga_cookies_seguros_hsts_e_hosts():
    c = _configuracao(INFOSUS_PRODUCAO="1", INFOSUS_HOSTS="infosus.ufs.br, www.infosus.ufs.br")
    assert c["cookie_sessao"] is True and c["cookie_csrf"] is True
    assert c["hsts"] >= 60 * 60 * 24 * 30
    assert {"infosus.ufs.br", "www.infosus.ufs.br"} <= set(c["hosts"])
    assert c["proxy_ssl"] is None  # sem proxy confiável, não acredita em X-Forwarded-Proto


def test_f22_atras_de_proxy_confia_no_https_informado_por_ele():
    c = _configuracao(INFOSUS_PRODUCAO="1", INFOSUS_PROXY_CONFIAVEL="10.0.0.2")
    assert c["proxy_ssl"] == ["HTTP_X_FORWARDED_PROTO", "https"]


@pytest.mark.parametrize("valor, backend", [
    ("", "django.core.cache.backends.locmem.LocMemCache"),
    ("banco", "django.core.cache.backends.db.DatabaseCache"),
    ("redis://localhost:6379/1", "django.core.cache.backends.redis.RedisCache"),
])
def test_f22_cache_do_limitador_configuravel(valor, backend):
    """Com vários processos (gunicorn), o limitador só vale para todos com cache compartilhado."""
    assert _configuracao(INFOSUS_CACHE=valor)["cache"]["BACKEND"] == backend


def test_f22_cache_invalido_falha_ao_subir():
    with pytest.raises(subprocess.CalledProcessError):
        _configuracao(INFOSUS_CACHE="memcached-talvez")


def _pedido(remoto, encaminhado=None):
    meta = {"REMOTE_ADDR": remoto}
    if encaminhado:
        meta["HTTP_X_FORWARDED_FOR"] = encaminhado
    return SimpleNamespace(META=meta)


def test_f22_sem_proxy_configurado_ignora_x_forwarded_for(monkeypatch):
    """Qualquer um pode mandar X-Forwarded-For: sem proxy configurado, vale a conexão."""
    monkeypatch.delenv("INFOSUS_PROXY_CONFIAVEL", raising=False)
    assert endereco_ip(_pedido("203.0.113.5", "1.2.3.4")) == "203.0.113.5"


def test_f22_com_proxy_confiavel_le_o_ip_real(monkeypatch):
    monkeypatch.setenv("INFOSUS_PROXY_CONFIAVEL", "10.0.0.2")
    assert endereco_ip(_pedido("10.0.0.2", "198.51.100.7")) == "198.51.100.7"
    # o cliente pode forjar o começo da lista; vale o último IP antes do proxy
    assert endereco_ip(_pedido("10.0.0.2", "1.2.3.4, 198.51.100.7")) == "198.51.100.7"
    # proxies encadeados (todos confiáveis) são pulados
    monkeypatch.setenv("INFOSUS_PROXY_CONFIAVEL", "10.0.0.2, 10.0.0.3")
    assert endereco_ip(_pedido("10.0.0.2", "198.51.100.7, 10.0.0.3")) == "198.51.100.7"


def test_f22_conexao_que_nao_vem_do_proxy_nao_pode_escolher_o_ip(monkeypatch):
    monkeypatch.setenv("INFOSUS_PROXY_CONFIAVEL", "10.0.0.2")
    assert endereco_ip(_pedido("203.0.113.5", "1.2.3.4")) == "203.0.113.5"


def test_f22_cabecalho_do_proxy_vazio_ou_lixo_usa_a_conexao(monkeypatch):
    monkeypatch.setenv("INFOSUS_PROXY_CONFIAVEL", "10.0.0.2")
    assert endereco_ip(_pedido("10.0.0.2", "")) == "10.0.0.2"
    assert endereco_ip(_pedido("10.0.0.2", "não-é-ip")) == "10.0.0.2"
