# Uso (na raiz do repositório, no PowerShell):
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1
# Pré-requisito: Python 3.12 (ou 3.11) instalado pelo python.org, com o "py launcher".

$VERSAO = "3.12"

function Executar($descricao, [scriptblock]$comando) {
    Write-Host "==> $descricao"
    & $comando
    if ($LASTEXITCODE -ne 0) { Write-Host "FALHOU: $descricao" -ForegroundColor Red; exit 1 }
}

Executar "Verificando Python $VERSAO" { py -$VERSAO --version }

if (-not (Test-Path ".venv")) {
    Executar "Criando .venv" { py -$VERSAO -m venv .venv }
}

$PY = ".\.venv\Scripts\python.exe"
Executar "Atualizando pip"             { & $PY -m pip install --upgrade pip }
Executar "Instalando requirements.txt" { & $PY -m pip install -r requirements.txt }
Executar "Baixando modelo spaCy pt"    { & $PY -m spacy download pt_core_news_sm }

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; Write-Host "==> .env criado (preencha a chave)" }

Write-Host "`nPronto. Interpretador para a IDE: $((Resolve-Path $PY).Path)" -ForegroundColor Green
Write-Host "Para ativar no terminal: .\.venv\Scripts\Activate.ps1"