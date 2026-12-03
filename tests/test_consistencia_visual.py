"""RNF006: as telas mantêm consistência visual (mesmos estilos e componentes em todas as páginas)."""
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

FRONT = Path(__file__).resolve().parent.parent / "front-end"
PAGINAS = sorted(FRONT.rglob("*.html"))


class _Pagina(HTMLParser):
    """Coleta o que importa para a consistência visual de uma página."""

    def __init__(self):
        super().__init__()
        self.lang = None
        self.viewport = False
        self.estilos = []       # <link rel="stylesheet" href=...>
        self.scripts = []       # <script src=...>
        self.blocos_style = 0   # <style>...</style> embutido

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        elif tag == "link" and a.get("rel") == "stylesheet":
            self.estilos.append(a.get("href", ""))
        elif tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
        elif tag == "style":
            self.blocos_style += 1


def _ler(caminho):
    pagina = _Pagina()
    pagina.feed(caminho.read_text(encoding="utf-8"))
    return pagina


def _locais(hrefs):
    return [h for h in hrefs if not h.startswith(("http://", "https://", "//"))]


def _nome(caminho):
    return caminho.relative_to(FRONT).as_posix()


def test_front_end_tem_as_paginas_esperadas():
    nomes = {_nome(p) for p in PAGINAS}
    assert {"index.html", "chat.html", "conversas.html", "entrar.html", "cadastrar.html",
            "recuperar.html", "redefinir.html", "admin/dashboard.html",
            "admin/documentos.html"} <= nomes


@pytest.mark.parametrize("caminho", PAGINAS, ids=_nome)
def test_pagina_usa_a_folha_de_estilo_unica(caminho):
    pagina = _ler(caminho)
    locais = _locais(pagina.estilos)
    assert len(locais) == 1, f"{_nome(caminho)}: esperada 1 folha de estilo local, achei {locais}"
    destino = (caminho.parent / locais[0]).resolve()
    assert destino == (FRONT / "css" / "estilo.css").resolve(), f"{_nome(caminho)} usa {locais[0]}"
    assert destino.is_file()


@pytest.mark.parametrize("caminho", PAGINAS, ids=_nome)
def test_pagina_nao_embute_estilo_proprio(caminho):
    assert _ler(caminho).blocos_style == 0, f"{_nome(caminho)} tem <style> embutido; use css/estilo.css"


@pytest.mark.parametrize("caminho", PAGINAS, ids=_nome)
def test_pagina_segue_o_mesmo_padrao_de_documento(caminho):
    pagina = _ler(caminho)
    assert pagina.lang == "pt-BR", f"{_nome(caminho)}: lang deve ser pt-BR"
    assert pagina.viewport, f"{_nome(caminho)}: falta meta viewport (interface responsiva)"


@pytest.mark.parametrize("caminho", PAGINAS, ids=_nome)
def test_pagina_usa_a_mesma_fonte_e_a_camada_de_api(caminho):
    pagina = _ler(caminho)
    assert any("fonts.googleapis.com" in h and "Inter" in h for h in pagina.estilos), \
        f"{_nome(caminho)}: falta a fonte Inter usada em todas as telas"
    assert any(s.endswith("js/api.js") for s in pagina.scripts), \
        f"{_nome(caminho)}: deve usar js/api.js (ADR08)"
    for src in _locais(pagina.scripts):
        assert (caminho.parent / src).resolve().is_file(), f"{_nome(caminho)}: {src} não existe"


def test_verificacao_detecta_pagina_fora_do_padrao(tmp_path):
    ruim = tmp_path / "ruim.html"
    ruim.write_text('<html><head><style>a{}</style><link rel="stylesheet" href="outro.css">'
                    "</head></html>", encoding="utf-8")
    pagina = _ler(ruim)
    assert pagina.blocos_style == 1
    assert _locais(pagina.estilos) == ["outro.css"]
    assert pagina.lang is None and not pagina.viewport


@pytest.mark.parametrize("caminho", PAGINAS, ids=_nome)
def test_pagina_carrega_o_tema_antes_de_desenhar(caminho):
    """Tema claro/escuro: js/tema.js no <head>, antes da folha de estilo, para não piscar."""
    html = caminho.read_text(encoding="utf-8")
    cabeca = html[:html.index("</head>")]
    assert "js/tema.js" in cabeca, f"{_nome(caminho)}: falta js/tema.js no <head>"
    assert cabeca.index("js/tema.js") < cabeca.index('rel="stylesheet" href'), _nome(caminho)
    assert "data-alternar-tema" in html or "data-tema-opcao" in html, f"{_nome(caminho)}: falta o botão de tema"


def test_f28_area_de_tabela_segura_textos_de_leitor_de_tela():
    """F28: no celular a tabela rola dentro da própria área, sem rolagem horizontal na página.

    Os textos só para leitor de tela (.sr) são absolutos; se a .tabela-area não for posicionada,
    eles escapam da rolagem e alargam a página inteira (visto a 375px em Documentos e Usuários).
    """
    css = (FRONT / "css" / "estilo.css").read_text(encoding="utf-8")
    regras = " ".join(re.findall(r"\.tabela-area\s*\{([^}]*)\}", css))
    assert re.search(r"overflow(-x)?\s*:\s*auto", regras), "a .tabela-area precisa rolar sozinha"
    assert re.search(r"position\s*:\s*relative", regras), "a .tabela-area precisa ser posicionada"
