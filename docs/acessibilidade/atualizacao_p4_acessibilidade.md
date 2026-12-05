# Atualizações para o Documento P4 — Acessibilidade (InfoSUS)

Este guia traz os textos e linhas de tabela **prontos para copiar e colar** em cada seção do documento **P4 — Produto Final, Implantação, Demonstração e Defesa Técnica (Equipe P10)**, incorporando integralmente as alterações de acessibilidade implementadas no front-end e atribuindo a responsabilidade na **Seção 12** a **Vitor Gabriel da Silva Ferreira**.

---

## Controle do documento — Base normativa e referências (pág. 2)

Adicionar a seguinte linha na tabela **Base normativa e referências**:

| Fonte | Aplicação no P4 |
|---|---|
| WCAG 2.2 (Nível AA) / WAI-ARIA 1.2 / eMAG | Diretrizes de acessibilidade digital aplicadas ao front-end (contraste, navegação por teclado, leitores de tela, leitura em voz alta e painel de acessibilidade). |

---

## 1. Resumo executivo do produto final (pág. 4)

Substituir o trecho de escopo no parágrafo único (ou acrescentar ao final da lista de entregas):

> O produto entregue inclui acesso sem login (ou conta sem CPF), anonimização LGPD fail-closed, bloqueio prévio de escopo/clínico/XSS/SQLi, rate limit (sessão e IP), histórico excluível (90 dias), feedback, painel Top 10 por tópico, upload de PDF/HTML e **módulo transversal de acessibilidade digital (WCAG 2.2 AA / WAI-ARIA 1.2 / eMAG) integrado às 10 telas do front-end** (painel persistente com atalho `Alt + 0`, alto contraste >= 7:1, ajuste de fonte de 80% a 200%, modo de leitura, espaçamento WCAG 1.4.12, destaque de links, leitura em voz alta das respostas em `pt-BR` e navegação completa por teclado/leitores de tela).

### 1.1 Estado final do produto (págs. 4–5)

Atualizar as linhas correspondentes da tabela:

| Dimensão | Acréscimo sugerido na coluna "Situação final" | Acréscimo em "Evidência principal" |
|---|---|---|
| **Escopo/MVP** | Acrescentar ao final dos entregues: `+ módulo de acessibilidade digital (WCAG 2.2 AA / eMAG) nas 10 telas com painel persistente (Alt + 0), alto contraste, zoom 80%–200%, leitura em voz alta (pt-BR), foco gerenciado e adequação a leitores de tela.` | `front-end/js/acessibilidade.js, front-end/css/acessibilidade.css, front-end/css/estilo.css.` |
| **Requisitos prioritários** | Atualizar trecho de RNF002/RNF006: `RNF006 atendido nas 10 telas (incluindo admin/usuarios.html e módulo de acessibilidade); RNF002 parcialmente atendido (fluxo web e adequações técnicas WCAG 2.2 AA / eMAG implementados e verificados no navegador; teste empírico externo com >= 10 usuários pendente).` | `tests/test_consistencia_visual.py, tests/test_fonte.py, front-end/.` |
| **Implementação** | Acrescentar ao final: `e integração + auditoria corretiva de acessibilidade nas 10 páginas HTML, estilo.css e scripts cliente (painel acessível, leitura em voz alta pt-BR, contraste AA/AAA, menu mobile com inert/Esc e preservação de foco).` | `front-end/js/acessibilidade.js, front-end/css/acessibilidade.css, front-end/js/*.js.` |
| **Testes/qualidade** | Acrescentar ao final: `Validação estática das 10 páginas HTML (regras de test_consistencia_visual.py, h1 único, landmarks), sintaxe JS (node --check), test_fonte.py e verificação funcional/visual de acessibilidade no navegador (0 erros de console).` | `tests/test_consistencia_visual.py, tests/test_fonte.py, verificação em navegador.` |

---

## 1.2 Principais mudanças desde o P3 (pág. 7)

Adicionar nova linha **`M-P4-07`** ao final da tabela:

| ID | Mudança | Motivação | Impacto | Artefatos atualizados |
|---|---|---|---|---|
| **M-P4-07** | Integração do módulo de acessibilidade (`acessibilidade.js` e `acessibilidade.css`) nas 10 telas e adequação WCAG 2.2 AA / WAI-ARIA 1.2 / eMAG: leitura em voz alta das respostas (`pt-BR` via Web Speech API), painel no topo da ordem de foco com atalho `Alt + 0` e *focus trap*, correção de contraste >= 4,5:1 no tema padrão e >= 7:1 no alto contraste (incluindo `.modal-claro`, `.dica-ubs` e `forced-colors`), alvos >= 44×44px, menu mobile com `inert`/`Esc`, preservação de foco em listas/filtros/tabelas, links de fonte legíveis e eliminação de ruído em `aria-live`. | Ampliar a inclusão digital para o público-alvo do SUS (idosos, baixa visão, deficiência motora, usuários de teclado e leitores de tela) mantendo compatibilidade estrita com a folha de estilo única (`test_consistencia_visual.py`) e sem alterar o backend. | Acessibilidade e navegabilidade elevadas nas 10 telas com preferências persistidas em `localStorage` e sincronizadas entre abas; 0 erros de console e 100% de compatibilidade com `test_consistencia_visual.py` e `test_fonte.py`. | `front-end/js/acessibilidade.js`, `front-end/css/acessibilidade.css`, `front-end/css/estilo.css`, 10 páginas `.html` (`front-end/` e `front-end/admin/`), `front-end/js/{api,chat,conversas,dashboard,documentos,entrar,fonte,senha,usuarios}.js`. |

---

## 2. Produto final e escopo entregue

### 2.1 Funcionalidades demonstráveis (pág. 9)

Adicionar nova linha ao final da tabela **2.1**:

| ID requisito / história | Funcionalidade | Critério de aceite | Status | Evidência |
|---|---|---|---|---|
| **RNF002, RNF006, OBJ03** | Módulo de acessibilidade digital (WCAG 2.2 AA / WAI-ARIA 1.2 / eMAG) nas 10 telas: painel persistente (`Alt + 0`) com alto contraste (>= 7:1), zoom de fonte (80%–200%), modo leitura, espaçamento de texto (WCAG 1.4.12), destaque de links, otimização para leitor de tela, botão **"Ouvir resposta"** (`pt-BR`), skip-link e navegação completa por teclado. | Preferências salvas em `localStorage` (`infosus.acessibilidade`) e sincronizadas entre abas; contraste >= 4,5:1 no tema padrão e >= 7:1 no alto contraste (incluindo modais claros); alvos >= 44×44px; 10 páginas com `<h1>` único, landmarks válidas, foco preservado em listas/filtros, zero FOUC e 0 erros de console. | Atendido (implementação, validação automatizada e verificação no navegador; teste empírico externo com >= 10 usuários pendente em Q05) | `front-end/js/acessibilidade.js`, `front-end/css/acessibilidade.css`, `front-end/css/estilo.css`, 10 páginas `.html`, `front-end/js/*.js`, `tests/test_consistencia_visual.py`, `tests/test_fonte.py`. |

---

## 3. Arquitetura final e decisões consolidadas

### 3.1 Arquitetura implementada (pág. 11)

Adicionar um bullet na lista de módulos da seção 3.1:

- `front-end/`: interface web estática em HTML/CSS/JS sem build (10 telas: PT01–PT12 + gestão de usuários), camada de cliente `js/api.js` (API DRF + modo demonstração offline) e **camada transversal de acessibilidade** (`js/acessibilidade.js` + `css/acessibilidade.css`) com carregamento dinâmico de estilos sem FOUC, `MutationObserver` para enriquecimento ARIA dinâmico, persistência em `localStorage` sincronizada entre abas e leitura em voz alta nativa (`speechSynthesis` em `pt-BR`).

### 3.2 Decisões arquiteturais alteradas após o P3 (pág. 13)

Adicionar nova linha à tabela **3.2**:

| ADR/Decisão | Mudança realizada | Motivação | Consequência | Evidência |
|---|---|---|---|---|
| **ADR08 (Front-end, consistência visual e acessibilidade)** | Integração de módulo transversal de acessibilidade (`acessibilidade.js` com injeção imediata de `acessibilidade.css`, escala dinâmica de fontes isolando o próprio painel e Web Speech API em `pt-BR`) somada a adequações WCAG 2.2 AA em `estilo.css`, nas 10 telas HTML e nos scripts de UI. | Cumprir boas práticas de acessibilidade (WCAG 2.2 AA / WAI-ARIA 1.2 / eMAG) sem introduzir frameworks/build e preservando a regra de folha de estilo estática única (`css/estilo.css`) validada por `test_consistencia_visual.py`. | Acessibilidade homogênea em todas as telas sem alterações no backend/API; suporte nativo a `prefers-contrast: more` e `forced-colors` (Windows); testes automatizados de consistência visual e fontes mantidos 100% verdes. | `front-end/js/acessibilidade.js`, `front-end/css/acessibilidade.css`, `front-end/css/estilo.css`, `tests/test_consistencia_visual.py`, `tests/test_fonte.py`. |

---

## 4. Qualidade final do produto

### 4.1 Atributos de qualidade prioritários (pág. 16)

Atualizar a linha **`CQ-06 / RNF002 / OBJ03`** (Usabilidade):

| ASR / cenário | Atributo | Medida/critério | Resultado final | Conclusão | Evidência |
|---|---|---|---|---|---|
| **CQ-06 / RNF002 / OBJ03** | Usabilidade e Acessibilidade | >= 90% de >= 10 usuários concluem 1ª pergunta em <= 2 interações sem erro; conformidade técnica WCAG 2.2 AA / eMAG na interface web. | Telas PT01–PT12 e gestão de usuários (10 páginas) integradas em fluxo direto (`index.html -> chat.html`), acrescidas de painel de acessibilidade (`Alt + 0`), leitura em voz alta `pt-BR`, contraste >= 4,5:1 (tema padrão) e >= 7:1 (alto contraste), alvos >= 44px, menu mobile com `inert`/`Esc` e preservação de foco verificados no navegador (0 erros de console). Ensaio empírico com >= 10 usuários externos permanece pendente. | Pendente / Parcialmente atendido (adequação técnica de usabilidade/acessibilidade concluída e verificada no navegador; ensaio externo Q05 pendente). | `front-end/` (10 páginas `.html`, `css/estilo.css`, `css/acessibilidade.css`, `js/acessibilidade.js`, `js/*.js`), `tests/test_consistencia_visual.py`, Apêndice C.3/C.5 do P1. |

---

## 5. Testes e verificação final

### 5.1 Síntese da estratégia de testes (pág. 18)

Complementar a linha **`Sistema/API/UI`**:

- **Objetivo:** acrescentar `e validar acessibilidade WCAG 2.2 AA / eMAG nas telas web (navegação por teclado, alto contraste, zoom de fonte, leitura em voz alta, foco e persistência).`
- **Quantidade/escopo:** acrescentar `validação estática das 10 páginas HTML (regras de test_consistencia_visual.py + h1 único + landmarks), node --check em todos os arquivos JS, test_fonte.py (Node) e verificação interativa no navegador em index.html, chat.html?tela=PT04, conversas.html e admin/dashboard.html.`
- **Resultado:** acrescentar `10/10 páginas aprovadas, todos os scripts JS válidos em node --check, 0 erros de console no navegador; skip-link, Alt+0, alto contraste (inclusive .modal-claro), zoom 130%, botão "Ouvir resposta", fonte legível e preservação de foco validados.`

### 5.2 Defeitos relevantes encontrados (pág. 20)

Adicionar a linha **`DEF-08`** ao final da tabela **5.2**:

| ID | Defeito | Severidade | Situação | Correção/decisão | Evidência |
|---|---|---|---|---|---|
| **DEF-08** | Auditoria de acessibilidade do front-end detectou: (1) contraste < 4,5:1 em `--texto-3`, `.modal-claro .btn-primario`, `.btn-perigo-solido` e `.status-processando`; (2) bordas brancas invisíveis em `.modal-claro` no modo Alto Contraste e FOUC no carregamento de `acessibilidade.css`; (3) perda de foco ao re-renderizar listas/filtros (`conversas.js`, `dashboard.js`, `usuarios.js`) e após avaliar resposta (`chat.js`); (4) menu mobile oculto ainda focável por teclado; (5) ausência de `<h1>` em `chat.html`, `<header>`/`<footer>` dentro de `<main>` em `index.html`, foco invisível no upload (`documentos.html`) e anúncios excessivos/duplicados em `aria-live`. | Alta (barreira WCAG 2.2 AA) | Resolvido | Paleta ajustada para >= 4,5:1 e sobrescritas completas em `html.ia-contraste` (>= 7:1); carregamento imediato de `acessibilidade.css`; isolamento de fonte dentro de `.ia-painel`; `inert`/`Esc`/backdrop no menu mobile; restauração explícita de foco após re-render e modais; correção de landmarks/`<h1>`/`<caption>`/`:focus-within`; limpeza de `aria-live` e links legíveis de fonte. | `front-end/css/estilo.css`, `front-end/css/acessibilidade.css`, `front-end/js/{acessibilidade,api,chat,conversas,dashboard,documentos,entrar,fonte,senha,usuarios}.js`, 10 páginas `.html`, verificação em navegador. |

---

## 7.3 Plano de demonstração (Demo Day) (pág. 23)

Incluir a etapa abaixo na tabela do **Plano de demonstração**:

| Etapa da demo | O que será demonstrado | Requisito/ASR relacionado | Evidência esperada | Responsável |
|---|---|---|---|---|
| **Acessibilidade e inclusão digital (WCAG 2.2 AA / eMAG)** | Navegação por teclado (`Tab` exibindo *"Pular para o conteúdo principal"* e botão de acessibilidade; atalho `Alt + 0`), ativação de **Alto Contraste** + zoom de fonte (130%–200%), abertura de modal de feedback em alto contraste sem perda de bordas, botão **"Ouvir resposta"** (`pt-BR`), link legível de fonte oficial e persistência automática das preferências ao navegar entre `chat.html`, `conversas.html` e `admin/dashboard.html` preservando foco. | RNF002, RNF006, ADR08, OBJ03 | Painel responsivo e proporcional mesmo em zoom elevado, modais e avisos legíveis em alto contraste, leitura em voz alta funcional, foco preservado em listas/filtros e preferências mantidas entre telas sem erros de console. | **Vitor Gabriel da Silva Ferreira** |

---

## 8. Rastreabilidade final (pág. 25)

Atualizar as linhas **`RNF002 / CQ-06`** e **`RNF006`** na tabela de rastreabilidade:

| Req./ASR | Objetivo/driver | Decisão/arquitetura | Módulo/código | Teste | Evidência final | Status |
|---|---|---|---|---|---|---|
| **RNF002 / CQ-06** | OBJ03 (Usabilidade e Acessibilidade) | C1, C2, ADR08 | `front-end/` (10 páginas `.html`, `js/api.js`, `js/acessibilidade.js`, `css/acessibilidade.css`, `css/estilo.css`, `js/{chat,conversas,dashboard,documentos,entrar,fonte,senha,usuarios}.js`) | `test_api.py`, `test_consistencia_visual.py`, `test_fonte.py`, `node --check`, verificação em navegador | Fluxo funcional <= 2 cliques + painel WCAG 2.2 AA/eMAG, contraste AA/AAA, voz `pt-BR` e navegação por teclado validados no navegador; ensaio externo Q05 (>= 10 usuários) pendente. | Pendente / Parcial (técnico/UI atendido; ensaio externo Q05 pendente) |
| **RNF006** | OBJ03 (Usabilidade e Consistência Visual) | ADR08 | `front-end/css/estilo.css`, `front-end/css/acessibilidade.css`, `front-end/js/acessibilidade.js` e as **10 páginas HTML** (`index`, `chat`, `conversas`, `entrar`, `cadastrar`, `recuperar`, `redefinir`, `admin/dashboard`, `admin/documentos`, `admin/usuarios`) | `test_consistencia_visual.py` | Todas as 10 páginas usam a folha estática única `css/estilo.css`, sem `<style>` embutido, com `acessibilidade.js` integrado, `<h1>` único e landmarks válidas, verificado no `pytest` e no navegador. | Atendido |

---

## 9. Limitações, débitos técnicos e riscos residuais (pág. 27)

Complementar a linha **`DT-REM-02 (Q05 / LQD-04)`**:

- **Descrição:** acrescentar `Embora as adequações técnicas de usabilidade e acessibilidade (WCAG 2.2 AA / eMAG) tenham sido implementadas e verificadas em navegador, o protocolo empírico com >= 10 participantes externos (incluindo testes com usuários reais de tecnologias assistivas como NVDA/VoiceOver) não foi aplicado no prazo.`
- **Tratamento futuro:** acrescentar `Incluir avaliação com usuários de leitores de tela reais, avaliar integração opcional do widget oficial VLibras (LBI/eMAG) e adicionar auditoria automatizada axe-core (Playwright) ao CI.`

---

## 10. Avaliação dos objetivos e resultados do projeto (pág. 28)

### Tabela 10 — Linha `OBJ03`
- **Resultado alcançado:** `Fluxo web implementado permitindo chegar ao chat em 1 clique e enviar pergunta em 2 interações, acrescido de módulo de acessibilidade digital (WCAG 2.2 AA / eMAG) nas 10 telas (alto contraste, zoom 80%–200%, leitura em voz alta em pt-BR, navegação por teclado e adequação a leitores de tela); sem teste empírico externo com >= 10 usuários.`

### 10.1 Valor entregue ao usuário/stakeholder (pág. 28)
Acrescentar ao final da frase voltada ao cidadão (`STK01, STK05`):

> Além disso, o sistema incorpora um módulo completo de acessibilidade digital (painel persistente com atalho `Alt + 0`, alto contraste >= 7:1, ampliação de fonte até 200%, modo de leitura, navegação total por teclado e botão **"Ouvir resposta"** em português), ampliando o acesso autônomo a cidadãos idosos, pessoas com baixa visão ou dificuldades de leitura.

---

## 12. Participação da equipe e defesa técnica (pág. 30)

Preencher a linha de **Vitor Gabriel da Silva Ferreira** (corrigindo a capitalização de `GAbriel` para `Gabriel`):

| Integrante | Principais responsabilidades | Evidências de contribuição | Aspectos que deve dominar na defesa |
|---|---|---|---|
| **Vitor Gabriel da Silva Ferreira** | Concepção, implementação, auditoria técnica e integração do módulo transversal de acessibilidade digital (**WCAG 2.2 AA**, **WAI-ARIA 1.2** e **eMAG**) no front-end do InfoSUS em todas as 10 telas (públicas e administrativas), sem alterar o backend nem quebrar a folha única `estilo.css`. Desenvolvimento do painel persistente (`localStorage` + sincronização entre abas, atalho `Alt + 0`, ordem de foco no topo, *focus trap*, detecção de `prefers-contrast: more`, suporte a `forced-colors` e eliminação de FOUC) e da leitura em voz alta das respostas do assistente (`speechSynthesis` em `pt-BR`). Adequações estruturais de interface e contraste: elevação de contraste para >= 4,5:1 no tema padrão e >= 7:1 no alto contraste (incluindo `.modal-claro`, `.dica-ubs` e `.avaliar`), alvos clicáveis >= `44×44px`, foco visível robusto (`:focus-visible` e `:focus-within`), menu mobile acessível (`inert`, backdrop e `Esc`), preservação de foco após re-renderização de listas/filtros/tabelas/modais, correção de landmarks/`<h1>`/`<caption>`, links legíveis de fonte oficial e eliminação de ruído/duplicidade em `aria-live`. | `front-end/js/acessibilidade.js`, `front-end/css/acessibilidade.css`, `front-end/css/estilo.css`; atualização das 10 páginas HTML (`index`, `chat`, `conversas`, `entrar`, `cadastrar`, `recuperar`, `redefinir`, `admin/dashboard`, `admin/documentos`, `admin/usuarios`); ajustes nos scripts cliente (`front-end/js/{api,chat,conversas,dashboard,documentos,entrar,fonte,senha,usuarios}.js`); pacote sincronizado em `acessibilidade-infosus/front-end/`; validação das 10 páginas contra `test_consistencia_visual.py`, `node --check`, `test_fonte.py` e verificação visual/funcional em navegador (0 erros de console). | Diretrizes **WCAG 2.2 AA**, **WAI-ARIA 1.2** e **eMAG** aplicadas ao contexto do SUS (razões de contraste >= 4,5:1 e >= 7:1, tamanho mínimo de alvo >= 44px, landmarks, hierarquia de títulos, gestão de foco, `aria-live`, `aria-pressed`, `aria-describedby` e `inert`); arquitetura e funcionamento interno de `acessibilidade.js` (injeção dinâmica de `acessibilidade.css` preservando `test_consistencia_visual.py`, escala de fontes via `CSSRule` com isolamento do painel, `MutationObserver`, evento `storage` e Web Speech API em `pt-BR`); defeitos reais corrigidos (`DEF-08`: FOUC, bordas invisíveis em modal claro sob alto contraste, perda de foco em re-renders, drawer mobile focável e spam em `aria-live`); condução da demonstração prática de acessibilidade no Demo Day. |

---

## 13. Uso de Inteligência Artificial (pág. 31)

Adicionar nova linha à tabela da **Seção 13**:

| Atividade/artefato | Ferramenta (se aplicável) | Como a IA foi utilizada | Validação humana realizada | Resultado/ajuste |
|---|---|---|---|---|
| Auditoria de acessibilidade (WCAG 2.2 AA / WAI-ARIA / eMAG), evolução do painel de acessibilidade e adequações semânticas/visuais nas 10 telas do front-end | Antigravity / Gemini, em sessão assistida com acesso ao código local e navegador | A IA revisou os 10 arquivos `.html`, `estilo.css`, `acessibilidade.css/js` e os scripts cliente; identificou falhas de contraste (< 4,5:1), quebras de `.modal-claro` no alto contraste, FOUC, perda de foco em listas/filtros/modais, drawer mobile focável, ausência de `<h1>` no chat e ruído em `aria-live`; auxiliou na implementação das correções e do botão *"Ouvir resposta"* (`pt-BR`), preservando a compatibilidade com `test_consistencia_visual.py` e `test_fonte.py`. | Revisão dos arquivos alterados, execução de validação estática das 10 telas contra as regras de `test_consistencia_visual.py`, `node --check` em todos os arquivos JS, execução dos testes de `test_fonte.py` e verificação interativa no navegador (`Tab`, `Alt + 0`, alto contraste, zoom 130%, modais, botão *"Ouvir resposta"*, persistência entre telas e preservação de foco), confirmando 0 erros de console. | Módulo de acessibilidade integrado às 10 páginas sem quebrar nenhum teste de consistência visual ou de fontes; defeitos catalogados em `DEF-08` resolvidos e demonstrados ao vivo no navegador. |

---

## 15. Referências e fontes (pág. 33)

Adicionar os itens de acessibilidade na lista de referências do P4:

1. W3C — *Web Content Accessibility Guidelines (WCAG) 2.2*. W3C Recommendation, 5 out. 2023. Disponível em: https://www.w3.org/TR/WCAG22/
2. W3C — *Accessible Rich Internet Applications (WAI-ARIA) 1.2*. W3C Recommendation, 6 jun. 2023. Disponível em: https://www.w3.org/TR/wai-aria-1.2/
3. BRASIL. Ministério da Gestão e da Inovação em Serviços Públicos. *eMAG — Modelo de Acessibilidade em Governo Eletrônico (versão 3.1)*. Disponível em: https://emag.governoeletronico.gov.br/
4. MDN Web Docs — *Web Speech API (`SpeechSynthesis`)* e *CSS Media Features (`prefers-contrast`, `forced-colors`, `prefers-reduced-motion`)*. Disponível em: https://developer.mozilla.org/
