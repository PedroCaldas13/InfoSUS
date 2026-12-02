"""Linha de fonte exibida ao fim de toda resposta informativa (RF003, RN04)."""
import re

# Linhas "Fonte: ..." que o próprio modelo tenha escrito no fim: o sistema
# monta a linha oficial a partir dos documentos realmente citados.
_RODAPE_DO_MODELO = re.compile(r"(?:\n[ \t]*(?:fontes?|refer[êe]ncias?)[ \t]*:[^\n]*)+\s*$", re.IGNORECASE)


def linha_de_fonte(fonte: dict) -> str:
    """"Fonte: Título do documento - Link" (só o título, se não houver link)."""
    titulo = str(fonte.get("titulo", "")).strip()
    url = str(fonte.get("url", "")).strip()
    return f"Fonte: {titulo} - {url}" if url else f"Fonte: {titulo}"


def com_rodape_de_fonte(resposta: str, fontes: list[dict]) -> str:
    """Resposta terminando com uma linha "Fonte: [Título - Link]" por documento.

    Sem fontes (recusas) o texto segue como está. O texto gravado no banco
    não leva o rodapé: ele é montado na hora de entregar a resposta.
    """
    if not fontes:
        return resposta
    corpo = _RODAPE_DO_MODELO.sub("", resposta.rstrip()).rstrip()
    return corpo + "\n\n" + "\n".join(linha_de_fonte(f) for f in fontes)
