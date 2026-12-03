"""Ponto único onde os componentes concretos do chat são escolhidos e montados.

O resto do código recebe os objetos prontos (injeção de dependência). Para trocar
o LLM, o banco vetorial ou o modelo de embeddings, é aqui que se mexe; nos testes,
substituem-se estas duas funções por dublês.
"""
import logging
import os
from functools import lru_cache

from chat.services.consulta import ConsultaIndisponivel, ServicoDeConsulta
from core.contratos import BuscadorDeTrechos, EmbeddingDePergunta, FiltroDeTexto

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def filtro_de_anonimizacao() -> FiltroDeTexto:
    """Filtro LGPD (Presidio + spaCy), criado uma vez só."""
    from chat.services.anonimizador import criar_filtro
    return criar_filtro()


@lru_cache(maxsize=1)
def servico_de_consulta() -> ServicoDeConsulta:
    """Serviço de consulta com Ollama, embeddings e PostgreSQL/pgvector, criado uma vez só."""
    try:
        modelo_llm = os.environ["INFOSUS_LLM_MODEL"]  # lido antes: falha rápido, sem carregar modelos
        from chat.services import recuperador
        from chat.services.fila_llm import FilaDoLLM, ler_configuracao
        from chat.services.llm_client import ClienteLLM
        from knowledge.services.embeddings import GeradorDeEmbeddings

        def criar_buscador(gerador: EmbeddingDePergunta, conexao) -> BuscadorDeTrechos:
            """Cria o Recuperador sobre a conexão aberta, com o limiar de distância configurado."""
            return recuperador.Recuperador(gerador, conexao, distancia_maxima=recuperador.ler_distancia_maxima())

        return ServicoDeConsulta(
            filtro=filtro_de_anonimizacao(),
            gerador=GeradorDeEmbeddings(),
            cliente=FilaDoLLM(ClienteLLM(modelo_llm), *ler_configuracao()),  # F9: poucas por vez
            abrir_conexao=recuperador.conectar,
            criar_buscador=criar_buscador,
        )
    except Exception as exc:  # lru_cache não guarda exceção: a próxima requisição tenta de novo
        log.error("Falha ao montar o serviço de consulta (%s)", type(exc).__name__)
        raise ConsultaIndisponivel from exc
