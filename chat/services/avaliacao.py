"""Avaliação de utilidade das respostas (RF007)."""
from chat.services.orquestrador import RESPOSTA_SEM_INFORMACAO


class InteracaoNaoAvaliavel(Exception):
    """A interação é uma recusa (sem resposta informativa)."""


def registrar_avaliacao(item, filtro, util: bool, motivo, comentario: str) -> None:
    """Grava a avaliação com o comentário já anonimizado. Se o filtro falhar
    (`FalhaDoFiltro`), nada é gravado."""
    if item.resposta == RESPOSTA_SEM_INFORMACAO:  # só respostas informativas são avaliadas
        raise InteracaoNaoAvaliavel
    item.comentario = filtro.filtrar(comentario) if comentario else ""
    item.util = util
    item.motivo = motivo or ""
    item.save(update_fields=["util", "motivo", "comentario"])
