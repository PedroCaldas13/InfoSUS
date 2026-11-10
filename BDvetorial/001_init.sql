BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documentos (
    id UUID PRIMARY KEY,
    titulo TEXT NOT NULL CHECK (btrim(titulo) <> ''),
    url TEXT NOT NULL CHECK (btrim(url) <> ''),
    data_documento DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS trechos (
    documento_id UUID NOT NULL REFERENCES documentos (id) ON DELETE CASCADE,
    posicao INTEGER NOT NULL CHECK (posicao >= 0),
    texto TEXT NOT NULL CHECK (btrim(texto) <> ''),
    modelo_embedding TEXT NOT NULL CHECK (btrim(modelo_embedding) <> ''),
    embedding vector NOT NULL CHECK (vector_norm(embedding) > 0),
    PRIMARY KEY (documento_id, posicao)
);

COMMIT;
