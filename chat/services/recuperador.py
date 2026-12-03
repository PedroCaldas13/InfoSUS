"""Busca híbrida (vetorial e textual) no banco vetorial, que devolve os trechos mais próximos da pergunta."""
import logging
import os
from time import perf_counter

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from core.contratos import EmbeddingDePergunta, Trecho
from chat.services.idioma import e_outro_idioma
from chat.services.siglas import expandir_para_busca

logger = logging.getLogger(__name__)

CONSULTA_VETORIAL = """
    SELECT
        t.texto,
        d.titulo,
        d.url,
        t.embedding <=> %(vetor)s AS distancia
    FROM trechos AS t
    JOIN documentos AS d ON d.id = t.documento_id
    WHERE t.modelo_embedding = %(modelo)s
      AND vector_dims(t.embedding) = %(dimensoes)s
    ORDER BY distancia
    LIMIT %(k)s
"""

# Busca híbrida: junta o ranking vetorial (significado) com o textual
# (palavras exatas, full-text do Postgres) por Reciprocal Rank Fusion:
# pontuação = soma de peso / (60 + posição) em cada ranking. O ranking
# vetorial tem peso 1; o textual, peso_textual (padrão 0,5). Com a consulta
# textual por E (abaixo), o gabarito de 64 perguntas deu, com 3 trechos:
# vetorial 43, híbrida peso 1 = 46, peso 0,5 = 45, peso 0,25 = 45 (22/11).
CONSULTA_HIBRIDA = """
    WITH vetorial AS (
        SELECT documento_id, posicao,
               row_number() OVER (ORDER BY embedding <=> %(vetor)s) AS posicao_ranking
        FROM (
            SELECT documento_id, posicao, embedding
            FROM trechos
            WHERE modelo_embedding = %(modelo)s
              AND vector_dims(embedding) = %(dimensoes)s
            ORDER BY embedding <=> %(vetor)s
            LIMIT %(candidatos)s
        ) AS mais_proximos
    ),
    todas_as_palavras AS (
        SELECT plainto_tsquery('portuguese', %(pergunta)s) AS q
    ),
    consulta_textual AS (
        -- Exige TODAS as palavras da pergunta (E). Só se nenhum trecho tiver
        -- todas, aceita qualquer uma (OU): com OU direto, palavras comuns
        -- como "saúde" e "regulação" casavam com quase todos os trechos.
        -- No ranking, ts_rank_cd(..., 1) divide pelo tamanho do trecho, para
        -- trecho longo não ganhar só por ter mais palavras.
        SELECT CASE
                   WHEN EXISTS (
                       SELECT 1 FROM trechos
                       WHERE modelo_embedding = %(modelo)s AND texto_busca @@ todas_as_palavras.q
                   ) THEN todas_as_palavras.q
                   ELSE replace(todas_as_palavras.q::text, '&', '|')::tsquery
               END AS q
        FROM todas_as_palavras
    ),
    textual AS (
        SELECT documento_id, posicao,
               row_number() OVER (ORDER BY ts_rank_cd(texto_busca, q, 1) DESC) AS posicao_ranking
        FROM trechos, consulta_textual
        WHERE modelo_embedding = %(modelo)s
          AND q <> ''::tsquery
          AND texto_busca @@ q
        ORDER BY ts_rank_cd(texto_busca, q, 1) DESC
        LIMIT %(candidatos)s
    ),
    fusao AS (
        SELECT documento_id, posicao, sum(peso / (60 + posicao_ranking)) AS pontuacao
        FROM (
            SELECT documento_id, posicao, posicao_ranking, 1.0 AS peso FROM vetorial
            UNION ALL
            SELECT documento_id, posicao, posicao_ranking, %(peso_textual)s FROM textual
        ) AS rankings
        GROUP BY documento_id, posicao
    )
    SELECT
        t.texto,
        d.titulo,
        d.url,
        t.embedding <=> %(vetor)s AS distancia
    FROM fusao AS f
    JOIN trechos AS t USING (documento_id, posicao)
    JOIN documentos AS d ON d.id = t.documento_id
    ORDER BY f.pontuacao DESC
    LIMIT %(k)s
"""

# Mantido por compatibilidade com scripts antigos.
CONSULTA = CONSULTA_VETORIAL


def conectar() -> psycopg.Connection:
    """Abre UMA conexão com o banco vetorial, para ser reaproveitada."""
    conexao = psycopg.connect(
        host=os.environ.get("INFOSUS_VECTOR_HOST", "127.0.0.1"),
        port=int(os.environ.get("INFOSUS_VECTOR_PORT", "5433")),
        dbname="infosus_vetorial",
        user="infosus",
        password=os.environ["INFOSUS_VECTOR_PASSWORD"],
        autocommit=True,
    )
    register_vector(conexao)
    return conexao


PESO_TEXTUAL_PADRAO = 0.5
# F19: perguntas em inglês ou espanhol ficam um pouco mais longe dos trechos em português.
# Medido na base (03/12): assuntos do SUS chegaram a 0,208 em inglês e 0,187 em espanhol, e
# assuntos de fora começaram em 0,198. Com 0,18 + 0,03 todas as do SUS passam; as de fora que
# escapam param na validação de citações, como já acontece em português.
MARGEM_OUTRO_IDIOMA = 0.03


def ler_peso_textual() -> float:
    """Peso do ranking textual na busca híbrida (INFOSUS_PESO_TEXTUAL)."""
    valor = os.environ.get("INFOSUS_PESO_TEXTUAL", "").strip()
    return float(valor) if valor else PESO_TEXTUAL_PADRAO


def ler_distancia_maxima() -> float | None:
    """Lê o limiar de relevância do .env; vazio = sem limiar."""
    valor = os.environ.get("INFOSUS_DISTANCIA_MAXIMA", "").strip()
    return float(valor) if valor else None


class Recuperador:
    """Busca no banco vetorial os trechos mais próximos da pergunta (busca híbrida: vetorial e textual)."""
    def __init__(
        self,
        gerador: EmbeddingDePergunta,
        conexao,
        k: int = 3,
        distancia_maxima: float | None = None,
        hibrida: bool = True,
        peso_textual: float | None = None,
    ):
        """gerador: embeddings da pergunta. conexao: banco vetorial. k: quantidade de trechos.
        distancia_maxima: descarta trechos mais distantes. hibrida: combina busca vetorial e
        textual. peso_textual: peso da busca textual.
        """
        self.gerador = gerador
        self.hibrida = hibrida
        self.peso_textual = ler_peso_textual() if peso_textual is None else peso_textual
        self.conexao = conexao
        self.k = k
        # Trechos mais distantes que isso são descartados: uma pergunta fora
        # do escopo passa a não recuperar nada, em vez de 3 trechos aleatórios.
        self.distancia_maxima = distancia_maxima
        self.ultimo_tempo_s = 0.0

    def buscar(self, pergunta: str) -> list[Trecho]:
        """Devolve até k trechos (texto, título, URL e distância) mais relevantes para a pergunta e
        guarda o tempo em ultimo_tempo_s.
        """
        inicio = perf_counter()
        pergunta = expandir_para_busca(pergunta)  # F3: sigla e nome por extenso acham os mesmos trechos
        valores = self.gerador.gerar_pergunta(pergunta)
        parametros = {
            "vetor": Vector(valores),
            "modelo": self.gerador.nome_modelo,
            "dimensoes": len(valores),
            "k": self.k,
            "pergunta": pergunta,
            "candidatos": max(20, self.k * 5),
            "peso_textual": self.peso_textual,
        }
        consulta = CONSULTA_HIBRIDA if self.hibrida else CONSULTA_VETORIAL
        linhas = self.conexao.execute(consulta, parametros).fetchall()
        self.ultimo_tempo_s = perf_counter() - inicio
        logger.info("recuperação (embedding + busca): %.2f s", self.ultimo_tempo_s)

        if self.distancia_maxima is not None:
            limite = self.distancia_maxima + (MARGEM_OUTRO_IDIOMA if e_outro_idioma(pergunta) else 0)
            linhas = [linha for linha in linhas if linha[3] <= limite]
        return linhas


def recuperar_documento(texto: str, gerador=None):
    """Atalho para scripts: abre uma conexão, busca e fecha."""
    if gerador is None:
        from knowledge.services.embeddings import GeradorDeEmbeddings  # import pesado, só aqui
        gerador = GeradorDeEmbeddings()

    with conectar() as conexao:
        return Recuperador(gerador, conexao, distancia_maxima=ler_distancia_maxima()).buscar(texto)
