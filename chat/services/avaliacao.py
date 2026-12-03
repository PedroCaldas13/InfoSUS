"""Avaliação de utilidade das respostas (RF007)."""
from chat.services.resultado import RESPOSTA_SEM_INFORMACAO


class InteracaoNaoAvaliavel(Exception):
    """A interação é uma recusa (sem resposta informativa)."""


def registrar_avaliacao(item, filtro, util: bool, motivo, comentario: str) -> bool:
    """Grava a avaliação com o comentário já anonimizado. Se o filtro falhar
    (`FalhaDoFiltro`), nada é gravado.

    Uma nova avaliação da mesma resposta substitui a anterior (F24), inclusive na métrica do
    painel. Devolve True quando substituiu, para o site avisar "Avaliação atualizada".
    """
    if item.resposta == RESPOSTA_SEM_INFORMACAO:  # só respostas informativas são avaliadas
        raise InteracaoNaoAvaliavel
    ja_avaliada = item.util is not None
    item.comentario = filtro.filtrar(comentario) if comentario else ""
    item.util = util
    item.motivo = motivo or ""
    item.save(update_fields=["util", "motivo", "comentario"])
    return ja_avaliada
