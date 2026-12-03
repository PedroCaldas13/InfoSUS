"""Configurações do Django, lidas do ambiente (.env): chave secreta, banco da aplicação (SQLite ou
Postgres), REST framework, validade do link de nova senha e remetente dos e-mails.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
# Endereços aceitos: os locais e, no servidor, os de INFOSUS_HOSTS (separados por vírgula).
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]",
                 *(h.strip() for h in os.getenv("INFOSUS_HOSTS", "").split(",") if h.strip())]
ROOT_URLCONF = "core.urls"
INSTALLED_APPS = ["django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions", "rest_framework", "chat"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",  # nosniff, Referrer-Policy, HSTS (F22)
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",  # o site não abre dentro de <iframe>
]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "infosus-local.sqlite3"}}
if os.getenv("INFOSUS_APP_DB"):
    DATABASES["default"] = {"ENGINE": "django.db.backends.postgresql", "NAME": os.environ["INFOSUS_APP_DB"],
                            "USER": os.environ["INFOSUS_APP_USER"], "PASSWORD": os.environ["INFOSUS_APP_PASSWORD"],
                            "HOST": os.getenv("INFOSUS_APP_HOST", "localhost"), "PORT": os.getenv("INFOSUS_APP_PORT", "5432")}
REST_FRAMEWORK = {"DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]}
USE_TZ = True
# Mensagens do Django e do REST framework em português (relatórios F8 e F18).
LANGUAGE_CODE = "pt-br"
USE_I18N = True

# Senha forte no cadastro e na redefinição (relatório F8).
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
     "OPTIONS": {"user_attributes": ("username", "email", "first_name")}},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Primeiros administradores (e-mails separados por vírgula). Quem entra ou se
# cadastra com um desses e-mails vira administrador; os demais são promovidos
# pela tela Usuários do painel, sem terminal.
INFOSUS_ADMINS_INICIAIS = frozenset(
    email.strip().casefold() for email in os.getenv("INFOSUS_ADMINS_INICIAIS", "").split(",") if email.strip()
)

# E-mail (recuperação de senha). Sem INFOSUS_EMAIL_HOST, o e-mail é impresso no
# terminal do runserver, o que basta para desenvolvimento e testes.
PASSWORD_RESET_TIMEOUT = 60 * 60  # o link de nova senha vale 1 hora
DEFAULT_FROM_EMAIL = os.getenv("INFOSUS_EMAIL_REMETENTE", "InfoSUS <nao-responda@infosus.local>")
if os.getenv("INFOSUS_EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["INFOSUS_EMAIL_HOST"]
    EMAIL_PORT = int(os.getenv("INFOSUS_EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.getenv("INFOSUS_EMAIL_USUARIO", "")
    EMAIL_HOST_PASSWORD = os.getenv("INFOSUS_EMAIL_SENHA", "")
    EMAIL_USE_TLS = True
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Originais dos documentos enviados pelo painel (PDF/HTML como chegaram, ainda com dados
# pessoais): ficam só no servidor, fora do Git e fora do que o site serve.
INFOSUS_PASTA_ENVIADOS = Path(os.getenv("INFOSUS_PASTA_ENVIADOS") or BASE_DIR / "dados" / "enviados")

# Indexação dos envios do painel: em segundo plano por padrão (relatório F10). Com 1, roda dentro
# da própria requisição (testes e depuração).
INFOSUS_INGESTAO_SINCRONA = os.getenv("INFOSUS_INGESTAO_SINCRONA", "").strip() in ("1", "true", "sim")

# ---------- Produção (relatório F22) ----------
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Proxy reverso (nginx, Caddy...) na frente do Django: IPs separados por vírgula. Só das conexões
# que vêm dele o X-Forwarded-For (IP real do cidadão, usado pelo limitador) e o X-Forwarded-Proto
# (se a conexão original foi HTTPS) são aceitos; de qualquer outra origem, são ignorados.
INFOSUS_PROXY_CONFIAVEL = [ip.strip() for ip in os.getenv("INFOSUS_PROXY_CONFIAVEL", "").split(",") if ip.strip()]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if INFOSUS_PROXY_CONFIAVEL else None

# INFOSUS_PRODUCAO=1: o site roda em HTTPS. Cookies de sessão e CSRF só trafegam cifrados e o
# navegador passa a exigir HTTPS (HSTS). Em desenvolvimento (http://localhost) fica desligado.
INFOSUS_PRODUCAO = os.getenv("INFOSUS_PRODUCAO", "").strip() in ("1", "true", "sim")
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = INFOSUS_PRODUCAO
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30 if INFOSUS_PRODUCAO else 0  # 30 dias; aumente depois de estável

# Cache do limitador de mensagens e de login. Em memória (padrão) cada processo conta sozinho;
# com vários processos (gunicorn -w 4), use "banco" (rode python manage.py createcachetable) ou
# o endereço de um Redis (redis://host:6379/1, requer o pacote redis).
_cache = os.getenv("INFOSUS_CACHE", "").strip()
if not _cache:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
elif _cache == "banco":
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "infosus_cache"}}
elif _cache.startswith(("redis://", "rediss://")):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": _cache}}
else:
    raise ValueError('INFOSUS_CACHE deve ser vazio, "banco" ou um endereço redis://')
