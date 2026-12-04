// Camada de acesso ao backend.
// Enquanto INFOSUS_API_URL não estiver definida (js/config.js), tudo roda em
// MODO DEMONSTRAÇÃO: respostas, indicadores e documentos são simulados aqui,
// e nada sai do navegador. O contrato esperado do backend está no README.

const InfoSUSApi = (() => {
  const BASE = (window.INFOSUS_API_URL || "").replace(/\/$/, "");
  const DEMO = !BASE;

  // ---------- armazenamento local (sessão/demonstração) ----------
  const memoria = {};
  const guardar = {
    ler(chave, padrao) {
      try {
        const v = localStorage.getItem(chave);
        return v ? JSON.parse(v) : padrao;
      } catch { return chave in memoria ? memoria[chave] : padrao; }
    },
    gravar(chave, valor) {
      memoria[chave] = valor;
      try { localStorage.setItem(chave, JSON.stringify(valor)); } catch { /* sem storage */ }
    },
    apagar(chave) {
      delete memoria[chave];
      try { localStorage.removeItem(chave); } catch { /* sem storage */ }
    },
  };

  async function http(metodo, caminho, corpo) {
    const opcoes = { method: metodo, credentials: "include", headers: {} };
    if (metodo !== "GET") opcoes.headers["X-CSRFToken"] = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || "";
    if (corpo instanceof FormData) opcoes.body = corpo;
    else if (corpo !== undefined) {
      opcoes.headers["Content-Type"] = "application/json";
      opcoes.body = JSON.stringify(corpo);
    }
    const r = await fetch(BASE + caminho, opcoes);
    const dados = await r.json().catch(() => ({}));
    if (!r.ok) {
      const erro = new Error(dados.erro || `Erro ${r.status}`);
      erro.status = r.status;
      erro.dados = dados;
      throw erro;
    }
    return dados;
  }

  const esperar = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const novoId = () => Math.random().toString(36).slice(2, 10);

  // ---------- simulação ----------
  // Mesmo padrão de chat/services/limitador.py: 10 perguntas por minuto, 15 s de bloqueio.
  const LIMITE_DEMO = 10;
  const JANELA_DEMO_S = 60;
  const BLOQUEIO_DEMO_S = 15;

  const FONTE_LEI_8080 = {
    numeros: [1],
    titulo: "Lei nº 8.080/1990 – Lei Orgânica da Saúde",
    descricao: "Documento oficial do Ministério da Saúde",
    url: "https://www.planalto.gov.br/ccivil_03/leis/l8080.htm",
  };

  const RESPOSTAS_DEMO = [
    {
      chaves: ["direito", "paciente"],
      resposta:
        "Como paciente do SUS, você tem direito a atendimento integral, humanizado e igualitário, conforme a Constituição Federal e a Lei Orgânica da Saúde [1]. Isso inclui acesso a consultas, exames, tratamentos, medicamentos e ações de prevenção e promoção da saúde.",
      fontes: [FONTE_LEI_8080],
    },
    {
      chaves: ["princípio", "principio", "universal", "integral"],
      resposta:
        "Os princípios do SUS incluem a universalidade do acesso, a integralidade da assistência e a igualdade no atendimento, sem preconceitos ou privilégios [1].",
      fontes: [FONTE_LEI_8080],
    },
  ];

  const FORA_DO_ESCOPO = ["sintoma", "diagnóst", "diagnost", "dor de", "remédio para", "remedio para", "tratar minha", "estou com", "receita de", "futebol", "capital d"];

  function simularResposta(pergunta) {
    const p = pergunta.toLowerCase();
    if (FORA_DO_ESCOPO.some((t) => p.includes(t))) {
      return { tipo: "fora_escopo" };
    }
    const achada = RESPOSTAS_DEMO.find((r) => r.chaves.some((c) => p.includes(c)));
    if (achada) return { tipo: "resposta", resposta: achada.resposta, fontes: achada.fontes };
    return {
      tipo: "resposta",
      resposta:
        "Esta é uma resposta de demonstração: o front-end ainda não está ligado ao servidor do InfoSUS. Quando estiver, a resposta virá dos documentos oficiais indexados, com a fonte citada abaixo [1].",
      fontes: [FONTE_LEI_8080],
    };
  }

  function controlarLimiteDemo() {
    const agora = Date.now() / 1000;
    const bloqueio = guardar.ler("infosus_demo_bloqueio", 0);
    if (agora - bloqueio < BLOQUEIO_DEMO_S) return Math.ceil(BLOQUEIO_DEMO_S - (agora - bloqueio));
    const marcas = guardar.ler("infosus_demo_marcas", []).filter((t) => agora - t < JANELA_DEMO_S);
    if (marcas.length >= LIMITE_DEMO) {
      guardar.gravar("infosus_demo_bloqueio", agora);
      guardar.gravar("infosus_demo_marcas", []);
      return BLOQUEIO_DEMO_S;
    }
    marcas.push(agora);
    guardar.gravar("infosus_demo_marcas", marcas);
    return 0;
  }

  function salvarNaConversa(conversaId, pergunta, resultado) {
    const conversas = guardar.ler("infosus_conversas", []);
    let conversa = conversas.find((c) => c.id === conversaId);
    if (!conversa) {
      conversa = { id: conversaId, titulo: pergunta.slice(0, 48), mensagens: [] };
      conversas.unshift(conversa);
    }
    const quando = new Date().toISOString();
    conversa.atualizada = quando;
    conversa.mensagens.push({ autor: "usuario", texto: pergunta, quando });
    conversa.mensagens.push({ autor: "bot", quando, ...resultado });
    guardar.gravar("infosus_conversas", conversas);
  }

  function conversasExemplo() {
    const dia = 24 * 3600 * 1000;
    const base = Date.now();
    const perguntas = [
      ["Direitos do paciente no SUS", "Quais são os meus direitos como paciente do SUS?", 0],
      ["Medicamentos gratuitos", "Como consigo medicamentos gratuitos pelo SUS?", dia],
      ["Agendamento de consultas", "Como agendo uma consulta na UBS?", 2 * dia],
      ["Vacinas do SUS", "Quais vacinas o SUS oferece para adultos?", 4 * dia],
      ["Exames laboratoriais", "Como faço exames de sangue pelo SUS?", 6 * dia],
    ];
    return perguntas.map(([titulo, pergunta, atras]) => {
      const quando = new Date(base - atras).toISOString();
      return {
        id: novoId(), titulo, atualizada: quando,
        mensagens: [
          { autor: "usuario", texto: pergunta, quando },
          { autor: "bot", quando, ...simularResposta(pergunta) },
        ],
      };
    });
  }

  const USUARIOS_DEMO = [
    { id: 1, nome: "Pedro", email: "pedro@exemplo.com", admin: true, fixo: true, voce: true, cadastro: "2026-11-01T10:00:00", ultimo_acesso: new Date().toISOString() },
    { id: 2, nome: "Gabriel", email: "gabriel@exemplo.com", admin: true, fixo: false, voce: false, cadastro: "2026-11-05T14:30:00", ultimo_acesso: "2026-12-01T09:12:00" },
    { id: 3, nome: "Maria", email: "maria@exemplo.com", admin: false, fixo: false, voce: false, cadastro: "2026-11-20T18:45:00", ultimo_acesso: null },
  ];

  const DOCUMENTOS_DEMO = [
    { id: "d1", nome: "Manual de Vacinação.pdf", enviado: "2025-09-23", status: "processando" },
    { id: "d2", nome: "Cartilha SUS.pdf", enviado: "2025-09-20", status: "indexado" },
    { id: "d3", nome: "Portaria 1.234.pdf", enviado: "2025-09-18", status: "indexado" },
  ];

  function alterarConversaDemo(id, mudancas) {
    const conversas = guardar.ler("infosus_conversas", []) || [];
    const c = conversas.find((x) => x.id === id);
    if (!c) throw Object.assign(new Error("Erro 404"), { status: 404, dados: {} });
    Object.assign(c, mudancas);
    guardar.gravar("infosus_conversas", conversas);
    return { id: c.id, titulo: c.titulo, fixada: !!c.fixada, atualizada: c.atualizada };
  }

  // ---------- API pública ----------
  return {
    demo: DEMO,

    usuario() { return guardar.ler("infosus_usuario", null); },

    async perguntar(pergunta, conversaId) {
      if (!DEMO) {
        try {
          return await http("POST", "/chat/perguntar", { pergunta, conversa_id: conversaId });
        } catch (e) {
          if (e.status === 429) return { tipo: "limite", esperar_s: e.dados.esperar_s || 60 };
          // F9: fila do LLM cheia; não é falha, é para tentar de novo em instantes
          if (e.status === 503 && e.dados && e.dados.ocupado) return { tipo: "ocupado", esperar_s: e.dados.esperar_s || 5 };
          throw e;
        }
      }
      await esperar(1200 + Math.random() * 800);
      const espera = controlarLimiteDemo();
      if (espera) return { tipo: "limite", esperar_s: espera };
      const id = conversaId || novoId();
      const resultado = { id: novoId(), conversa_id: id, ...simularResposta(pergunta) };
      salvarNaConversa(id, pergunta, resultado);
      return resultado;
    },

    async avaliar(respostaId, util, motivo = null, comentario = "") {
      if (!DEMO) return http("POST", "/chat/feedback", { resposta_id: respostaId, util, motivo, comentario });
      await esperar(300);
      return { ok: true };
    },

    async listarConversas() {
      if (!DEMO) return http("GET", "/chat/conversas");
      let conversas = guardar.ler("infosus_conversas", null);
      if (conversas === null) {
        conversas = conversasExemplo();
        guardar.gravar("infosus_conversas", conversas);
      }
      return conversas;
    },

    async abrirConversa(id) {
      if (!DEMO) return http("GET", `/chat/conversas/${encodeURIComponent(id)}`);
      return (guardar.ler("infosus_conversas", []) || []).find((c) => c.id === id) || null;
    },

    async excluirConversa(id) {
      if (!DEMO) return http("DELETE", `/chat/conversas/${encodeURIComponent(id)}`);
      const restantes = (guardar.ler("infosus_conversas", []) || []).filter((c) => c.id !== id);
      guardar.gravar("infosus_conversas", restantes);
      return { ok: true };
    },

    // Menu da conversa na barra lateral: fixar no topo e renomear.
    async fixarConversa(id, fixada) {
      if (!DEMO) return http("PATCH", `/chat/conversas/${encodeURIComponent(id)}`, { fixada });
      return alterarConversaDemo(id, { fixada });
    },

    async renomearConversa(id, titulo) {
      if (!DEMO) return http("PATCH", `/chat/conversas/${encodeURIComponent(id)}`, { titulo });
      return alterarConversaDemo(id, { titulo: titulo.trim().slice(0, 100) });
    },

    // Apaga de vez todo o histórico do usuário (ou da sessão, se visitante).
    async excluirHistorico() {
      if (!DEMO) return http("DELETE", "/chat/conversas");
      guardar.gravar("infosus_conversas", []);
      return { ok: true };
    },

    async entrar(login, senha) {
      let usuario;
      if (!DEMO) usuario = await http("POST", "/contas/entrar", { login, senha });
      else {
        await esperar(400);
        const nome = login.includes("@") ? login.split("@")[0] : "Usuário";
        usuario = { nome, email: login.includes("@") ? login : "", admin: true };
      }
      guardar.gravar("infosus_usuario", usuario);
      return usuario;
    },

    async cadastrar(dados) {
      let usuario;
      if (!DEMO) usuario = await http("POST", "/contas/cadastrar", dados);
      else {
        await esperar(500);
        usuario = { nome: dados.nome.split(" ")[0], email: dados.email, admin: false };
      }
      guardar.gravar("infosus_usuario", usuario);
      return usuario;
    },

    async sair() {
      if (!DEMO) await http("POST", "/contas/sair").catch(() => {});
      guardar.apagar("infosus_usuario");
    },

    // Confere no servidor quem está logado e atualiza a cópia do navegador.
    // Devolve o usuário ou null (visitante).
    async sincronizarUsuario() {
      if (DEMO) return guardar.ler("infosus_usuario", null);
      try {
        const usuario = await http("GET", "/contas/eu");
        guardar.gravar("infosus_usuario", usuario);
        return usuario;
      } catch (e) {
        if (e.status === 401) guardar.apagar("infosus_usuario");
        return e.status === 401 ? null : guardar.ler("infosus_usuario", null);
      }
    },

    // Configurações: o básico da conta (nome, e-mail, tipo, datas, quantas conversas).
    async detalhesDaConta() {
      if (!DEMO) return http("GET", "/contas/conta");
      const u = guardar.ler("infosus_usuario", null);
      if (!u) throw Object.assign(new Error("Erro 401"), { status: 401, dados: {} });
      return { ...u, admin_fixo: false, cadastro: "2026-11-20T10:00:00", ultimo_acesso: new Date().toISOString(),
        conversas: (guardar.ler("infosus_conversas", []) || []).length };
    },

    async alterarNome(nome) {
      let conta;
      if (!DEMO) conta = await http("PATCH", "/contas/conta", { nome });
      else conta = { ...(await this.detalhesDaConta()), nome: nome.trim() };
      const u = guardar.ler("infosus_usuario", null);
      if (u) guardar.gravar("infosus_usuario", { ...u, nome: conta.nome });
      return conta;
    },

    async recuperarSenha(email) {
      if (!DEMO) return http("POST", "/contas/recuperar", { email });
      await esperar(500);
      return { ok: true };
    },

    async redefinirSenha(uid, token, senha) {
      if (!DEMO) return http("POST", "/contas/redefinir", { uid, token, senha });
      await esperar(500);
      return { ok: true };
    },

    async indicadores(dias = 7) {
      if (!DEMO) return http("GET", `/painel/indicadores?dias=${dias}`);
      await esperar(250);
      const f = dias / 7;
      const total = Math.round(1248 * f), pos = Math.round(892 * f), neg = Math.round(356 * f);
      return {
        total_perguntas: total,
        variacao_percentual: 12,
        avaliacoes_positivas: pos,
        avaliacoes_negativas: neg,
        perguntas_frequentes: [
          ["Direitos do paciente no SUS", 342], ["Agendamento de consultas", 289],
          ["Medicamentos gratuitos", 215], ["Exames e resultados", 176], ["Vacinas", 142],
        ].map(([tema, qtd]) => ({ tema, quantidade: Math.round(qtd * f) })),
        topicos: [
          ["Regulação e fila de espera", [["Agendamento de consultas", 289], ["Exames e resultados", 176]]],
          ["Direitos e deveres do usuário", [["Direitos do paciente no SUS", 342]]],
          ["Medicamentos", [["Medicamentos gratuitos", 215]]],
          ["Vacinação", [["Vacinas", 142]]],
        ].map(([topico, perguntas]) => {
          const itens = perguntas.map(([tema, qtd]) => ({ tema, quantidade: Math.round(qtd * f) }));
          return { topico, quantidade: itens.reduce((soma, p) => soma + p.quantidade, 0), perguntas: itens };
        }),
        motivos: [
          ["Não respondeu à minha pergunta", 160], ["Informação incorreta", 98], ["Difícil de entender", 71], ["Outro", 27],
        ].map(([motivo, qtd]) => ({ motivo, quantidade: Math.round(qtd * f) })),
        comentarios: [
          { util: true, comentario: "Explicação clara sobre vacinas.", quando: new Date().toISOString() },
          { util: false, comentario: "Faltou citar o documento do Ministério.", quando: new Date().toISOString() },
        ],
      };
    },

    // ---------- usuários (painel administrativo) ----------
    async listarUsuarios() {
      if (!DEMO) return http("GET", "/contas/usuarios");
      return guardar.ler("infosus_usuarios", USUARIOS_DEMO);
    },

    async definirAdmin(id, admin) {
      if (!DEMO) return http("PATCH", `/contas/usuarios/${encodeURIComponent(id)}`, { admin });
      await esperar(300);
      const contas = guardar.ler("infosus_usuarios", USUARIOS_DEMO);
      const conta = contas.find((c) => c.id === id);
      if (!admin && (conta.voce || conta.fixo)) {
        const erro = new Error("Este acesso não pode ser removido pelo painel.");
        erro.status = 409;
        erro.dados = { erro: erro.message };
        throw erro;
      }
      conta.admin = admin;
      guardar.gravar("infosus_usuarios", contas);
      return conta;
    },

    async renomearDocumento(id, titulo) {
      if (!DEMO) return http("PATCH", `/documentos/${encodeURIComponent(id)}`, { titulo });
      const docs = guardar.ler("infosus_documentos", DOCUMENTOS_DEMO);
      const d = docs.find((x) => x.id === id);
      if (d) { d.titulo = titulo; guardar.gravar("infosus_documentos", docs); }
      return { ok: true, titulo };
    },

    async excluirDocumento(id) {
      if (!DEMO) return http("DELETE", `/documentos/${encodeURIComponent(id)}`);
      guardar.gravar("infosus_documentos", guardar.ler("infosus_documentos", DOCUMENTOS_DEMO).filter((x) => x.id !== id));
      return { ok: true };
    },

    async listarDocumentos() {
      if (!DEMO) return http("GET", "/documentos");
      return guardar.ler("infosus_documentos", DOCUMENTOS_DEMO);
    },

    async enviarDocumento(arquivo, url, dataDocumento, titulo = "") {
      if (!DEMO) {
        const corpo = new FormData();
        corpo.append("arquivo", arquivo);
        corpo.append("url", url);
        corpo.append("data_documento", dataDocumento);
        corpo.append("titulo", titulo);
        return http("POST", "/documentos", corpo);
      }
      await esperar(600);
      const doc = { id: novoId(), nome: arquivo.name, enviado: new Date().toISOString().slice(0, 10), status: "processando" };
      const docs = guardar.ler("infosus_documentos", DOCUMENTOS_DEMO);
      docs.unshift(doc);
      guardar.gravar("infosus_documentos", docs);
      // simula o fim da indexação (leitor → separador → embeddings → ingestão)
      setTimeout(() => {
        const atual = guardar.ler("infosus_documentos", []);
        const d = atual.find((x) => x.id === doc.id);
        if (d) { d.status = "indexado"; guardar.gravar("infosus_documentos", atual); }
        document.dispatchEvent(new CustomEvent("infosus:documentos"));
      }, 4000);
      return doc;
    },
  };
})();

// Utilidades compartilhadas pelas páginas
// Marcadores do anonimizador mostrados de forma legível no histórico (relatório F20):
// "<BR_CPF>" vira "[CPF removido]". O texto gravado continua com o marcador.
const MARCADORES_AMIGAVEIS = {
  PERSON: "nome removido", BR_CPF: "CPF removido", BR_CNS: "cartão SUS removido",
  PHONE_NUMBER: "telefone removido", BR_TELEFONE: "telefone removido", EMAIL_ADDRESS: "e-mail removido",
  BR_CEP: "CEP removido", BR_ENDERECO: "endereço removido", BR_RG: "RG removido",
  BR_DATA_NASCIMENTO: "data de nascimento removida", DADO_DE_SAUDE: "informação de saúde removida",
};

function textoAmigavel(texto) {
  return String(texto ?? "").replace(/<([A-Z_]+)>/g, (marcador, nome) =>
    MARCADORES_AMIGAVEIS[nome] ? `[${MARCADORES_AMIGAVEIS[nome]}]` : marcador);
}

function escaparHtml(texto) {
  return String(texto ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function horaCurta(iso) {
  const d = iso ? new Date(iso) : new Date();
  return d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

function dataRelativa(iso) {
  const d = new Date(iso);
  const hoje = new Date();
  const ontem = new Date(Date.now() - 864e5);
  if (d.toDateString() === hoje.toDateString()) return `Hoje, ${horaCurta(iso)}`;
  if (d.toDateString() === ontem.toDateString()) return `Ontem, ${horaCurta(iso)}`;
  return d.toLocaleDateString("pt-BR");
}

function mostrarUsuarioNoCabecalho(link, usuario) {
  link.href = link.dataset.conta;
  link.innerHTML = `${icone("usuario")}<span>${escaparHtml(usuario.nome)}</span>`;
  link.setAttribute("aria-label", `Conta de ${usuario.nome}: ver conversas`);
}

// Erros de validação do servidor (Django REST: {"campo": ["mensagem"]}) em texto.
function mensagemDoServidor(erro, padrao) {
  const dados = (erro && erro.dados) || {};
  if (dados.erro) return dados.erro;
  const nomes = { email: "E-mail", nome: "Nome", senha: "Senha", non_field_errors: "" };
  const partes = Object.entries(dados)
    .filter(([, v]) => Array.isArray(v) && v.length)
    .map(([campo, v]) => `${nomes[campo] ?? campo}${nomes[campo] === "" ? "" : ": "}${v[0]}`);
  return partes.length ? partes.join(" ") : padrao;
}

// Cabeçalho: mostra "Entrar / Cadastrar" ou o nome do usuário logado
function prepararCabecalho() {
  // Tela inicial é para visitantes: quem já está logado vai direto para uma conversa nova.
  const destinoLogado = document.body.dataset.logadoVai;
  if (destinoLogado) {
    InfoSUSApi.sincronizarUsuario().then((u) => { if (u) location.replace(destinoLogado); }).catch(() => {});
  }

  // Logo do InfoSUS: logado, leva para as conversas (a tela inicial é para visitantes).
  const logos = [...document.querySelectorAll("a.marca")];
  const conversas = location.pathname.includes("/admin/") ? "../conversas.html" : "conversas.html";
  const originais = logos.map((a) => a.getAttribute("href"));
  const ajustarLogo = (usuario) => logos.forEach((a, i) => a.setAttribute("href", usuario ? conversas : originais[i]));
  ajustarLogo(InfoSUSApi.usuario());
  if (logos.length && !InfoSUSApi.demo) InfoSUSApi.sincronizarUsuario().then(ajustarLogo).catch(() => {});

  // Botões de voltar (seta do chat e tela de limite): logado vai para as conversas;
  // visitante, para a tela inicial. data-rotulo-logado troca o texto do botão.
  const voltar = [...document.querySelectorAll("[data-voltar]")];
  if (voltar.length) {
    const inicios = voltar.map((a) => a.getAttribute("href"));
    const textos = voltar.map((a) => a.textContent);
    const ajustar = (usuario) => voltar.forEach((a, i) => {
      a.setAttribute("href", usuario ? a.dataset.voltar : inicios[i]);
      if (a.dataset.rotuloLogado) a.textContent = usuario ? a.dataset.rotuloLogado : textos[i];
      else a.setAttribute("aria-label", usuario ? "Voltar para as conversas" : "Voltar para a página inicial");
    });
    ajustar(InfoSUSApi.usuario());
    if (!InfoSUSApi.demo) InfoSUSApi.sincronizarUsuario().then(ajustar).catch(() => {});
  }
  const link = document.querySelector("[data-conta]");
  const usuario = InfoSUSApi.usuario();
  const visitante = link && { href: link.getAttribute("href"), html: link.innerHTML };
  if (link && usuario) mostrarUsuarioNoCabecalho(link, usuario);
  // a cópia do navegador pode estar velha (sessão expirou): confere no servidor
  if (link && !InfoSUSApi.demo) {
    InfoSUSApi.sincronizarUsuario().then((atual) => {
      if (atual) mostrarUsuarioNoCabecalho(link, atual);
      else {
        link.setAttribute("href", visitante.href);
        link.innerHTML = visitante.html;
        link.removeAttribute("aria-label");
      }
    });
  }
  if (InfoSUSApi.demo && !document.querySelector(".faixa-demo") && document.body.dataset.faixa !== "nao") {
    const faixa = document.createElement("div");
    faixa.className = "faixa-demo";
    faixa.innerHTML = "Modo demonstração: dados simulados no navegador. Defina <code>INFOSUS_API_URL</code> em <code>js/config.js</code> para usar o backend.";
    document.body.prepend(faixa);
  }
  document.querySelectorAll("[data-sair]").forEach((b) =>
    b.addEventListener("click", async () => { await InfoSUSApi.sair(); location.href = b.dataset.sair; })
  );
  // menu lateral no celular (acessível: inert quando oculto, Esc, backdrop e foco)
  const botaoMenu = document.querySelector(".btn-menu");
  const lateral = document.querySelector(".lateral");
  if (botaoMenu && lateral) {
    const mq = window.matchMedia("(max-width: 860px)");
    const backdrop = document.createElement("div");
    backdrop.className = "lateral-backdrop";
    backdrop.setAttribute("aria-hidden", "true");
    lateral.after(backdrop);

    const sincronizarMenu = () => {
      const aberta = lateral.classList.contains("aberta");
      const mobile = mq.matches;
      lateral.inert = mobile && !aberta;
      backdrop.classList.toggle("aberto", mobile && aberta);
      botaoMenu.setAttribute("aria-expanded", String(aberta));
      botaoMenu.setAttribute("aria-label", aberta ? "Fechar menu" : "Abrir menu");
    };
    const fecharMenu = (devolverFoco = false) => {
      if (!lateral.classList.contains("aberta")) return;
      lateral.classList.remove("aberta");
      sincronizarMenu();
      if (devolverFoco) botaoMenu.focus();
    };
    botaoMenu.addEventListener("click", () => {
      const abrir = !lateral.classList.contains("aberta");
      lateral.classList.toggle("aberta", abrir);
      sincronizarMenu();
      if (abrir) {
        const primeiro = lateral.querySelector("a, button");
        if (primeiro) primeiro.focus();
      }
    });
    backdrop.addEventListener("click", () => fecharMenu(true));
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && lateral.classList.contains("aberta")) {
        ev.preventDefault();
        fecharMenu(true);
      }
    });
    if (mq.addEventListener) mq.addEventListener("change", sincronizarMenu);
    window.addEventListener("hashchange", () => fecharMenu(false));
    sincronizarMenu();
  }
}

document.addEventListener("DOMContentLoaded", prepararCabecalho);
