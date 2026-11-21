-- Busca textual (full-text do Postgres) ao lado da busca vetorial.
-- O embedding pequeno (e5-small) confunde trechos parecidos ("Rede de
-- Atenção à Saúde" x "redes temáticas"); a busca por palavras acha o artigo
-- que contém os termos exatos da pergunta. O recuperador combina os dois
-- rankings (Reciprocal Rank Fusion).
--
-- A coluna é calculada pelo próprio Postgres a partir do texto: não precisa
-- reindexar os documentos.
--
-- Banco novo: roda sozinho na criação do volume (montado no compose.yaml).
-- Banco que já existe:
--   docker compose -f BDvetorial/compose.yaml --env-file .env exec -T db-vetorial \
--     psql -U infosus -d infosus_vetorial < BDvetorial/003_busca_textual.sql

BEGIN;

ALTER TABLE trechos
    ADD COLUMN IF NOT EXISTS texto_busca tsvector
    GENERATED ALWAYS AS (to_tsvector('portuguese', texto)) STORED;

CREATE INDEX IF NOT EXISTS trechos_texto_busca_gin
    ON trechos USING gin (texto_busca);

COMMIT;
