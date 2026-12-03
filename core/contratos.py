"""Contratos (Protocol) entre os componentes do pipeline de consulta e da ingestão.

Cada consumidor depende só do método que usa (segregação de interfaces), e
qualquer objeto com esse formato serve: o real, um dublê de teste ou outra
implementação (troca de LLM, de banco, de modelo de embeddings).
"""
from typing import Protocol

# (texto do trecho, título do documento, URL oficial, distância ao vetor da pergunta)
Trecho = tuple[str, str, str, float]


class FiltroDeTexto(Protocol):
    def filtrar(self, texto: str) -> str:
        """Devolve o texto sem dados pessoais. Se não conseguir, levanta
        FalhaDoFiltro: nunca devolve o original (fail-closed)."""


class BuscadorDeTrechos(Protocol):
    def buscar(self, pergunta: str) -> list[Trecho]: ...


class ClienteDeLLM(Protocol):
    def gerar_resposta(self, mensagens: list[dict[str, str]]) -> str:
        """Texto da resposta. Falhas do modelo levantam FalhaDoLLM."""


class EmbeddingDePergunta(Protocol):
    nome_modelo: str

    def gerar_pergunta(self, pergunta: str) -> list[float]: ...


class EmbeddingDeTrecho(Protocol):
    nome_modelo: str

    def gerar_trecho(self, texto: str) -> list[float]: ...
