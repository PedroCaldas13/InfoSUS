"""Validação do envio de um documento oficial (URL, arquivo e data de publicação)."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

EXTENSOES_ACEITAS = {".pdf", ".html", ".htm"}   # as mesmas chaves de leitor.PREPARADORES
TAMANHO_MAXIMO_BYTES = 10 * 1024 * 1024


class EnvioInvalido(Exception):
    """Dado do envio recusado; a mensagem pode ser mostrada ao administrador."""


@dataclass(frozen=True)
class EnvioValido:
    """Envio já validado: URL oficial, extensão do arquivo e data de publicação."""
    url: str
    extensao: str
    data_documento: str   # dd/mm/aaaa, já conferida


def _url_oficial(url) -> bool:
    """True se for uma URL https de domínio .gov.br."""
    if not isinstance(url, str):
        return False
    try:
        fonte = urlsplit(url)
    except ValueError:
        return False
    return fonte.scheme == "https" and (fonte.hostname or "").endswith(".gov.br")


def validar_envio(url, arquivo, data_documento) -> EnvioValido:
    """`arquivo` é o upload do Django (ou qualquer objeto com `name` e `size`), ou None."""
    if not _url_oficial(url):
        raise EnvioInvalido("Informe a URL HTTPS oficial do documento em gov.br.")
    extensao = Path(arquivo.name).suffix.lower() if arquivo else ""
    if extensao not in EXTENSOES_ACEITAS or not 0 < arquivo.size <= TAMANHO_MAXIMO_BYTES:
        raise EnvioInvalido("Envie um PDF ou HTML de até 10 MB.")
    try:
        datetime.strptime(data_documento, "%d/%m/%Y")
    except (ValueError, TypeError):
        raise EnvioInvalido("Data de publicação inválida.") from None
    return EnvioValido(url, extensao, data_documento)
