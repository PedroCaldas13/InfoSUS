"""Erros do pipeline de consulta que as views tratam de forma própria."""


class FalhaDoFiltro(Exception):
    """O filtro de anonimização não conseguiu tratar o texto.

    Quem captura deve bloquear a consulta: nada segue para a busca, o LLM ou
    o banco (fail-closed, RN02/RF009). A mensagem leva só o tipo do erro,
    nunca o texto do cidadão.
    """
