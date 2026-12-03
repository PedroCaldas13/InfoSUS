"""Consulta à base oficial: conexão com o banco vetorial, busca e geração."""
import logging

log = logging.getLogger(__name__)


class ConsultaIndisponivel(Exception):
    """Banco vetorial ou LLM fora do ar. Quem chama responde 503."""


def consultar_base(filtro, gerador, cliente, texto_filtrado: str) -> dict:
    """Busca nos documentos e gera a resposta com citações (RN01, RN04).
    Devolve o resultado do orquestrador; falhas de infraestrutura viram
    `ConsultaIndisponivel` (o detalhe vai só para o log)."""
    # imports aqui: só carregam psycopg/pgvector quando há consulta de fato
    from chat.services import recuperador
    from chat.services.orquestrador import OrquestradorDeChat
    try:
        conn = recuperador.conectar()
    except Exception as exc:
        log.error("Banco vetorial indisponível (%s). Confira se o container está de pé "
                  "(docker compose up -d, na pasta BDvetorial) e INFOSUS_VECTOR_HOST/PORT/PASSWORD no .env.",
                  type(exc).__name__)
        raise ConsultaIndisponivel from exc
    try:
        with conn:
            busca = recuperador.Recuperador(gerador, conn, distancia_maxima=recuperador.ler_distancia_maxima())
            return OrquestradorDeChat(filtro, busca, cliente).responder_filtrada(texto_filtrado)
    except Exception as exc:
        # RuntimeError vem do ClienteLLM e traz só o motivo (Ollama fora do ar, modelo ausente...).
        motivo_llm = str(exc) if isinstance(exc, RuntimeError) else ""
        log.error("Falha ao responder pelo RAG (%s)%s", type(exc).__name__, f": {motivo_llm}" if motivo_llm else "")
        raise ConsultaIndisponivel from exc
