-- Fixa a dimensão do embedding e cria o índice de busca aproximada (HNSW).
-- Sem dimensão fixa o pgvector não indexa a coluna e cada busca percorre a
-- tabela inteira, o que piora o tempo de resposta (RNF001) conforme o número
-- de trechos cresce.
--
-- 384 = dimensão do intfloat/multilingual-e5-small. Trocar de modelo exige
-- uma nova migração (decisão registrada no ADR do modelo de embedding).
--
-- Banco novo: roda sozinho na criação do volume (montado no compose.yaml).
-- Banco que já existe:
--   docker compose -f BDvetorial/compose.yaml exec -T db-vetorial \
--     psql -U infosus -d infosus_vetorial < BDvetorial/002_indice_hnsw.sql

BEGIN;

ALTER TABLE trechos
    ALTER COLUMN embedding TYPE vector(384);

CREATE INDEX IF NOT EXISTS trechos_embedding_hnsw
    ON trechos USING hnsw (embedding vector_cosine_ops);

COMMIT;
