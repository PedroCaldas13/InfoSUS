"""Contas: cadastro, login, histórico do visitante que passa para a conta e
recuperação de senha. Usa o Django com um banco SQLite em memória; o CI sem
Django pula este arquivo."""
import os
import re

import pytest

pytest.importorskip("django")
pytest.importorskip("rest_framework")

os.environ.setdefault("DJANGO_SECRET_KEY", "chave-so-para-testes")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
os.environ.pop("INFOSUS_APP_DB", None)

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.core import mail  # noqa: E402
from django.core.cache import cache  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment, teardown_test_environment  # noqa: E402

from chat.models import Conversa  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def banco():
    """Banco SQLite de teste e e-mail em mail.outbox. Outro arquivo de testes (test_api.py) pode já
    ter preparado o ambiente na mesma execução do pytest; nesse caso, reaproveita e não desfaz."""
    try:
        setup_test_environment()
        preparou = True
    except RuntimeError:  # já preparado por outro módulo
        preparou = False
    nome = connection.creation.create_test_db(verbosity=0)  # SQLite: em memória
    yield
    connection.creation.destroy_test_db(nome, verbosity=0)
    if preparou:
        teardown_test_environment()


@pytest.fixture(autouse=True)
def limpo():
    User.objects.all().delete()
    Conversa.objects.all().delete()
    cache.clear()
    mail.outbox = []


def cadastrar(cliente, email="ana@exemplo.com", senha="senha-boa-123"):
    return cliente.post("/api/contas/cadastrar", {"nome": "Ana", "email": email, "senha": senha},
                        content_type="application/json")


def visitante_com_conversa():
    cliente = Client()
    sessao = cliente.session
    sessao["visitou"] = True
    sessao.save()
    cliente.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key
    Conversa.objects.create(usuario=None, sessao=sessao.session_key, titulo="O que é a Atenção Básica?")
    return cliente


def test_cadastro_cria_conta_e_ja_entra():
    cliente = Client()
    resposta = cadastrar(cliente, email="Ana@Exemplo.com")
    assert resposta.status_code == 201
    assert resposta.json() == {"nome": "Ana", "email": "ana@exemplo.com", "admin": False}
    assert cliente.get("/api/contas/eu").json()["email"] == "ana@exemplo.com"


def test_cadastro_repetido_e_dados_invalidos():
    assert cadastrar(Client()).status_code == 201
    assert cadastrar(Client()).status_code == 409
    curta = cadastrar(Client(), email="bia@exemplo.com", senha="123")
    assert curta.status_code == 400 and "senha" in curta.json()


def test_eu_sem_login_e_401():
    assert Client().get("/api/contas/eu").status_code == 401


def test_conversas_do_visitante_passam_para_a_conta_no_cadastro():
    cliente = visitante_com_conversa()
    assert len(cliente.get("/api/chat/conversas").json()) == 1
    assert cadastrar(cliente).status_code == 201
    conversa = Conversa.objects.get()
    assert conversa.usuario.email == "ana@exemplo.com" and conversa.sessao == ""
    assert [c["titulo"] for c in cliente.get("/api/chat/conversas").json()] == ["O que é a Atenção Básica?"]


def test_historico_da_conta_aparece_em_outro_navegador():
    cadastrar(visitante_com_conversa())
    outro = Client()
    assert outro.get("/api/chat/conversas").json() == []  # visitante novo não vê nada
    entrar = outro.post("/api/contas/entrar", {"login": "ana@exemplo.com", "senha": "senha-boa-123"},
                        content_type="application/json")
    assert entrar.status_code == 200
    assert len(outro.get("/api/chat/conversas").json()) == 1


def test_login_leva_conversas_do_visitante_e_sair_esconde():
    cadastrar(Client())
    cliente = visitante_com_conversa()
    cliente.post("/api/contas/entrar", {"login": "ana@exemplo.com", "senha": "senha-boa-123"},
                 content_type="application/json")
    assert Conversa.objects.get().usuario is not None
    cliente.post("/api/contas/sair")
    assert cliente.get("/api/chat/conversas").json() == []


def link_do_email():
    assert len(mail.outbox) == 1
    uid, token = re.search(r"redefinir\.html\?uid=([\w-]+)&token=([\w-]+)", mail.outbox[0].body).groups()
    return uid, token


def test_recuperacao_troca_a_senha_e_o_link_nao_serve_de_novo():
    cadastrar(Client())
    cliente = Client()
    pedido = cliente.post("/api/contas/recuperar", {"email": "ANA@exemplo.com"}, content_type="application/json")
    assert pedido.json() == {"ok": True}
    uid, token = link_do_email()
    nova = {"uid": uid, "token": token, "senha": "senha-nova-456"}
    assert cliente.post("/api/contas/redefinir", nova, content_type="application/json").status_code == 200
    assert cliente.post("/api/contas/redefinir", nova, content_type="application/json").status_code == 400
    login = Client().post("/api/contas/entrar", {"login": "ana@exemplo.com", "senha": "senha-nova-456"},
                          content_type="application/json")
    assert login.status_code == 200


def test_recuperacao_nao_revela_quem_tem_conta_e_tem_limite():
    cliente = Client()
    for _ in range(3):
        resposta = cliente.post("/api/contas/recuperar", {"email": "ninguem@exemplo.com"},
                                content_type="application/json")
        assert resposta.json() == {"ok": True}
    assert mail.outbox == []
    bloqueada = cliente.post("/api/contas/recuperar", {"email": "ninguem@exemplo.com"},
                             content_type="application/json")
    assert bloqueada.status_code == 429 and bloqueada.json()["esperar_s"] > 0


def test_link_adulterado_e_recusado():
    cadastrar(Client())
    Client().post("/api/contas/recuperar", {"email": "ana@exemplo.com"}, content_type="application/json")
    uid, _ = link_do_email()
    resposta = Client().post("/api/contas/redefinir", {"uid": uid, "token": "abc-123", "senha": "senha-nova-456"},
                             content_type="application/json")
    assert resposta.status_code == 400
