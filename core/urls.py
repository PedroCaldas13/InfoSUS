"""Rotas da aplicação: API (contas, chat, documentos, painel) protegida por CSRF e páginas estáticas do front-end."""
from django.conf import settings
from django.urls import path, re_path
from django.views.static import serve
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from accounts import views as contas
from chat import views as chat
from dashboard.views import indicadores
from knowledge.views import documento, documentos

@ensure_csrf_cookie
def pagina(request, arquivo="index.html"):
    """Serve uma página, CSS, JS ou imagem do front-end e garante o cookie de CSRF.

    Cache-Control: no-cache faz o navegador conferir com o servidor a cada visita (304 se nada
    mudou). Sem isso ele guardava o JS por conta própria e, depois de uma atualização, rodava o
    script velho contra a API nova.
    """
    resposta = serve(request, arquivo, document_root=settings.BASE_DIR / "front-end")
    resposta["Cache-Control"] = "no-cache"
    return resposta

def protegida(view):
    """Envolve a view com a verificação de CSRF."""
    @csrf_protect
    def endpoint(request, *args, **kwargs):
        """Repassa a requisição à view original, já com o CSRF verificado."""
        return view(request, *args, **kwargs)
    return endpoint

urlpatterns = [
    path("api/chat/perguntar", protegida(chat.perguntar)),
    path("api/chat/feedback", protegida(chat.feedback)),
    path("api/chat/conversas", protegida(chat.historico)),
    path("api/chat/conversas/<uuid:id>", protegida(chat.historico)),
    path("api/contas/entrar", protegida(contas.entrar)),
    path("api/contas/cadastrar", protegida(contas.cadastrar)),
    path("api/contas/sair", protegida(contas.sair)),
    path("api/contas/eu", contas.eu),
    path("api/contas/conta", protegida(contas.conta)),
    path("api/contas/recuperar", protegida(contas.recuperar)),
    path("api/contas/redefinir", protegida(contas.redefinir)),
    path("api/contas/usuarios", contas.usuarios),
    path("api/contas/usuarios/<int:id>", protegida(contas.usuario)),
    path("api/painel/indicadores", indicadores),
    path("api/documentos", documentos),
    path("api/documentos/<uuid:id>", protegida(documento)),
    path("", pagina),
    re_path(r"^(?P<arquivo>(?:admin/)?[\w-]+\.html|(?:css|js|img)/[\w.-]+)$", pagina),
]
