"""Contratos (Protocol) entre os componentes do pipeline de consulta e da ingestão.

Cada consumidor depende só do método que usa (segregação de interfaces), e
qualquer objeto com esse formato serve: o real, um dublê de teste ou outra
implementação (troca de LLM, de banco, de modelo de embeddings).
"""
from typing import Protocol

# (texto do trecho, título do documento, URL oficial, distância ao vetor da pergunta)
Trecho = tuple[str, str, str, float]


class FiltroDeTexto(Protocol):
    """Remove dados pessoais de um texto."""
    def filtrar(self, texto: str) -> str:
        """Devolve o texto sem dados pessoais. Se não conseguir, levanta
        FalhaDoFiltro: nunca devolve o original (fail-closed)."""


class BuscadorDeTrechos(Protocol):
    """Encontra, na base oficial, os trechos relevantes para uma pergunta."""
    def buscar(self, pergunta: str) -> list[Trecho]:
        """Devolve os trechos mais relevantes para a pergunta, do mais relevante ao menos."""


class ClienteDeLLM(Protocol):
    """Gera o texto da resposta a partir das mensagens do prompt."""
    def gerar_resposta(self, mensagens: list[dict[str, str]]) -> str:
        """Texto da resposta. Falhas do modelo levantam FalhaDoLLM."""


class EmbeddingDePergunta(Protocol):
    """Gera o vetor de uma pergunta, para a busca."""
    nome_modelo: str

    def gerar_pergunta(self, pergunta: str) -> list[float]:
        """Vetor de embedding da pergunta."""


class EmbeddingDeTrecho(Protocol):
    """Gera o vetor de um trecho de documento, para a indexação."""
    nome_modelo: str

    def gerar_trecho(self, texto: str) -> list[float]:
        """Vetor de embedding do trecho."""
