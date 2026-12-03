"""Configurações do Django, lidas do ambiente (.env): chave secreta, banco da aplicação (SQLite ou
Postgres), REST framework, validade do link de nova senha e remetente dos e-mails.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ROOT_URLCONF = "core.urls"
INSTALLED_APPS = ["django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions", "rest_framework", "chat"]
MIDDLEWARE = ["django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "infosus-local.sqlite3"}}
if os.getenv("INFOSUS_APP_DB"):
    DATABASES["default"] = {"ENGINE": "django.db.backends.postgresql", "NAME": os.environ["INFOSUS_APP_DB"],
                            "USER": os.environ["INFOSUS_APP_USER"], "PASSWORD": os.environ["INFOSUS_APP_PASSWORD"],
                            "HOST": os.getenv("INFOSUS_APP_HOST", "localhost"), "PORT": os.getenv("INFOSUS_APP_PORT", "5432")}
REST_FRAMEWORK = {"DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]}
USE_TZ = True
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
