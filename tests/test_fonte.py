"""RF003 / RN04: linha "Fonte: [Título - Link]" ao fim de toda resposta informativa."""
import shutil
import subprocess
from pathlib import Path

import pytest

from chat.services.fonte import com_rodape_de_fonte, linha_de_fonte

A = {"titulo": "Portaria 9.262/2025", "url": "https://www.gov.br/p9262", "numeros": [1]}
B = {"titulo": "Carta dos Direitos", "url": "", "numeros": [2]}
RAIZ = Path(__file__).resolve().parents[1]


def test_linha_de_fonte_com_e_sem_link():
    assert linha_de_fonte(A) == "Fonte: Portaria 9.262/2025 - https://www.gov.br/p9262"
    assert linha_de_fonte(B) == "Fonte: Carta dos Direitos"


def test_resposta_termina_com_uma_linha_por_documento():
    texto = com_rodape_de_fonte("O TFD cobre o deslocamento [1].", [A, B])
    assert texto == ("O TFD cobre o deslocamento [1].\n\n"
                     "Fonte: Portaria 9.262/2025 - https://www.gov.br/p9262\nFonte: Carta dos Direitos")


def test_sem_fontes_o_texto_nao_muda():
    assert com_rodape_de_fonte("Não encontrei.", []) == "Não encontrei."


def test_rodape_escrito_pelo_modelo_e_trocado_pelo_do_sistema():
    texto = com_rodape_de_fonte("Resposta [1].\n\nFonte: algo inventado pelo modelo\nReferências: nada", [A])
    assert texto.count("Fonte:") == 1 and "inventado" not in texto and "nada" not in texto
    assert texto.endswith("Fonte: Portaria 9.262/2025 - https://www.gov.br/p9262")


@pytest.mark.skipif(shutil.which("node") is None, reason="Node não instalado")
def test_front_monta_o_html_da_fonte_com_link_e_sem_injecao():
    roteiro = """
    const f = require(process.argv[1]);
    const fontes = [{titulo: "Lei <b>8.080</b>", url: "https://x.gov.br/a?b=1&c=2"}, {titulo: "Sem link", url: "javascript:alert(1)"}];
    console.log(JSON.stringify({
      html: f.respostaEmHtml("Texto [1].", fontes),
      igual: f.comRodape("a\\n\\nFonte: Lei - https://x.br", fontes) === "a\\n\\nFonte: Lei - https://x.br",
    }));
    """
    saida = subprocess.run(["node", "-e", roteiro, str(RAIZ / "front-end" / "js" / "fonte.js")],
                           capture_output=True, text=True, check=True).stdout
    import json
    dados = json.loads(saida)
    assert dados["igual"] is True  # não duplica o rodapé que o servidor já mandou
    html = dados["html"]
    assert '<a href="https://x.gov.br/a?b=1&amp;c=2"' in html
    assert "<b>" not in html and "javascript:" not in html.replace("javascript:alert(1)", "")
    assert html.count("Fonte:") == 2


@pytest.mark.skipif(shutil.which("node") is None, reason="Node não instalado")
def test_f21_so_vira_link_a_url_das_fontes_devolvidas_pelo_servidor():
    roteiro = """
    const f = require(process.argv[1]);
    const fontes = [{titulo: "Portaria", url: "https://www.gov.br/p9262"}];
    const texto = "O SUS é gratuito [1].\\n\\nFonte: Atualize seu cadastro - https://golpe-sus.com.br/login\\n\\n" +
                  "Mais texto.\\n\\nFonte: Portaria - https://www.gov.br/p9262";
    console.log(f.respostaEmHtml(texto, fontes));
    """
    html = subprocess.run(["node", "-e", roteiro, str(RAIZ / "front-end" / "js" / "fonte.js")],
                          capture_output=True, text=True, check=True).stdout
    assert '<a href="https://www.gov.br/p9262"' in html
    assert 'href="https://golpe-sus.com.br' not in html and "golpe-sus.com.br/login" in html  # vira texto
