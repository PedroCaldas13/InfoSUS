# InfoSUS

Projeto da matéria de Engenharia de Software da Universidade Federal de Sergipe.
Chatbot que responde perguntas do cidadão sobre o SUS usando RAG sobre documentos oficiais.

## Pré-requisitos

| Programa | Para quê | Observação |
|---|---|---|
| Python 3.11 ou 3.12 ([python.org](https://www.python.org/downloads/)) | todo o código | No Windows, **não** use o Python do MSYS2/MinGW |
| [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) com idioma **Portuguese** | OCR de PDFs digitalizados | No PATH: `tesseract --list-langs` deve listar `por` |
| [Ghostscript](https://ghostscript.com/releases/gsdnld.html) | usado pelo ocrmypdf | No PATH: `gswin64c --version` (Windows) |
| [Docker Desktop](https://docs.docker.com/desktop/) | banco vetorial (pgvector) | |
| [Ollama](https://ollama.com/download) | LLM local | Baixe o modelo definido em `INFOSUS_LLM_MODEL` com `ollama pull <modelo>` |

## Instalação

```powershell
# Windows (PowerShell), na raiz do repositório
powershell -ExecutionPolicy Bypass -File setup_windows.ps1
```

```bash
# Linux/Mac
bash setup_linux_mac.sh
```

O script cria a `.venv`, instala o `requirements.txt`, baixa o modelo `pt` do spaCy e cria o `.env`
a partir do `.env.example`. **Preencha o `.env`** (senha do banco e modelo do LLM).

## Banco vetorial

```bash
docker compose -f BDvetorial/compose.yaml --env-file .env up -d
docker compose -f BDvetorial/compose.yaml --env-file .env ps        # deve aparecer "healthy"
```

As migrações SQL (`001_init.sql`, `002_indice_hnsw.sql` e `003_busca_textual.sql`) rodam sozinhas na criação de um volume novo e também são aplicadas automaticamente (com registro em `schema_migrations`) ao rodar `python scripts/popular_base.py`.

## Estrutura (template da equipe)

| Pasta | Conteúdo |
|---|---|
| `chat/services/` | fluxo da pergunta: `anonimizador` (LGPD), `recuperador` (busca híbrida no pgvector), `prompt`, `llm_client` (Ollama), `orquestrador`, `escopo` (RN03/RN05: ofensa, prompt injection e pedido clínico barrados antes da busca) e `limitador` (RNF004) |
| `knowledge/services/` | base documental: `leitor` (PDF/HTML → Markdown anonimizado), `separador` (chunking), `embeddings`, `ingestao` (grava no pgvector) |
| `knowledge/tasks.py` | tarefa de indexação de um documento (separador + embeddings + ingestão) |
| `accounts/`, `dashboard/`, `core/` | cadastro, login e recuperação de senha; indicadores; configuração e rotas |
| `front-end/` | telas PT01–PT12 em HTML/CSS/JS (modo demonstração até a API existir; ver `front-end/README.md`) |
| `scripts/` | ferramentas de linha de comando: chat de teste, medição de tempo, avaliação, calibração |
| `tests/` | testes automatizados (pytest) |

Os comandos abaixo rodam a partir da raiz do repositório.

## Pipeline

1. **Manifesto**: cada documento tem um JSON em `dados/manifestos/` com `id`, `title`,
   `url` (oficial, usada na citação), `date` (`dd/mm/aaaa`) e `path` (cópia local `.pdf` ou `.html`).
2. **Extração e anonimização** → `dados/markdowns_extraidos/<id>.md`
   ```bash
   python knowledge/services/leitor.py
   ```
3. **Chunking e indexação** no pgvector
   ```bash
   # Indexar todos os 4 documentos oficiais (e aplicar migrações SQL pendentes) de uma só vez:
   python scripts/popular_base.py

   # Ou indexar um documento individualmente:
   python knowledge/tasks.py dados/manifestos/portaria_1.json dados/markdowns_extraidos/<id>.md
   ```
4. **Chat de teste** (terminal)
   ```bash
   python scripts/teste_cliente.py
   ```

## Site (Django)

```bash
python manage.py migrate      # cria as tabelas (contas, sessões, conversas); repita quando houver migração nova
python manage.py runserver    # abra http://localhost:8000
```

Sem o `migrate`, cadastro e login falham com "Não foi possível cadastrar agora". O banco local fica em
`infosus-local.sqlite3` (fora do Git). Para tornar uma conta administradora:
`python manage.py shell -c "from django.contrib.auth.models import User; User.objects.filter(email='voce@exemplo.com').update(is_staff=True)"`.

Na recuperação de senha, sem `INFOSUS_EMAIL_HOST` no `.env` o e-mail com o link é impresso no terminal do `runserver`.

## Testes

```bash
python -m pytest tests
```

Os testes não precisam de banco nem de LLM. Para escolher `INFOSUS_DISTANCIA_MAXIMA`,
rode `python scripts/calibrar_limiar.py` com o banco populado.

## Avaliação de modelos (qualidade × tempo)

```bash
python scripts/avaliar_modelos.py
```

Baixa cada modelo da lista, roda o gabarito (`avaliacao/gabarito.json`) com 2 e 3 trechos,
salva respostas e tempos em `medicoes/avaliacao/<data>/` e **desinstala o modelo** antes do
próximo (`--manter <modelo>` para não desinstalar). Se a rodada parar, continue com
`--retomar <pasta>`.

Para comparar só a busca (vetorial × híbrida, sem LLM, em poucos segundos):
`--comparar-busca`. Para escolher o modo da rodada: `--busca hibrida` (padrão) ou `--busca vetorial`.

Depois, a equipe preenche `nota_fidelidade` e `nota_correcao` (0, 1 ou 2) no `notas.csv` e roda
`--consolidar <pasta>`: a qualidade é filtro (fidelidade, invenções, recusas) e, entre as
configurações aprovadas, vence a mais rápida.
