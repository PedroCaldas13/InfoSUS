"""Erros do pipeline de consulta que as views tratam de forma própria."""


class FalhaDoFiltro(Exception):
    """O filtro de anonimização não conseguiu tratar o texto.

    Quem captura deve bloquear a consulta: nada segue para a busca, o LLM ou
    o banco (fail-closed, RN02/RF009). A mensagem leva só o tipo do erro,
    nunca o texto do cidadão.
    """


class FalhaDoLLM(RuntimeError):
    """O modelo de linguagem não respondeu (Ollama fora do ar, modelo ausente,
    erro HTTP, resposta vazia). A mensagem traz só o motivo, nunca o texto do
    cidadão, e pode ir para o log. Herda de RuntimeError por compatibilidade."""


class ServicoOcupado(Exception):
    """Todas as vagas do LLM estão em uso e a espera passou do máximo (F9).

    Não é falha: o serviço está de pé, só cheio. A view responde 503 com um aviso
    amigável e `Retry-After`, e nada é gravado.
    """
