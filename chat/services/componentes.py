"""Montagem dos componentes pesados do chat, criados uma única vez."""
import os
from functools import lru_cache


@lru_cache(maxsize=1)
def recursos():
    """Filtro LGPD, gerador de embeddings e cliente do LLM."""
    from chat.services.anonimizador import criar_filtro
    from chat.services.llm_client import ClienteLLM
    from knowledge.services.embeddings import GeradorDeEmbeddings
    return criar_filtro(), GeradorDeEmbeddings(), ClienteLLM(os.environ["INFOSUS_LLM_MODEL"])
