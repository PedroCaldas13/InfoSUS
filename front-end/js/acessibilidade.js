// Painel de acessibilidade do InfoSUS (WCAG 2.2 AA / WAI-ARIA 1.2 / eMAG).
// Carrega o próprio CSS, aplica preferências em <html>, persiste em localStorage,
// adiciona atalho Alt+0, leitura em voz alta (pt-BR) nas respostas do assistente
// e enriquecimento ARIA dinâmico via MutationObserver.

(() => {
  "use strict";

  const CHAVE = "infosus.acessibilidade";
  const ESCALAS = [80, 90, 100, 115, 130, 150, 175, 200]; // % do tamanho original
  const PADRAO = { contraste: false, fonte: 2, leitura: false, espaco: false, links: false, leitor: false };

  const raiz = document.documentElement;
  const script = document.currentScript;

  // ---------- Preferências (respeita prefers-contrast quando não há escolha salva) ----------
  function carregar() {
    try {
      const bruto = localStorage.getItem(CHAVE);
      const salvo = bruto ? JSON.parse(bruto) : null;
      const p = { ...PADRAO };
      if (!salvo) {
        if (window.matchMedia && window.matchMedia("(prefers-contrast: more)").matches) {
          p.contraste = true;
        }
        return p;
      }
      for (const k of Object.keys(PADRAO)) if (typeof salvo[k] === typeof PADRAO[k]) p[k] = salvo[k];
      p.fonte = Math.min(Math.max(Math.round(p.fonte), 0), ESCALAS.length - 1);
      return p;
    } catch {
      return { ...PADRAO };
    }
  }
  function guardar() {
    try { localStorage.setItem(CHAVE, JSON.stringify(prefs)); } catch { /* modo privado */ }
  }
  let prefs = carregar();

  // ---------- CSS do painel (injetado imediatamente para evitar FOUC) ----------
  function carregarCss() {
    if (document.getElementById("ia-css")) return;
    const base = script && script.src ? script.src.replace(/js\/acessibilidade\.js.*$/, "") : "";
    const link = document.createElement("link");
    link.id = "ia-css";
    link.rel = "stylesheet";
    link.href = `${base}css/acessibilidade.css`;
    (document.head || raiz).appendChild(link);
  }

  // ---------- Aviso para leitores de tela ----------
  let regiaoAviso;
  function anunciar(texto) {
    if (!regiaoAviso) return;
    regiaoAviso.textContent = "";
    setTimeout(() => { regiaoAviso.textContent = texto; }, 60);
  }

  // ---------- Tamanho da fonte ----------
  // Escala regras de estilo.css por --ia-escala, mantendo o próprio .ia-painel estável.
  function montarEscala() {
    if (document.getElementById("ia-escala-fontes")) return;
    const folha = [...document.styleSheets].find((s) => (s.href || "").includes("estilo.css"));
    if (!folha) return;
    let regras;
    try { regras = folha.cssRules; } catch { return; }
    const gerar = (lista) => {
      let saida = "";
      for (const r of lista) {
        if (r.type === CSSRule.STYLE_RULE) {
          const tam = r.style.getPropertyValue("font-size");
          if (tam && /(px|rem|vw|vh|clamp)/.test(tam)) {
            saida += `${r.selectorText}{font-size:calc(${tam} * var(--ia-escala,1)) !important}\n`;
          }
        } else if (r.type === CSSRule.MEDIA_RULE) {
          const dentro = gerar(r.cssRules);
          if (dentro) saida += `@media ${r.media.mediaText}{\n${dentro}}\n`;
        }
      }
      return saida;
    };
    const css = gerar(regras);
    if (!css) return;
    const el = document.createElement("style");
    el.id = "ia-escala-fontes";
    el.textContent = css;
    document.head.appendChild(el);
  }

  // ---------- Aplicação das preferências ----------
  function aplicar() {
    raiz.classList.toggle("ia-contraste", prefs.contraste);
    raiz.classList.toggle("ia-leitura", prefs.leitura);
    raiz.classList.toggle("ia-espaco", prefs.espaco);
    raiz.classList.toggle("ia-links", prefs.links);
    raiz.classList.toggle("ia-leitor", prefs.leitor);
    raiz.style.setProperty("--ia-escala", String(ESCALAS[prefs.fonte] / 100));
    atualizarPainel();
  }

  // ---------- Leitura em voz alta (Web Speech API pt-BR) ----------
  const SUPORTA_VOZ = typeof window !== "undefined" && "speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined";
  const ICONE_SOM = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"/></svg>';
  const ICONE_PARAR = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>';
  let botaoFalando = null;

  function textoParaLeitura(balao) {
    const clone = balao.cloneNode(true);
    clone.querySelectorAll(".ia-acoes-msg, .hora, .sr, .cit").forEach((el) => el.remove());
    return (clone.textContent || "").replace(/\s+/g, " ").trim();
  }

  function pararLeitura(silencioso = false) {
    if (SUPORTA_VOZ) window.speechSynthesis.cancel();
    if (botaoFalando) {
      botaoFalando.setAttribute("aria-pressed", "false");
      botaoFalando.innerHTML = `${ICONE_SOM}<span>Ouvir resposta</span>`;
      botaoFalando = null;
      if (!silencioso) anunciar("Leitura interrompida");
    }
  }

  function alternarLeitura(balao, btn) {
    if (!SUPORTA_VOZ) return;
    if (botaoFalando === btn) {
      pararLeitura(false);
      return;
    }
    pararLeitura(true);
    const texto = textoParaLeitura(balao);
    if (!texto) return;
    const fala = new SpeechSynthesisUtterance(texto);
    fala.lang = "pt-BR";
    const vozes = window.speechSynthesis.getVoices();
    const vozPt = vozes.find((v) => /^pt[-_]BR/i.test(v.lang)) || vozes.find((v) => /^pt/i.test(v.lang));
    if (vozPt) fala.voice = vozPt;

    botaoFalando = btn;
    btn.setAttribute("aria-pressed", "true");
    btn.innerHTML = `${ICONE_PARAR}<span>Parar leitura</span>`;
    fala.onend = () => {
      if (botaoFalando === btn) {
        btn.setAttribute("aria-pressed", "false");
        btn.innerHTML = `${ICONE_SOM}<span>Ouvir resposta</span>`;
        botaoFalando = null;
      }
    };
    fala.onerror = fala.onend;
    window.speechSynthesis.speak(fala);
  }

  function adicionarBotaoOuvir(balao) {
    if (!SUPORTA_VOZ || balao.querySelector(".ia-ouvir")) return;
    if (balao.closest(".previa")) return; // na prévia curta de conversas, evita poluir
    const barra = document.createElement("div");
    barra.className = "ia-acoes-msg";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "ia-ouvir";
    btn.setAttribute("aria-pressed", "false");
    btn.innerHTML = `${ICONE_SOM}<span>Ouvir resposta</span>`;
    btn.addEventListener("click", () => alternarLeitura(balao, btn));
    barra.appendChild(btn);
    const hora = balao.querySelector(":scope > .hora");
    if (hora) {
      hora.style.marginTop = "0";
      barra.appendChild(hora);
    }
    balao.appendChild(barra);
  }

  // ---------- Painel ----------
  const OPCOES = [
    { id: "contraste", nome: "Alto contraste", ajuda: "Fundo preto e textos claros (contraste >= 7:1)", msg: "Alto contraste" },
    { id: "leitura", nome: "Modo de leitura", ajuda: "Coluna estreita, sem elementos decorativos", msg: "Modo de leitura" },
    { id: "espaco", nome: "Maior espaçamento entre linhas", ajuda: "Amplia linhas, letras, palavras e parágrafos", msg: "Maior espaçamento entre linhas" },
    { id: "links", nome: "Destaque de links", ajuda: "Links sublinhados, em negrito e com contorno", msg: "Destaque de links" },
    { id: "leitor", nome: "Otimizar para leitor de tela", ajuda: "Foco reforçado, sem animações e anúncios de status", msg: "Otimização para leitor de tela" },
  ];

  const ICONE_ACESSO = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="4.5" r="1.8"/><path d="M5 8.5l7 1.5 7-1.5M12 10v4.5M12 14.5l-3 6M12 14.5l3 6"/></svg>';
  const ICONE_FECHAR = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  let botao, painel, backdrop, titulo, saidaFonte, btnMenos, btnMais, btnPadraoFonte;
  const chaves = {};

  function focaveisDoPainel() {
    return [...painel.querySelectorAll('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')];
  }

  function montarPainel() {
    const ancoraTopo = document.body.firstChild;

    // 1. Link para pular direto ao conteúdo (1º foco da página)
    const principal = document.querySelector("main") || document.querySelector('[role="main"]');
    if (principal) {
      if (!principal.id) principal.id = "conteudo-principal";
      if (!principal.hasAttribute("tabindex")) principal.setAttribute("tabindex", "-1");
      const pular = document.createElement("a");
      pular.className = "ia-pular";
      pular.href = `#${principal.id}`;
      pular.textContent = "Pular para o conteúdo principal";
      pular.addEventListener("click", (ev) => { ev.preventDefault(); principal.focus(); principal.scrollIntoView(); });
      document.body.insertBefore(pular, ancoraTopo);
    }

    // 2. Região de avisos para leitores de tela
    regiaoAviso = document.createElement("div");
    regiaoAviso.className = "ia-aviso-sr";
    regiaoAviso.setAttribute("role", "status");
    regiaoAviso.setAttribute("aria-live", "polite");
    regiaoAviso.setAttribute("aria-atomic", "true");
    document.body.appendChild(regiaoAviso);

    // 3. Botão e painel inseridos no início da ordem de foco (padrão eMAG)
    botao = document.createElement("button");
    botao.type = "button";
    botao.className = "ia-botao";
    botao.setAttribute("aria-label", "Abrir painel de acessibilidade (Alt + 0)");
    botao.setAttribute("aria-haspopup", "dialog");
    botao.setAttribute("aria-expanded", "false");
    botao.setAttribute("aria-controls", "ia-painel");
    botao.title = "Acessibilidade (Alt + 0)";
    botao.innerHTML = ICONE_ACESSO;

    backdrop = document.createElement("div");
    backdrop.className = "ia-backdrop";
    backdrop.hidden = true;
    backdrop.addEventListener("click", () => fechar(true));

    painel = document.createElement("section");
    painel.id = "ia-painel";
    painel.className = "ia-painel";
    painel.hidden = true;
    painel.setAttribute("role", "dialog");
    painel.setAttribute("aria-modal", "true");
    painel.setAttribute("aria-labelledby", "ia-titulo");

    painel.innerHTML = `
      <div class="ia-cabeca">
        <h2 id="ia-titulo" tabindex="-1">Acessibilidade</h2>
        <button type="button" class="ia-fechar" aria-label="Fechar painel de acessibilidade">${ICONE_FECHAR}</button>
      </div>
      <div class="ia-corpo">
        <fieldset class="ia-grupo">
          <legend>Tamanho da fonte</legend>
          <div class="ia-fonte">
            <button type="button" class="btn btn-contorno" data-fonte="menos" aria-label="Diminuir fonte">A−</button>
            <output aria-live="polite" id="ia-fonte-valor"></output>
            <button type="button" class="btn btn-contorno" data-fonte="mais" aria-label="Aumentar fonte">A+</button>
          </div>
          <button type="button" class="link" data-fonte="padrao" style="margin-top:8px">Voltar ao tamanho padrão</button>
        </fieldset>
        <div class="ia-opcoes" style="display:grid;gap:10px"></div>
      </div>
      <div class="ia-rodape">
        <button type="button" class="btn btn-contorno btn-largo" data-restaurar>Restaurar padrões</button>
        <p class="ia-nota">Atalho: <kbd>Alt</kbd> + <kbd>0</kbd> abre ou fecha este painel. Preferências salvas neste navegador para todas as telas do InfoSUS.</p>
      </div>`;

    const lista = painel.querySelector(".ia-opcoes");
    for (const o of OPCOES) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "ia-opcao";
      b.setAttribute("role", "switch");
      b.setAttribute("aria-checked", "false");
      b.dataset.opcao = o.id;
      b.innerHTML = `<span class="ia-opcao-texto"><b>${o.nome}</b><small>${o.ajuda}</small></span><span class="ia-chave" aria-hidden="true"></span>`;
      b.addEventListener("click", () => alternar(o));
      lista.appendChild(b);
      chaves[o.id] = b;
    }

    titulo = painel.querySelector("#ia-titulo");
    saidaFonte = painel.querySelector("#ia-fonte-valor");
    btnMenos = painel.querySelector('[data-fonte="menos"]');
    btnMais = painel.querySelector('[data-fonte="mais"]');
    btnPadraoFonte = painel.querySelector('[data-fonte="padrao"]');

    btnMenos.addEventListener("click", () => mudarFonte(prefs.fonte - 1));
    btnMais.addEventListener("click", () => mudarFonte(prefs.fonte + 1));
    btnPadraoFonte.addEventListener("click", () => mudarFonte(PADRAO.fonte));
    painel.querySelector("[data-restaurar]").addEventListener("click", restaurar);
    painel.querySelector(".ia-fechar").addEventListener("click", () => fechar(true));

    botao.addEventListener("click", () => (painel.hidden ? abrir() : fechar(true)));

    // Focus trap dentro do painel quando aberto
    painel.addEventListener("keydown", (ev) => {
      if (ev.key !== "Tab" || painel.hidden) return;
      const itens = focaveisDoPainel();
      if (!itens.length) return;
      const primeiro = itens[0];
      const ultimo = itens[itens.length - 1];
      if (ev.shiftKey && (document.activeElement === primeiro || document.activeElement === titulo)) {
        ev.preventDefault();
        ultimo.focus();
      } else if (!ev.shiftKey && document.activeElement === ultimo) {
        ev.preventDefault();
        primeiro.focus();
      }
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && !painel.hidden) {
        ev.preventDefault();
        fechar(true);
      } else if (ev.altKey && !ev.ctrlKey && !ev.metaKey && ev.key === "0") {
        ev.preventDefault();
        if (painel.hidden) abrir(); else fechar(true);
      }
    });

    document.body.insertBefore(botao, ancoraTopo);
    document.body.insertBefore(backdrop, ancoraTopo);
    document.body.insertBefore(painel, ancoraTopo);
  }

  function abrir() {
    painel.hidden = false;
    backdrop.hidden = false;
    botao.setAttribute("aria-expanded", "true");
    botao.setAttribute("aria-label", "Fechar painel de acessibilidade (Alt + 0)");
    titulo.focus();
  }
  function fechar(devolverFoco) {
    painel.hidden = true;
    backdrop.hidden = true;
    botao.setAttribute("aria-expanded", "false");
    botao.setAttribute("aria-label", "Abrir painel de acessibilidade (Alt + 0)");
    if (devolverFoco) botao.focus();
  }

  function alternar(opcao) {
    prefs[opcao.id] = !prefs[opcao.id];
    guardar();
    aplicar();
    anunciar(`${opcao.msg} ${prefs[opcao.id] ? "ativado" : "desativado"}`);
  }
  function mudarFonte(indice) {
    prefs.fonte = Math.min(Math.max(indice, 0), ESCALAS.length - 1);
    guardar();
    aplicar();
    anunciar(`Tamanho da fonte: ${ESCALAS[prefs.fonte]} por cento`);
  }
  function restaurar() {
    prefs = { ...PADRAO };
    guardar();
    aplicar();
    anunciar("Preferências de acessibilidade restauradas para o padrão");
  }

  function atualizarPainel() {
    if (!painel) return;
    for (const o of OPCOES) chaves[o.id].setAttribute("aria-checked", String(prefs[o.id]));
    saidaFonte.textContent = `${ESCALAS[prefs.fonte]}%`;
    btnMenos.disabled = prefs.fonte === 0;
    btnMais.disabled = prefs.fonte === ESCALAS.length - 1;
    btnPadraoFonte.disabled = prefs.fonte === PADRAO.fonte;
  }

  // ---------- Compatibilidade com leitores de tela ----------
  function nomeAcessivel(el) {
    return (el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") || el.textContent || "").trim()
      || (el.querySelector("img[alt]:not([alt=''])") ? "ok" : "");
  }

  function melhorarLeitorDeTela(contexto) {
    const ctx = contexto && contexto.querySelectorAll ? contexto : document;

    // ícones e imagens decorativas
    ctx.querySelectorAll("svg:not([aria-hidden]), i[data-icone]:not([aria-hidden])").forEach((el) => {
      if (el.closest(".ia-painel, .ia-botao")) return;
      el.setAttribute("aria-hidden", "true");
      if (el.tagName.toLowerCase() === "svg") el.setAttribute("focusable", "false");
    });
    ctx.querySelectorAll("img:not([alt])").forEach((img) => img.setAttribute("alt", ""));

    // botões e links só com ícone
    ctx.querySelectorAll("button, a[href], [role='button']").forEach((el) => {
      if (el.closest(".ia-painel, .ia-botao") || nomeAcessivel(el)) return;
      const nome = el.getAttribute("title") || el.dataset.rotulo || el.dataset.icone
        || (el.querySelector("[data-icone]") || {}).dataset?.icone;
      if (nome) el.setAttribute("aria-label", String(nome).replace(/-/g, " "));
    });

    // campos sem rótulo
    ctx.querySelectorAll("input:not([type=hidden]):not([type=submit]), textarea, select").forEach((el) => {
      if (el.closest(".ia-painel") || el.getAttribute("aria-label") || el.getAttribute("aria-labelledby")) return;
      if (el.labels && el.labels.length) return;
      const nome = el.getAttribute("placeholder") || el.getAttribute("title") || el.name;
      if (nome) el.setAttribute("aria-label", nome);
    });

    // campos obrigatórios
    ctx.querySelectorAll("input[required], textarea[required], select[required]").forEach((el) => {
      if (!el.hasAttribute("aria-required")) el.setAttribute("aria-required", "true");
    });

    // mensagens do chat identificadas por autor + botão "Ouvir resposta"
    ctx.querySelectorAll(".balao-bot").forEach((el) => {
      if (!el.hasAttribute("role")) {
        el.setAttribute("role", "article");
        el.setAttribute("aria-label", "Resposta do InfoSUS");
      }
      adicionarBotaoOuvir(el);
    });
    ctx.querySelectorAll(".balao-usuario:not([role])").forEach((el) => {
      el.setAttribute("role", "article");
      el.setAttribute("aria-label", "Sua pergunta");
    });

    // links que abrem em nova aba (só adiciona aviso se o texto ainda não informar)
    ctx.querySelectorAll('a[target="_blank"]:not([data-ia-nova])').forEach((a) => {
      a.setAttribute("data-ia-nova", "1");
      const texto = (a.textContent || "").trim();
      if (!a.getAttribute("aria-label") && !/nova aba/i.test(texto)) {
        a.setAttribute("aria-label", `${texto || "Link"} (abre em nova aba)`);
      }
    });
  }

  // Observa conteúdo inserido dinamicamente (respostas do chat, listas, tabelas)
  function observar() {
    let fila = new Set();
    let agendado = false;
    const processar = () => {
      agendado = false;
      const itens = [...fila];
      fila = new Set();
      itens.forEach((n) => {
        if (!n.isConnected) return;
        melhorarLeitorDeTela(n);
        // Só anuncia se o balão NÃO estiver dentro de uma região que já tem aria-live (evita duplicidade)
        if (prefs.leitor && n.matches && (n.matches(".balao-bot") || n.querySelector(".balao-bot"))
            && !n.querySelector(".girando") && !n.closest("[aria-live]")) {
          anunciar("Nova resposta do InfoSUS");
        }
      });
    };
    new MutationObserver((muts) => {
      for (const m of muts) {
        m.addedNodes.forEach((n) => {
          if (n.nodeType !== 1 || n.closest(".ia-painel, .ia-botao, .ia-backdrop, .ia-aviso-sr, .ia-acoes-msg")) return;
          fila.add(n);
        });
      }
      if (fila.size && !agendado) { agendado = true; setTimeout(processar, 80); }
    }).observe(document.body, { childList: true, subtree: true });
  }

  // ---------- Início ----------
  function iniciar() {
    carregarCss();
    montarEscala();
    montarPainel();
    aplicar();
    melhorarLeitorDeTela(document);
    observar();
    window.addEventListener("storage", (ev) => {
      if (ev.key === CHAVE) { prefs = carregar(); aplicar(); }
    });
    window.addEventListener("beforeunload", () => pararLeitura(true));
  }

  // Carrega CSS e aplica classes imediatamente (evita flash visual / FOUC)
  carregarCss();
  aplicar();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();
