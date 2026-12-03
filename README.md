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
a partir do `.env.example`. **Preencha o `.env`** (`DJANGO_SECRET_KEY`, `INFOSUS_VECTOR_PASSWORD` e `INFOSUS_LLM_MODEL`, por exemplo `gemma4:e2b`).

## Banco vetorial

```bash
docker compose -f BDvetorial/compose.yaml --env-file .env up -d
docker compose -f BDvetorial/compose.yaml --env-file .env ps        # deve aparecer "healthy"
```

As migrações SQL (`001_init.sql`, `002_indice_hnsw.sql` e `003_busca_textual.sql`) rodam sozinhas na criação de um volume novo e também são aplicadas automaticamente (com registro em `schema_migrations`) ao rodar `python scripts/popular_base.py`.

## Estrutura (template da equipe)

| Pasta | Conteúdo |
|---|---|
| `chat/services/` | fluxo da pergunta: `anonimizador` (LGPD), `recuperador` (busca híbrida no pgvector), `prompt`, `llm_client` (Ollama), `orquestrador`, `escopo` (RN03/RN05: ofensa, prompt injection e pedido clínico barrados antes da busca) e `limitador` (RNF004, por usuário/sessão e IP) |
| `knowledge/services/` | base documental: `leitor` (PDF/HTML → Markdown anonimizado, OCR único), `separador` (chunking), `embeddings`, `ingestao` (migrações SQL e gravação transacional no pgvector) |
| `knowledge/tasks.py` | tarefa de indexação de um documento (separador + embeddings + ingestão) |
| `accounts/`, `dashboard/`, `core/` | cadastro, login e recuperação de senha; indicadores por tópico SUS; configuração, rotas e reconhecedores BR (`core/reconhecedores_br.py`) |
| `front-end/` | telas PT01–PT12 em HTML/CSS/JS integradas à API Django/DRF (também suporta modo demonstração offline; ver `front-end/README.md`) |
| `medicoes/` | evidências de medição (busca híbrida × vetorial, latência ponta a ponta web e avaliação de LLMs) |
| `scripts/` | ferramentas de linha de comando: seed da base (`popular_base.py`), chat de teste, medição de tempo, avaliação, calibração |
| `tests/` | suíte de testes automatizados (`pytest`), também executada no CI (`.github/workflows/ci.yml`) |

Os comandos abaixo rodam a partir da raiz do repositório.

## Pipeline

1. **Manifesto**: cada documento tem um JSON em `dados/manifestos/` com `id`, `title`,
   `url` (oficial, usada na citação), `date` (`dd/mm/aaaa`) e `path` (cópia local `.pdf` ou `.html`).
   A Lei 8.080/1990 já tem manifesto (`lei_8080.json`), mas o arquivo não vem no repositório: salve a
   página https://www.planalto.gov.br/ccivil_03/leis/l8080.htm como `dados/originais/l8080.htm`
   (no navegador: Arquivo → Salvar como → "Página da Web, somente HTML") e rode os passos 2 e 3.
2. **Extração e anonimização** → `dados/markdowns_extraidos/<id>.md`
   ```bash
   python knowledge/services/leitor.py
   ```
3. **Chunking e indexação** no pgvector
   ```bash
   # Indexar todos os documentos oficiais (e aplicar migrações SQL pendentes) de uma só vez:
   python scripts/popular_base.py
   # Pode rodar de novo sem medo: atualiza os mesmos documentos, pula o que já entrou pelo
   # painel com a mesma URL e lista os manifestos que ainda não têm Markdown extraído.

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
python manage.py runserver    # abra http://localhost:8000 (ou informe outra porta, ex.: runserver 8001)
```

O servidor Django entrega tanto o front-end (`front-end/`) quanto a API em `/api/*`.
Sem o `migrate`, cadastro e login falham com "Não foi possível cadastrar agora". O banco local fica em
`infosus-local.sqlite3` (fora do Git).

**Administradores, sem terminal.** Coloque o e-mail dos primeiros administradores no `.env`
(`INFOSUS_ADMINS_INICIAIS=voce@exemplo.com,colega@exemplo.com`). Ao se cadastrar ou entrar com um desses
e-mails, a conta vira administradora. A partir daí, em **Painel > Usuários** (`/admin/usuarios.html`), um
administrador promove ou remove o acesso das outras contas. Em **Painel > Documentos** (`/admin/documentos.html`)
envia PDFs e HTMLs oficiais, que passam por OCR, anonimização (Presidio) e indexação na base vetorial.
O original de cada envio fica guardado em `dados/enviados/<sha256>.pdf|html` (fora do Git; outra pasta com
`INFOSUS_PASTA_ENVIADOS` no `.env`), com URL, data e hash registrados. O mesmo arquivo enviado de novo é recusado
(409), e um envio que falha na indexação não deixa o original guardado. A indexação roda em segundo plano: o
documento aparece como **processando** e a página atualiza sozinha até virar **indexado** (ou **erro**); se o
servidor reiniciar no meio, os pendentes são retomados. Na mesma tela dá para renomear e excluir documentos,
inclusive os que entraram pelo `popular_base.py`. Como o original ainda tem dados pessoais,
a pasta fica só no servidor, com acesso apenas do dono, e nunca é servida pelo site.

O histórico de conversas respeita retenção automática configurável (`INFOSUS_RETENCAO_DIAS=90`) e exclusão
sob demanda pelo usuário (botão **Excluir conversa** em `conversas.html` / `DELETE /api/chat/conversas`).
O painel guarda à parte só métricas anônimas (data, se a resposta foi útil e o motivo), apagadas depois de
`INFOSUS_RETENCAO_METRICAS_DIAS` (padrão 365), para os indicadores não zerarem quando alguém apaga o histórico.
Na recuperação de senha, sem `INFOSUS_EMAIL_HOST` no `.env` o e-mail com o link é impresso no terminal do `runserver`.

## Idioma

O InfoSUS **responde sempre em português** (a base oficial é em português). Perguntas em **inglês ou espanhol**
são aceitas: a resposta começa com "Respondo em português." e a busca usa uma margem de 0,03 no limiar de
distância (`MARGEM_OUTRO_IDIOMA`, em `chat/services/recuperador.py`), porque a mesma pergunta em outro idioma
fica um pouco mais longe dos trechos. A detecção (`chat/services/idioma.py`) conta palavras típicas de cada
idioma; na dúvida (pergunta muito curta), trata como português. Outros idiomas seguem o fluxo normal. Mensagens
de erro da API saem em português (`LANGUAGE_CODE = "pt-br"`), e a pergunta tem até 500 caracteres, o mesmo
limite do campo do site.

## Várias pessoas ao mesmo tempo

O Ollama responde poucas perguntas de cada vez; as outras esperam. Para o site não passar dos 15 s do RNF001:

1. **No Ollama**, permita respostas em paralelo. Cada vaga a mais reserva outro contexto do modelo na memória
   (o uso cresce com o número de vagas), então comece com 2 e confira a memória com `ollama ps`:
   ```bash
   # Mac (app do Ollama): defina a variável e reabra o app
   launchctl setenv OLLAMA_NUM_PARALLEL 2
   # Linux (ollama serve no terminal)
   OLLAMA_NUM_PARALLEL=2 ollama serve
   # Windows (PowerShell): defina a variável de usuário e reabra o Ollama
   setx OLLAMA_NUM_PARALLEL 2
   ```
2. **No `.env`**, use o mesmo número em `INFOSUS_LLM_SIMULTANEAS` (padrão 2). O site manda no máximo esse
   tanto de perguntas ao Ollama; as demais entram numa fila. Quem esperar mais que `INFOSUS_LLM_ESPERA_MAXIMA_S`
   (padrão 10 s) recebe "Muitas pessoas estão perguntando agora", e a pergunta volta para o campo, sem ser gravada.
   Depois de 3 s de espera, o chat mostra "Sua pergunta está na fila…".
3. **Meça** com o site rodando:
   ```bash
   python scripts/medir_concorrencia.py --simultaneas 4 --rodadas 2   # p90 deve ficar em até 15 s
   ```
   O resultado vai para `medicoes/concorrencia_<data>.json`. Se o p90 passar de 15 s, diminua a espera máxima
   ou aumente as vagas (se houver memória).

## Publicar num servidor

No computador de desenvolvimento nada disso é necessário. No servidor, além do `.env` normal:

| Variável | Para quê |
|---|---|
| `INFOSUS_PRODUCAO=1` | O site roda em HTTPS: cookies de sessão e CSRF só cifrados e HSTS (30 dias) |
| `INFOSUS_HOSTS=infosus.exemplo.br` | Domínios aceitos (além de localhost) |
| `INFOSUS_PROXY_CONFIAVEL=10.0.0.2` | IP do proxy reverso. Só dele o Django aceita `X-Forwarded-For` (IP real do cidadão, usado pelo limitador) e `X-Forwarded-Proto`; o proxy deve **sobrescrever** esses cabeçalhos, nunca repassar os do cliente |
| `INFOSUS_CACHE=banco` ou `redis://…` | Limitador compartilhado entre processos (ex.: `gunicorn -w 4`). Com `banco`, rode `python manage.py createcachetable` uma vez |

Em qualquer ambiente as respostas saem com `X-Frame-Options: DENY` (o site não abre dentro de outro site),
`X-Content-Type-Options: nosniff` e `Referrer-Policy: same-origin`. Antes de publicar, confira com
`python manage.py check --deploy`. Com a configuração acima sobram três avisos, de propósito: o redirecionamento
de HTTP para HTTPS fica no proxy (W008), e HSTS para subdomínios e *preload* (W005, W021) dependem de quem
administra o domínio. Um aviso sobre `SECRET_KEY` (W009) significa que a chave do `.env` é fraca: gere outra.

## Testes e verificação (CI)

```bash
ruff check chat knowledge accounts dashboard core scripts tests --select E9,F
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pytest tests
```

Os testes não precisam de banco vetorial nem de LLM e rodam automaticamente em PRs via `.github/workflows/ci.yml` (com validação de 0 testes pulados). Para escolher `INFOSUS_DISTANCIA_MAXIMA`,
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
