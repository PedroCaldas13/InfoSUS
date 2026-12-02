# Front-end do InfoSUS

HTML, CSS e JavaScript puros, sem build. Segue o protótipo das telas PT01–PT12.

| Tela | Arquivo |
|---|---|
| PT01 Tela inicial | `index.html` |
| PT02 Entrada da pergunta, PT03 Processamento, PT04 Resposta + fonte, PT05/PT06 Feedback, PT07 Fora do escopo, PT12 Limite | `chat.html` + `js/chat.js` |
| PT08 Login e Cadastro | `entrar.html` (login) e `cadastrar.html` (cadastro), ambos com `js/entrar.js` |
| Recuperação de senha | `recuperar.html` (pede o link por e-mail) e `redefinir.html` (senha nova), ambos com `js/senha.js` |
| PT09 Lista de conversas | `conversas.html` + `js/conversas.js` |
| PT10 Dashboard administrativo | `admin/dashboard.html` + `js/dashboard.js` |
| PT11 Envio de documentos | `admin/documentos.html` + `js/documentos.js` |

Estilo único em `css/estilo.css` (cores em variáveis no `:root`); ícones em `js/icones.js`.

## Rodar

No uso normal integrado ao backend, rode o Django na raiz do repositório (`python manage.py runserver`)
e acesse `http://localhost:8000`.

Para testar apenas o front-end estático (modo demonstração, deixando `INFOSUS_API_URL = ""` em `js/config.js`):

```bash
cd front-end
python -m http.server 8080
# abra http://localhost:8080
```

Para mostrar uma tela específica do protótipo (apresentação, prints): `chat.html?tela=PT03`
(também `PT04`, `PT05`, `PT06`, `PT07`, `PT12`).

## Modo demonstração × backend

Por padrão, `js/config.js` aponta `window.INFOSUS_API_URL = "/api"` para a API Django/DRF servida na mesma origem.
Se `INFOSUS_API_URL` ficar vazio (`""`), o `js/api.js` **simula** tudo no navegador:
respostas, limite (10 perguntas por minuto; quem passa espera 15 s), histórico, login, indicadores e documentos.
Nenhum dado sai do computador. Uma faixa amarela no topo avisa que é demonstração.

O front espera estes endpoints (JSON; sessão por cookie e CSRF em mutações):

| Método e caminho | Envia | Recebe |
|---|---|---|
| `POST /chat/perguntar` | `{pergunta, conversa_id}` | `{tipo: "resposta", id, conversa_id, resposta, fontes: [{numeros, titulo, descricao, url}]}` ou `{tipo: "fora_escopo", motivo: "clinica"/"injecao"/"ofensiva"/"ambigua"/"sem_base"}` (sem resposta nem fontes); **429** `{esperar_s}` no limite |
| `POST /chat/feedback` | `{resposta_id, util, motivo, comentario}` | `{ok}` |
| `GET /chat/conversas` | — | `[{id, titulo, atualizada, mensagens}]` |
| `GET /chat/conversas/<id>` | — | `{id, titulo, mensagens: [{autor: "usuario"/"bot", texto ou resposta, fontes, quando}]}` |
| `DELETE /chat/conversas/<id>` | — | `{ok, removidas}` (exclui uma conversa do próprio usuário/sessão; **404** se não pertence ao solicitante) |
| `DELETE /chat/conversas` | — | `{ok, removidas}` (exclui todo o histórico do solicitante — LGPD/ADR04) |
| `POST /contas/entrar` | `{login, senha}` (e-mail do usuário) | `{nome, email, admin}`; **401** se inválido |
| `POST /contas/cadastrar` | `{nome, email, senha}` (sem coleta de CPF, conforme RN02/LGPD) | `{nome, email, admin}`; **409** se já existe |
| `POST /contas/sair` | — | — |
| `GET /contas/eu` | — | `{nome, email, admin}`; **401** se ninguém está logado |
| `POST /contas/recuperar` | `{email}` | `{ok}` sempre (não revela se o e-mail tem conta); **429** `{esperar_s}` após 3 pedidos em 15 min |
| `POST /contas/redefinir` | `{uid, token, senha}` (do link do e-mail, vale 1 h) | `{ok}`; **400** se o link é inválido ou expirou |
| `GET /painel/indicadores?dias=7` | — | `{total_perguntas, variacao_percentual, avaliacoes_positivas, avaliacoes_negativas, perguntas_frequentes: [{tema, quantidade}]}` |
| `GET /documentos` | — | `[{id, nome, enviado: "aaaa-mm-dd", status: "processando"/"indexado"/"erro"}]` |
| `POST /documentos` | `multipart` com `arquivo` | o documento criado |

`fontes` segue o `agrupar_fontes` do `chat/services/orquestrador.py`: os `[n]` da resposta
viram links para o cartão da fonte com aquele número.

## Decisões

- **Histórico**: visitante vê as conversas da sessão do navegador; ao entrar ou se cadastrar,
  essas conversas passam para a conta e ficam disponíveis em qualquer aparelho. Cada conversa pode ser
  excluída sob demanda em `conversas.html` e expira automaticamente após `INFOSUS_RETENCAO_DIAS` (padrão: 90 dias).

- **Sem coleta de CPF no cadastro/login**: segue o princípio da minimização de dados da LGPD (RN02 do P1 e UC-04 do P2).
- **Sem anexo no campo de pergunta** (o clipe do protótipo): o aviso pede para não compartilhar
  dados pessoais, e o RAG só responde sobre documentos indexados.
- **Upload aceita PDF e HTML** (o protótipo cita DOCX e TXT): são os formatos que o
  `knowledge/services/leitor.py` converte hoje.
- **Perfil e Usuários** aparecem no menu como "em breve".
