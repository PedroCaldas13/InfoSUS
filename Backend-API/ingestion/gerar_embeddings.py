from sentence_transformers import SentenceTransformer

# Gerador embeddings
class GeradorDeEmbeddings:
    # modelo utilizado para gerar embeddings
    nome_modelo = "intfloat/multilingual-e5-small"

    def __init__(self):
        self.modelo = SentenceTransformer(self.nome_modelo)

    def gerar_trecho(self, texto: str) -> list[float]:
        vetor = self.modelo.encode(f"passage: {texto}")
        return vetor.tolist()

    def gerar_pergunta(self, pergunta: str) -> list[float]:
        vetor = self.modelo.encode(f"query: {pergunta}")
        return vetor.tolist()
