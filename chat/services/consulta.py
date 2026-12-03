"""Consulta à base oficial: abre o banco vetorial, busca os trechos e gera a resposta."""
import logging
from typing import Any, Callable, ContextManager

from chat.services.falhas import FalhaDoLLM, ServicoOcupado
from chat.services.orquestrador import OrquestradorDeChat
from chat.services.resultado import ResultadoDaConsulta
from core.contratos import BuscadorDeTrechos, ClienteDeLLM, EmbeddingDePergunta, FiltroDeTexto

log = logging.getLogger(__name__)


class ConsultaIndisponivel(Exception):
    """Banco vetorial ou LLM fora do ar. Quem chama responde 503."""


class ServicoDeConsulta:
    """Responde uma pergunta já anonimizada com base nos documentos oficiais (RN01, RN04).

    Não sabe qual banco, modelo de embeddings ou LLM existe: recebe tudo pronto
    (ver `composicao.py`), então testes e outras implementações entram sem patch.
    """

    def __init__(
        self,
        filtro: FiltroDeTexto,
        gerador: EmbeddingDePergunta,
        cliente: ClienteDeLLM,
        abrir_conexao: Callable[[], ContextManager[Any]],
        criar_buscador: Callable[[EmbeddingDePergunta, Any], BuscadorDeTrechos],
    ):
        """Recebe os componentes prontos: filtro, gerador de embeddings, cliente do LLM, função que
        abre a conexão e função que cria o buscador.
        """
        self.filtro = filtro
        self.gerador = gerador
        self.cliente = cliente
        self.abrir_conexao = abrir_conexao
        self.criar_buscador = criar_buscador

    def consultar(self, texto_filtrado: str, historico=None) -> ResultadoDaConsulta:
        """Falhas de infraestrutura viram `ConsultaIndisponivel` (o detalhe vai só para o log);
        fila do LLM cheia sobe como `ServicoOcupado` (F9).
        historico: trocas anteriores da conversa, já anonimizadas (F6)."""
        try:
            conexao = self.abrir_conexao()
        except Exception as exc:
            log.error("Banco vetorial indisponível (%s). Confira se o container está de pé "
                      "(docker compose up -d, na pasta BDvetorial) e INFOSUS_VECTOR_HOST/PORT/PASSWORD no .env.",
                      type(exc).__name__)
            raise ConsultaIndisponivel from exc
        try:
            with conexao:
                buscador = self.criar_buscador(self.gerador, conexao)
                return OrquestradorDeChat(self.filtro, buscador, self.cliente).responder_filtrada(texto_filtrado, historico)
        except ServicoOcupado:
            raise  # fila do LLM cheia (F9): o serviço está de pé, a view avisa para tentar já já
        except Exception as exc:
            motivo = f": {exc}" if isinstance(exc, FalhaDoLLM) else ""  # só o motivo do LLM é seguro para o log
            log.error("Falha ao responder pelo RAG (%s)%s", type(exc).__name__, motivo)
            raise ConsultaIndisponivel from exc
