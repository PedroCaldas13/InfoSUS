// Barra lateral das conversas (chat e página de conversas): Nova conversa, Buscar,
// Fixadas, Recentes, menu "…" de cada conversa (fixar, renomear, excluir) e a conta
// no rodapé. Pode ficar aberta ou recolhida (só ícones); o navegador lembra a escolha.
// No celular vira uma gaveta que abre por cima da tela.

const InfoSUSLateral = (() => {
  const CHAVE_FECHADA = "infosus_lateral_fechada";
  const MOVEL = window.matchMedia("(max-width: 860px)");
  const pasta = location.pathname.includes("/admin/") ? "../" : "";

  let conversas = [];
  let atual = new URLSearchParams(location.search).get("conversa");
  let termo = "";
  let carregou = false;
  const ouvintes = [];

  const $ = (id) => document.getElementById(id);
  const lerFechada = () => { try { return localStorage.getItem(CHAVE_FECHADA) === "1"; } catch { return false; } };
  const gravarFechada = (v) => { try { localStorage.setItem(CHAVE_FECHADA, v ? "1" : "0"); } catch { /* sem storage */ } };

  // ---------- abrir / recolher ----------
  function aplicarEstado() {
    const app = $("app");
    if (!app) return;
    const fechada = !MOVEL.matches && lerFechada();
    app.dataset.lateral = fechada ? "fechada" : "aberta";
    document.querySelectorAll("[data-alternar-lateral]").forEach((b) => {
      b.setAttribute("aria-expanded", String(!fechada));
      b.setAttribute("aria-label", fechada ? "Abrir barra lateral" : "Fechar barra lateral");
      b.title = fechada ? "Abrir barra lateral" : "Fechar barra lateral";
    });
  }

  function alternar() {
    if (MOVEL.matches) { fecharGaveta(); return; }
    gravarFechada(!lerFechada());
    aplicarEstado();
  }

  function abrir() {
    if (MOVEL.matches) {
      $("app").classList.add("gaveta-aberta");
      document.querySelectorAll("[data-abrir-lateral]").forEach((b) => b.setAttribute("aria-expanded", "true"));
    } else if (lerFechada()) {
      gravarFechada(false);
      aplicarEstado();
    }
  }

  function fecharGaveta() {
    $("app").classList.remove("gaveta-aberta");
    document.querySelectorAll("[data-abrir-lateral]").forEach((b) => b.setAttribute("aria-expanded", "false"));
  }

  // ---------- listas ----------
  function combina(c) {
    if (!termo) return true;
    if (c.titulo.toLowerCase().includes(termo)) return true;
    return (c.mensagens || []).some((m) => (m.texto || m.resposta || "").toLowerCase().includes(termo));
  }

  function itemHtml(c) {
    const ativa = c.id === atual;
    return `
      <li class="lc-conversa${ativa ? " ativa" : ""}">
        <a href="${pasta}chat.html?conversa=${encodeURIComponent(c.id)}" title="${escaparHtml(c.titulo)}"${ativa ? ' aria-current="page"' : ""}>${escaparHtml(c.titulo)}</a>
        <button class="btn-icone lc-mais" type="button" data-menu="${escaparHtml(c.id)}" aria-haspopup="menu"
          aria-label="Opções da conversa ${escaparHtml(c.titulo)}">${icone("reticencias")}</button>
      </li>`;
  }

  function secao(titulo, itens) {
    if (!itens.length) return "";
    return `<section class="lc-secao"><h2 class="lc-titulo">${titulo}</h2><ul class="lc-lista">${itens.map(itemHtml).join("")}</ul></section>`;
  }

  function desenhar() {
    const area = $("lc-listas");
    if (area) {
      const visiveis = conversas.filter(combina);
      if (!carregou) area.innerHTML = '<p class="lc-vazio">Carregando conversas...</p>';
      else if (!conversas.length) area.innerHTML = '<p class="lc-vazio">Suas conversas aparecem aqui.</p>';
      else if (!visiveis.length) area.innerHTML = '<p class="lc-vazio">Nenhuma conversa encontrada.</p>';
      else area.innerHTML = secao("Fixadas", visiveis.filter((c) => c.fixada)) + secao("Recentes", visiveis.filter((c) => !c.fixada));
    }
    ouvintes.forEach((f) => f(conversas));
  }

  function ordenar(lista) {
    return [...lista].sort((a, b) => (b.atualizada || "").localeCompare(a.atualizada || ""));
  }

  let pedido = 0; // só a resposta do pedido mais recente vale (evita lista velha sobrescrever a nova)

  async function recarregar() {
    const meu = ++pedido;
    try {
      const lista = await InfoSUSApi.listarConversas();
      if (meu !== pedido) return;
      conversas = ordenar(lista.map((c) => ({
        ...c, fixada: !!c.fixada, titulo: textoAmigavel(c.titulo),
        mensagens: (c.mensagens || []).map((m) => (m.texto ? { ...m, texto: textoAmigavel(m.texto) } : m)),
      })));
      carregou = true;
    } catch {
      if (meu !== pedido) return;
      carregou = true;
      const area = $("lc-listas");
      if (area) area.innerHTML = '<p class="lc-vazio">Não foi possível carregar as conversas.</p>';
      ouvintes.forEach((f) => f(null)); // null = falhou ao carregar
      return;
    }
    desenhar();
  }

  // ---------- busca ----------
  function mostrarBusca() {
    abrir();
    const caixa = $("lc-busca");
    caixa.classList.remove("oculto");
    $("lc-buscar").setAttribute("aria-expanded", "true");
    $("lc-campo-busca").focus();
  }

  function esconderBusca() {
    $("lc-busca").classList.add("oculto");
    $("lc-buscar").setAttribute("aria-expanded", "false");
    $("lc-campo-busca").value = "";
    termo = "";
    desenhar();
  }

  // ---------- menu "…" de cada conversa ----------
  let menu = null;
  let menuDe = null;

  function criarMenu() {
    menu = document.createElement("div");
    menu.className = "menu-flutuante oculto";
    menu.setAttribute("role", "menu");
    menu.addEventListener("click", (e) => {
      const b = e.target.closest("[data-acao]");
      if (!b) return;
      const id = menuDe;
      fecharMenu();
      if (b.dataset.acao === "fixar") fixar(id);
      else if (b.dataset.acao === "renomear") renomear(id);
      else if (b.dataset.acao === "excluir") excluir(id);
    });
    menu.addEventListener("keydown", (e) => {
      const itens = [...menu.querySelectorAll("button")];
      const i = itens.indexOf(document.activeElement);
      if (e.key === "ArrowDown") { e.preventDefault(); itens[(i + 1) % itens.length].focus(); }
      if (e.key === "ArrowUp") { e.preventDefault(); itens[(i - 1 + itens.length) % itens.length].focus(); }
    });
    document.body.append(menu);
    document.addEventListener("click", (e) => {
      if (!menu.classList.contains("oculto") && !menu.contains(e.target) && !e.target.closest("[data-menu]")) fecharMenu();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !menu.classList.contains("oculto")) fecharMenu(true);
    });
    window.addEventListener("resize", () => fecharMenu());
    window.addEventListener("scroll", () => fecharMenu(), true);
  }

  let botaoDoMenu = null;

  function abrirMenu(botao, id) {
    if (!menu) criarMenu();
    if (menuDe === id && !menu.classList.contains("oculto")) { fecharMenu(); return; }
    const c = conversas.find((x) => x.id === id);
    if (!c) return;
    menuDe = id;
    botaoDoMenu = botao;
    menu.innerHTML = `
      <button type="button" role="menuitem" data-acao="fixar">${icone("pino")}${c.fixada ? "Desafixar" : "Fixar"}</button>
      <button type="button" role="menuitem" data-acao="renomear">${icone("lapis")}Renomear</button>
      <button type="button" role="menuitem" data-acao="excluir" class="perigo">${icone("lixeira")}Excluir</button>`;
    menu.classList.remove("oculto");
    const r = botao.getBoundingClientRect();
    const largura = menu.offsetWidth;
    const altura = menu.offsetHeight;
    const esquerda = Math.min(r.right - 8, window.innerWidth - largura - 8);
    const topo = r.bottom + 4 + altura > window.innerHeight ? r.top - altura - 4 : r.bottom + 4;
    menu.style.left = `${Math.max(8, esquerda)}px`;
    menu.style.top = `${Math.max(8, topo)}px`;
    botao.setAttribute("aria-expanded", "true");
    menu.querySelector("button").focus({ preventScroll: true });
  }

  function fecharMenu(devolverFoco = false) {
    if (!menu || menu.classList.contains("oculto")) return;
    menu.classList.add("oculto");
    if (botaoDoMenu) {
      botaoDoMenu.setAttribute("aria-expanded", "false");
      if (devolverFoco) botaoDoMenu.focus();
    }
    menuDe = null;
  }

  // ---------- ações ----------
  function avisar(texto) {
    let aviso = $("lc-aviso");
    if (!aviso) {
      aviso = document.createElement("div");
      aviso.id = "lc-aviso";
      aviso.className = "toast";
      aviso.setAttribute("role", "status");
      document.body.append(aviso);
    }
    aviso.textContent = texto;
    aviso.classList.add("visivel");
    clearTimeout(avisar.timer);
    avisar.timer = setTimeout(() => aviso.classList.remove("visivel"), 3200);
  }

  async function fixar(id) {
    const c = conversas.find((x) => x.id === id);
    if (!c) return;
    try {
      const r = await InfoSUSApi.fixarConversa(id, !c.fixada);
      c.fixada = !!r.fixada;
      desenhar();
      avisar(c.fixada ? "Conversa fixada no topo." : "Conversa desafixada.");
    } catch { avisar("Não foi possível alterar a conversa. Tente de novo."); }
  }

  function dialogo(id, html) {
    let d = $(id);
    if (!d) {
      d = document.createElement("dialog");
      d.id = id;
      d.innerHTML = html;
      document.body.append(d);
      d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    }
    return d;
  }

  function renomear(id) {
    const c = conversas.find((x) => x.id === id);
    if (!c) return;
    const d = dialogo("lc-renomear", `
      <form class="modal modal-escuro" method="dialog">
        <header><div><h2>Renomear conversa</h2><p>O novo nome aparece só para você.</p></div></header>
        <div>
          <label class="rotulo" for="lc-novo-titulo">Nome</label>
          <input class="campo" id="lc-novo-titulo" maxlength="100" required>
          <p class="erro" id="lc-erro-titulo" role="alert"></p>
        </div>
        <div class="acoes">
          <button class="btn btn-contorno" value="cancelar" formnovalidate>Cancelar</button>
          <button class="btn btn-primario" value="salvar">Salvar</button>
        </div>
      </form>`);
    const campo = d.querySelector("#lc-novo-titulo");
    const erro = d.querySelector("#lc-erro-titulo");
    campo.value = c.titulo;
    erro.textContent = "";
    d.returnValue = "";
    d.addEventListener("close", async () => {
      const novo = campo.value.trim();
      if (d.returnValue !== "salvar" || !novo || novo === c.titulo) return;
      try {
        const r = await InfoSUSApi.renomearConversa(id, novo);
        c.titulo = r.titulo;
        desenhar();
        document.dispatchEvent(new CustomEvent("infosus:conversa-renomeada", { detail: c }));
      } catch (e) { avisar(mensagemDoServidor(e, "Não foi possível renomear. Tente de novo.")); }
    }, { once: true });
    d.showModal();
    campo.select();
  }

  function confirmarExclusao(titulo, texto, rotulo) {
    const d = dialogo("lc-excluir", `
      <form class="modal modal-claro" method="dialog">
        <h2 id="lc-excluir-titulo"></h2>
        <p id="lc-excluir-texto"></p>
        <div class="acoes">
          <button class="btn btn-contorno" value="cancelar" autofocus>Cancelar</button>
          <button class="btn btn-perigo-solido" value="confirmar" id="lc-excluir-confirmar"></button>
        </div>
      </form>`);
    d.querySelector("#lc-excluir-titulo").textContent = titulo;
    d.querySelector("#lc-excluir-texto").textContent = texto;
    d.querySelector("#lc-excluir-confirmar").textContent = rotulo;
    d.returnValue = "";
    return new Promise((resolver) => {
      d.addEventListener("close", () => resolver(d.returnValue === "confirmar"), { once: true });
      d.showModal();
    });
  }

  async function excluir(id) {
    const c = conversas.find((x) => x.id === id);
    if (!c) return;
    const ok = await confirmarExclusao("Excluir conversa?", `“${c.titulo}” será apagada de vez. Isso não pode ser desfeito.`, "Excluir");
    if (!ok) return;
    try {
      await InfoSUSApi.excluirConversa(id);
      conversas = conversas.filter((x) => x.id !== id);
      if (id === atual) { location.href = `${pasta}chat.html`; return; }
      desenhar();
      avisar("Conversa excluída.");
    } catch { avisar("Não foi possível excluir. Tente de novo."); }
  }

  // ---------- conta no rodapé: menu com Configurações, Painel (admin) e Sair ----------
  let usuarioAtual = null;
  let menuConta = null;

  function desenharConta(usuario) {
    usuarioAtual = usuario;
    const area = $("lc-conta");
    if (!area) return;
    fecharMenuConta();
    if (!usuario) {
      area.innerHTML = `
        <a class="lc-item lc-entrar" href="${pasta}entrar.html" title="Entrar ou cadastrar">${icone("usuario")}<span>Entrar / Cadastrar</span></a>`;
      return;
    }
    const nome = usuario.nome || usuario.email || "Conta";
    area.innerHTML = `
      <button class="lc-usuario" type="button" id="lc-botao-conta" aria-haspopup="menu" aria-expanded="false"
        aria-label="Conta de ${escaparHtml(nome)}: abrir menu" title="${escaparHtml(nome)}">
        <span class="lc-avatar" aria-hidden="true">${escaparHtml(nome.trim().charAt(0).toUpperCase())}</span>
        <span class="lc-nome"><strong>${escaparHtml(nome)}</strong>${usuario.admin ? "<small>Administrador</small>" : "<small>Conta pessoal</small>"}</span>
        ${icone("baixo", "icone lc-seta")}
      </button>`;
  }

  function abrirMenuConta(botao) {
    if (!menuConta) {
      menuConta = document.createElement("div");
      menuConta.className = "menu-flutuante menu-conta oculto";
      menuConta.setAttribute("role", "menu");
      menuConta.addEventListener("click", async (e) => {
        if (!e.target.closest("[data-sair-conta]")) return;
        await InfoSUSApi.sair();
        location.href = `${pasta}index.html`;
      });
      menuConta.addEventListener("keydown", (e) => {
        const itens = [...menuConta.querySelectorAll("a, button")];
        const i = itens.indexOf(document.activeElement);
        if (e.key === "ArrowDown") { e.preventDefault(); itens[(i + 1) % itens.length].focus(); }
        if (e.key === "ArrowUp") { e.preventDefault(); itens[(i - 1 + itens.length) % itens.length].focus(); }
      });
      document.body.append(menuConta);
      document.addEventListener("click", (e) => {
        if (!menuConta.classList.contains("oculto") && !menuConta.contains(e.target) && !e.target.closest("#lc-botao-conta")) fecharMenuConta();
      });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") fecharMenuConta(true); });
      window.addEventListener("resize", () => fecharMenuConta());
    }
    if (!menuConta.classList.contains("oculto")) { fecharMenuConta(); return; }
    const u = usuarioAtual || {};
    menuConta.innerHTML = `
      <div class="menu-cabeca">${escaparHtml(u.email || u.nome || "")}</div>
      <a role="menuitem" href="${pasta}configuracoes.html">${icone("engrenagem")}Configurações</a>
      ${u.admin ? `<a role="menuitem" href="${pasta}admin/dashboard.html">${icone("painel")}Painel administrativo</a>` : ""}
      <hr>
      <button type="button" role="menuitem" data-sair-conta>${icone("sair")}Sair</button>`;
    menuConta.classList.remove("oculto");
    const r = botao.getBoundingClientRect();
    const recolhida = $("app").dataset.lateral === "fechada" && !MOVEL.matches;
    const largura = recolhida ? 240 : Math.max(r.width, 220);
    menuConta.style.width = `${largura}px`;
    menuConta.style.left = `${recolhida ? r.right + 8 : r.left}px`;
    menuConta.style.top = `${Math.max(8, (recolhida ? r.bottom : r.top - 6) - menuConta.offsetHeight)}px`;
    botao.setAttribute("aria-expanded", "true");
    menuConta.querySelector("a").focus({ preventScroll: true });
  }

  function fecharMenuConta(devolverFoco = false) {
    if (!menuConta || menuConta.classList.contains("oculto")) return;
    menuConta.classList.add("oculto");
    const botao = $("lc-botao-conta");
    if (botao) {
      botao.setAttribute("aria-expanded", "false");
      if (devolverFoco) botao.focus();
    }
  }

  // ---------- início ----------
  function iniciar() {
    if (!$("lateral-chat")) return;
    aplicarEstado();
    MOVEL.addEventListener("change", () => { fecharGaveta(); aplicarEstado(); });

    document.addEventListener("click", (e) => {
      if (e.target.closest("[data-alternar-lateral]")) alternar();
      else if (e.target.closest("[data-abrir-lateral]")) abrir();
      else if (e.target.closest("[data-fechar-lateral]")) fecharGaveta();
      const conta = e.target.closest("#lc-botao-conta");
      if (conta) abrirMenuConta(conta);
      const mais = e.target.closest("[data-menu]");
      if (mais) { e.preventDefault(); abrirMenu(mais, mais.dataset.menu); }
      // no celular, escolher uma conversa fecha a gaveta
      if (MOVEL.matches && e.target.closest(".lc-conversa a, .lc-nova")) fecharGaveta();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && $("app").classList.contains("gaveta-aberta")) fecharGaveta();
    });

    $("lc-buscar").addEventListener("click", () => {
      if ($("lc-busca").classList.contains("oculto") || $("app").dataset.lateral === "fechada") mostrarBusca();
      else esconderBusca();
    });
    $("lc-campo-busca").addEventListener("input", (e) => { termo = e.target.value.trim().toLowerCase(); desenhar(); });
    $("lc-campo-busca").addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); esconderBusca(); } });

    desenharConta(InfoSUSApi.usuario());
    InfoSUSApi.sincronizarUsuario().then(desenharConta).catch(() => {});
    document.addEventListener("infosus:conta-alterada", () => desenharConta(InfoSUSApi.usuario()));
    desenhar();
    recarregar();
  }

  document.addEventListener("DOMContentLoaded", iniciar);

  return {
    recarregar,
    abrirMenu,
    confirmarExclusao,
    conversas: () => conversas,
    carregou: () => carregou,
    definirAtual(id) { atual = id; desenhar(); },
    aoAtualizar(funcao) { ouvintes.push(funcao); },
  };
})();
