# Revisão, Diagrama Funcional e Resumo de Escopo — InfoSUS

Este documento consolida a revisão conjunta dos dois diretórios analisados:

1. **Aplicação principal ([README.md](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/README.md))**: sistema completo do **InfoSUS** (Django/DRF, RAG com `pgvector` + Ollama, anonimização LGPD com Presidio, ingestão documental com Docling/OCR e front-end HTML/CSS/JS das telas PT01–PT12).
2. **Pacote de acessibilidade ([LEIA-ME.txt](file:///C:/Users/josue/Documents/acessibilidade-infosus/LEIA-ME.txt))**: camada incremental (*drop-in*) de acessibilidade para o front-end, contendo [acessibilidade.css](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/css/acessibilidade.css), [acessibilidade.js](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/js/acessibilidade.js) e a inclusão de uma única tag `<script>` nas 10 páginas HTML.

---

## 1. Diagramas Funcionais

### 1.1 Arquitetura Funcional Geral

```mermaid
flowchart TD
    subgraph Atores["Atores"]
        CID["Cidadão (Visitante ou Autenticado)"]
        ADM["Administrador"]
    end

    subgraph Front["Front-end Estático - HTML, CSS e JS (PT01 a PT12)"]
        TELAS_PUB["Telas Públicas: index, chat, conversas, entrar, cadastrar, recuperar, redefinir"]
        TELAS_ADM["Painel Admin: dashboard, documentos, usuarios"]
        API_JS["Camada Cliente (api.js + modo demo offline)"]
        ACC["Módulo de Acessibilidade (acessibilidade.js + acessibilidade.css)"]
    end

    subgraph Django["Backend Django + DRF (core/urls.py)"]
        SEC["Segurança HTTP: Sessão Cookie, CSRF e Rate Limit"]
        MOD_CHAT["Módulo Chat (perguntar, feedback, historico)"]
        MOD_ACC["Módulo Contas (cadastro, login, recuperação, gestão de admins)"]
        MOD_DASH["Módulo Dashboard (KPIs, tópicos SUS, motivos e comentários)"]
        MOD_KNOW["Módulo Knowledge (validação e ingestão de documentos)"]
    end

    subgraph RAG["Pipeline RAG e Guardrails"]
        LGPD["Anonimização LGPD - Presidio + spaCy (fail-closed)"]
        ESC["Verificador de Escopo - RN03 e RN05"]
        REC["Recuperador Híbrido - Vetorial + Full-Text (RRF)"]
        LLM["Montador de Prompt + Cliente Ollama + Validador de Citações"]
    end

    subgraph Ingestao["Pipeline de Ingestão Documental"]
        OCR["Extração e OCR - Docling, Tesseract e Presidio"]
        CHUNK["Chunking Jurídico por Seção, Artigo e Definição"]
        EMB["Embeddings - multilingual-e5-small (384d)"]
    end

    subgraph Dados["Persistência e Serviços Locais"]
        APPDB["Banco Relacional (SQLite local ou PostgreSQL)"]
        VECDB["Banco Vetorial PostgreSQL + pgvector (HNSW + GIN)"]
        OLLAMA["Servidor Ollama (LLM local)"]
        LS["localStorage do Navegador (infosus.acessibilidade)"]
    end

    CID --> TELAS_PUB
    ADM --> TELAS_PUB
    ADM --> TELAS_ADM

    TELAS_PUB --> API_JS
    TELAS_ADM --> API_JS
    TELAS_PUB -.-> ACC
    TELAS_ADM -.-> ACC
    ACC <--> LS

    API_JS --> SEC
    SEC --> MOD_CHAT
    SEC --> MOD_ACC
    SEC --> MOD_DASH
    SEC --> MOD_KNOW

    MOD_CHAT --> LGPD
    LGPD --> ESC
    ESC --> REC
    REC --> LLM
    REC <--> VECDB
    LLM <--> OLLAMA
    MOD_CHAT <--> APPDB

    MOD_ACC <--> APPDB
    MOD_DASH <--> APPDB

    MOD_KNOW --> OCR
    OCR --> CHUNK
    CHUNK --> EMB
    EMB --> VECDB
    MOD_KNOW <--> APPDB
```

---

### 1.2 Fluxo Funcional de Consulta RAG e Guardrails (`POST /api/chat/perguntar`)

```mermaid
flowchart LR
    P["Pergunta do Cidadão"] --> RL{"Limite de Requisições (10/min por sessão e IP)"}
    RL -- "Excedido" --> E429["HTTP 429 + Espera (Tela PT12)"]
    RL -- "OK" --> ANON{"Anonimização LGPD (Presidio + BR_CPF/CNS/CEP/Saúde)"}

    ANON -- "Erro interno (fail-closed)" --> E503["HTTP 503 - Bloqueia sem gravar"]
    ANON -- "Texto anonimizado" --> VER{"Verificador de Escopo (RN03 / RN05)"}

    VER -- "Injeção, Ofensa, Pedido Clínico ou Ambígua" --> RECUSA1["Fora do Escopo (PT07) - Sem busca, sem LLM, sem gravar"]
    VER -- "Permitida" --> BUSCA["Busca Híbrida pgvector (Vetorial HNSW + Full-Text GIN via RRF)"]

    BUSCA --> DIST{"Trechos dentro da distância máxima?"}
    DIST -- "Nenhum trecho" --> GRAVA_SB["Grava interação sem base"] --> RECUSA2["Fora do Escopo (motivo: sem_base)"]

    DIST -- "Trechos relevantes" --> PROMPT["Monta Prompt Restritivo com referências numeradas"]
    PROMPT --> GEN["Ollama gera resposta curta (máx. 300 tokens)"]
    GEN --> VAL{"Valida citações válidas e checa recusa"}

    VAL -- "Recusa ou sem citação válida (RN01/RN04)" --> GRAVA_SB
    VAL -- "Válida com fontes" --> GRAVA_OK["Grava Conversa e Interação"] --> RESP["HTTP 200 - Resposta + Cartões de Fontes Oficiais (PT04)"]
```

---

### 1.3 Fluxo Funcional do Módulo de Acessibilidade (`acessibilidade.js`)

```mermaid
flowchart LR
    INIT["Carregamento da Página"] --> LOAD["Lê localStorage (infosus.acessibilidade)"]
    LOAD --> APPLY["Aplica classes em html e variável --ia-escala"]
    INIT --> DOM["DOMContentLoaded"]
    DOM --> CSS["Injeta css/acessibilidade.css"]
    DOM --> SCALE["Lê regras de estilo.css e gera escala dinâmica de fontes (80% a 200%)"]
    DOM --> UI["Monta: Link Pular para Conteúdo, Botão Flutuante, Painel Dialog e Região aria-live"]
    DOM --> SR["Enriquece ARIA (svgs, ícones, campos sem label, balões do chat, links externos)"]
    DOM --> OBS["MutationObserver monitora DOM dinâmico (novas respostas e listas)"]
    UI -- "Usuário altera opção" --> SAVE["Salva no localStorage + Atualiza UI + Anuncia em aria-live"]
    SAVE --> SYNC["Evento storage sincroniza demais abas abertas"]
```

---

## 2. Resumo do Escopo

### 2.1 Objetivo do Produto
O **InfoSUS** é um assistente conversacional (chatbot) voltado ao cidadão brasileiro para esclarecer dúvidas sobre serviços, direitos, deveres e regulação do **Sistema Único de Saúde (SUS)**, respondendo **exclusivamente** com base em documentos oficiais indexados (arquitetura RAG), com rastreabilidade de fontes e conformidade com a LGPD.

### 2.2 Escopo Funcional por Módulo

| Módulo | Capacidades Implementadas | Principais Arquivos |
|---|---|---|
| **Chat e RAG** | Recepção de perguntas (visitante ou autenticado), rate limiting, anonimização LGPD *fail-closed*, bloqueio determinístico fora de escopo (injeção/XSS/SQLi, linguagem ofensiva, pedidos clínicos/diagnóstico, perguntas ambíguas), busca híbrida (vetorial + textual com RRF), geração via LLM local (Ollama), validação rigorosa de citações `[n]` e exibição de fontes oficiais com link. | [views.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/views.py), [orquestrador.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/services/orquestrador.py), [escopo.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/services/escopo.py), [anonimizador.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/services/anonimizador.py), [recuperador.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/services/recuperador.py), [prompt.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/services/prompt.py), [llm_client.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/services/llm_client.py) |
| **Histórico e LGPD** | Isolamento por usuário autenticado ou sessão de visitante; migração das conversas da sessão ao entrar/cadastrar; listagem, reabertura e exclusão sob demanda (conversa única ou histórico completo); expurgo automático por retenção configurável (`INFOSUS_RETENCAO_DIAS`, padrão 90 dias). | [historico.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/services/historico.py), [models.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/models.py) |
| **Feedback de Utilidade** | Avaliação positiva ou negativa de respostas válidas, seleção de motivo (`nao_respondeu`, `incorreta`, `dificil`, `outro`) e comentário opcional que também passa pelo filtro de anonimização LGPD antes de ser persistido. | [views.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/chat/views.py#L98-L112) |
| **Contas e Permissões** | Cadastro (nome, e-mail, senha — sem coleta de CPF), login, logout, verificação de sessão (`/eu`), recuperação e redefinição de senha via e-mail com token de 1 h e limite de 3 pedidos/15 min; promoção e remoção de administradores pelo painel, com proteção aos administradores fixos do `.env` (`INFOSUS_ADMINS_INICIAIS`). | [views.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/accounts/views.py), [settings.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/core/settings.py) |
| **Dashboard Administrativo** | Indicadores por período (1 a 365 dias): total de perguntas, variação percentual frente ao período anterior, avaliações positivas/negativas, ranking de perguntas frequentes normalizadas, agrupamento em 10 tópicos temáticos do SUS (+ Outros), distribuição de motivos negativos e últimos 10 comentários anonimizados. | [views.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/dashboard/views.py), [topicos.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/dashboard/topicos.py) |
| **Gestão e Ingestão de Documentos** | Envio administrativo de PDFs/HTMLs (até 10 MB) mediante validação obrigatória de URL HTTPS oficial `.gov.br` e data de publicação (`dd/mm/aaaa`); extração via Docling/OCR, ofuscação de PII (`PHONE_NUMBER`, `BR_CPF`, `BR_CNS` com dígito verificador), *chunking* estruturado por seções/artigos/definições (350 tokens, sobreposição 40), embeddings `intfloat/multilingual-e5-small` (384 dimensões) e gravação transacional no `pgvector`. | [views.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/knowledge/views.py), [validacao.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/knowledge/services/validacao.py), [documentos.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/knowledge/services/documentos.py), [leitor.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/knowledge/services/leitor.py), [separador.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/knowledge/services/separador.py), [embeddings.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/knowledge/services/embeddings.py) |
| **Acessibilidade (Pacote Incremental)** | Painel lateral acessível em todas as 10 páginas com persistência em `localStorage` e sincronização entre abas: ajuste de tamanho de fonte (80% a 200% em 8 níveis), alto contraste (preto/branco com realces teal/âmbar), modo de leitura (coluna estreita sem elementos decorativos), maior espaçamento entre linhas/letras/palavras (WCAG 1.4.12), destaque de links, otimização para leitores de tela (foco reforçado, redução de movimento e anúncios `aria-live`), link "Pular para o conteúdo principal" e enriquecimento ARIA automático via `MutationObserver`. | [acessibilidade.js](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/js/acessibilidade.js), [acessibilidade.css](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/css/acessibilidade.css) |

### 2.3 Mapeamento de Telas (PT01–PT12 + Admin)

| Tela / Fluxo | Arquivo HTML | Público |
|---|---|---|
| **PT01** Tela inicial | `index.html` | Cidadão / Visitante |
| **PT02–PT07, PT12** Chat, carregamento, resposta com fontes, feedback, fora do escopo e bloqueio por limite | [chat.html](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/chat.html) | Cidadão / Visitante |
| **PT08** Login e Cadastro | `entrar.html`, `cadastrar.html` | Cidadão / Visitante |
| Recuperação e redefinição de senha | `recuperar.html`, `redefinir.html` | Cidadão |
| **PT09** Histórico de conversas e exclusão | `conversas.html` | Cidadão / Visitante |
| **PT10** Dashboard administrativo | [dashboard.html](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/admin/dashboard.html) | Administrador |
| **PT11** Envio e status de documentos oficiais | `admin/documentos.html` | Administrador |
| Gestão de usuários administradores | [usuarios.html](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/front-end/admin/usuarios.html) | Administrador |

### 2.4 Base Documental Inicial (`dados/manifestos/`)
1. **Carta dos Direitos e Deveres da Pessoa Usuária da Saúde** — Conselho Nacional de Saúde (2017, PDF).
2. **Carteira de Serviços da Atenção Primária à Saúde (CaSAPS)** — Versão População, Ministério da Saúde (2019, PDF).
3. **Portaria de Consolidação nº 3/2017** — Diretrizes para Organização da Rede de Atenção à Saúde do SUS (PDF).
4. **Portaria GM/MS nº 9.262/2025** — Política Nacional de Regulação em Saúde do SUS (HTML).

### 2.5 Regras de Negócio e Requisitos Não-Funcionais Identificados
- **RN01 / RN04 (Fidelidade e Citação Obrigatória)**: toda resposta exibida precisa citar ao menos um trecho válido recuperado da base oficial; caso contrário, converte-se em recusa padrão sem fontes.
- **RN02 / RF009 (LGPD *Fail-Closed* e Minimização)**: dados pessoais (`PERSON` com lista de exceção de termos do SUS, e-mail, telefone, CPF, CNS, CEP, endereço e relato clínico pessoal) são anonimizados antes da busca, do LLM e da gravação; qualquer falha do filtro interrompe a requisição com HTTP 503. Não há coleta de CPF no cadastro.
- **RN03 / RN05 (Proteção de Escopo)**: bloqueio determinístico anterior ao RAG para prompt injection, XSS/SQLi, linguagem ofensiva, pedidos de diagnóstico/prescrição individual e perguntas sem conteúdo mínimo.
- **RNF001 (Desempenho)**: busca aproximada via índice HNSW (`vector(384)`, cosseno) + índice GIN `tsvector('portuguese')`, `keep_alive` de 30 min no Ollama, teto de 300 tokens e `think: false`.
- **RNF004 (Limitação de Taxa)**: 10 perguntas por janela de 60 s (bloqueio de 15 s) por conta/sessão e endereço IP (`REMOTE_ADDR`); recuperação de senha limitada a 3 pedidos a cada 15 min.
- **RNF006 (Consistência Visual e Qualidade)**: validado por suíte `pytest` ([test_consistencia_visual.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/tests/test_consistencia_visual.py)) e CI (`.github/workflows/ci.yml`).

### 2.6 Fora de Escopo (Restrições Explícitas do Sistema)
- Diagnóstico médico individual, prescrição de medicamentos, posologia ou triagem clínica.
- Coleta de CPF ou prontuário no cadastro/autenticação.
- Envio de arquivos anexos pelo cidadão no chat.
- Ingestão de formatos além de `.pdf`, `.html`/`.htm` ou de fontes fora de HTTPS `.gov.br`.

---

## 3. Achados da Revisão Técnica

### 3.1 Pontos Positivos e Validação de Integração
- **Diff 100% cirúrgico**: a comparação entre `acessibilidade-infosus/front-end` e `InfoSUS-main/front-end` confirmou que os 10 arquivos `.html` são idênticos, variando **apenas** na adição da tag `<script src="js/acessibilidade.js">` (ou `../js/acessibilidade.js` em `admin/`), somada aos dois novos arquivos `css/acessibilidade.css` e `js/acessibilidade.js`.
- **Compatibilidade total com o CI e com o roteamento Django**:
  - A injeção dinâmica de `css/acessibilidade.css` por JS mantém uma única `<link rel="stylesheet" href="css/estilo.css">` no HTML estático, preservando todos os testes de [test_consistencia_visual.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/tests/test_consistencia_visual.py).
  - A regex de arquivos estáticos em [urls.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/core/urls.py#L40) já atende `css/acessibilidade.css` e `js/acessibilidade.js` sem necessidade de alterações no backend.
  - Todas as 10 páginas HTML possuem a landmark `<main>`, garantindo o funcionamento universal do atalho *"Pular para o conteúdo principal"*.

### 3.2 Pontos de Atenção e Melhorias Recomendadas

> [!WARNING]
> **1. Possível flash visual (FOUC) ao carregar com Alto Contraste ativo**
> Em [acessibilidade.js](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/js/acessibilidade.js#L330-L346), `aplicar()` roda imediatamente antes do `DOMContentLoaded` para evitar piscar, mas `carregarCss()` só é chamado dentro de `iniciar()` **após** o `DOMContentLoaded`. Chamar `carregarCss()` logo antes de aguardar `DOMContentLoaded` reduz o risco de flash visual na carga inicial.

> [!NOTE]
> **2. Possível anúncio duplicado em leitores de tela no chat**
> A área de mensagens em [chat.html](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/chat.html#L22) já possui `aria-live="polite"`. Quando o modo *"Otimizar para leitor de tela"* está ligado, o `MutationObserver` em [acessibilidade.js](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/js/acessibilidade.js#L313-L315) também dispara `"Nova resposta do InfoSUS"` na região auxiliar `.ia-aviso-sr` (`aria-live="polite"`), o que pode gerar leitura redundante em alguns leitores de tela (NVDA/VoiceOver).

> [!TIP]
> **3. Escalonamento de botões internos do painel de acessibilidade**
> A função `montarEscala()` ([acessibilidade.js](file:///C:/Users/josue/Documents/acessibilidade-infosus/front-end/js/acessibilidade.js#L43-L69)) reescreve todas as regras com `font-size` de `estilo.css` usando `!important`. Como o painel usa as classes `.btn` e `.link` vindas de `estilo.css`, em escalas altas (175%–200%) esses botões internos crescem dentro do painel fixo de `350px`. Isolar `.ia-painel .btn` e `.ia-painel .link` com `font-size` próprio em `acessibilidade.css` (ou excluir `.ia-painel` no seletor) mantém os controles sempre compactos.

> [!NOTE]
> **4. Pequenas inconsistências encontradas no repositório principal (`InfoSUS-main`)**
> - **Padronização de CSRF em [urls.py](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/core/urls.py#L38)**: a rota `api/documentos` (que aceita `POST`) não está envolvida no wrapper `protegida(...)` usado nas demais rotas mutáveis. Na prática, continua protegida porque `@permission_classes([IsAdminUser])` exige `SessionAuthentication` do DRF (que valida CSRF), mas padronizar com `protegida(documentos)` deixa a intenção explícita.
> - **Documentação defasada em [README.md](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/front-end/README.md#L58-L74)**: o arquivo ainda informa que "Usuários" aparece como *"em breve"*, embora [usuarios.html](file:///C:/Users/josue/Documents/InfoSUS-main/InfoSUS-main/front-end/admin/usuarios.html) e `/api/contas/usuarios` já estejam implementados; além disso, a tabela de endpoints lista apenas `arquivo` em `POST /documentos`, omitindo os campos obrigatórios `url` (HTTPS `.gov.br`) e `data_documento` (`dd/mm/aaaa`).
