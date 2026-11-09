#!/usr/bin/env bash
# Uso (na raiz do repositório):  bash setup_linux_mac.sh
# Para outra versão:            PYTHON=python3.11 bash setup_linux_mac.sh
set -euo pipefail

PYTHON="${PYTHON:-python3.12}"

echo "==> Verificando $PYTHON"
"$PYTHON" --version

[ -d .venv ] || { echo "==> Criando .venv"; "$PYTHON" -m venv .venv; }

PY=".venv/bin/python"
echo "==> Atualizando pip";             "$PY" -m pip install --upgrade pip
echo "==> Instalando requirements.txt"; "$PY" -m pip install -r requirements.txt
echo "==> Baixando modelo spaCy pt";    "$PY" -m spacy download pt_core_news_sm

[ -f .env ] || { cp .env.example .env; echo "==> .env criado (preencha a chave)"; }

echo
echo "Pronto. Interpretador para a IDE: $(pwd)/$PY"
echo "Para ativar no terminal: source .venv/bin/activate"
