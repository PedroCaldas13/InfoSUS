"""Geração de embeddings (modelo multilingual-e5-small) para perguntas e trechos de documentos."""
from sentence_transformers import SentenceTransformer

# Gerador embeddings
class GeradorDeEmbeddings:
    """Gera embeddings com o modelo multilingual-e5-small, para a busca de perguntas e a indexação
    de trechos.
    """
    # modelo utilizado para gerar embeddings
    nome_modelo = "intfloat/multilingual-e5-small"

    def __init__(self):
        """Carrega o modelo de embeddings (demora na primeira vez)."""
        self.modelo = SentenceTransformer(self.nome_modelo)

    def gerar_trecho(self, texto: str) -> list[float]:
        """Vetor do trecho, com o prefixo passage: que o modelo e5 espera."""
        vetor = self.modelo.encode(f"passage: {texto}")
        return vetor.tolist()

    def gerar_pergunta(self, pergunta: str) -> list[float]:
        """Vetor da pergunta, com o prefixo query: que o modelo e5 espera."""
        vetor = self.modelo.encode(f"query: {pergunta}")
        return vetor.tolist()
