// Chat: PT02 (entrada), PT03 (processando), PT04 (resposta + fonte),
// PT05/PT06 (avaliação), PT07 (fora do escopo), PT12 (limite de requisições).

(() => {
  const MAX = 500;
  const $ = (s) => document.querySelector(s);
  const conversa = $("#conversa");
  const form = $("#form-pergunta");
  const campo = $("#campo-pergunta");
  const botaoEnviar = form.querySelector("button[type=submit]");
  const contador = $("#contador");
  const modalObrigado = $("#modal-obrigado");
  const modalMotivo = $("#modal-motivo");
  const formMotivo = $("#form-motivo");

  let conversaId = null;
  let ocupado = false;
  let avaliacaoAtual = null; // { respostaId, caixa }

  // ---------- campo de pergunta ----------
  function atualizarCampo() {
    const n = campo.value.length;
    contador.textContent = `${n}/${MAX}`;
    contador.classList.toggle("cheio", n >= MAX);
    botaoEnviar.disabled = ocupado || !campo.value.trim();
    campo.style.height = "auto";
    campo.style.height = Math.min(campo.scrollHeight, 180) + "px";
  }
  campo.addEventListener("input", atualizarCampo);
  campo.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const texto = campo.value.trim();
    if (!texto || ocupado) return;
    campo.value = "";
    await enviar(texto);
  });

  async function enviar(texto) {
    ocupado = true;
    atualizarCampo();
    adicionarUsuario(texto);
    const espera = mostrarProcessando();
    try {
      const r = await InfoSUSApi.perguntar(texto, conversaId);
      espera.remove();
      if (r.conversa_id && r.conversa_id !== conversaId) {
        // conversa nova: o endereço passa a apontar para ela e a barra lateral a destaca
        conversaId = r.conversa_id;
        history.replaceState(null, "", `chat.html?conversa=${encodeURIComponent(conversaId)}`);
        InfoSUSLateral.definirAtual(conversaId);
        if (nomePendente) { const nome = nomePendente; nomePendente = null; salvarNome(conversaId, nome); }
        else mostrarTitulo(texto);
      }
      if (r.conversa_id) InfoSUSLateral.recarregar();
      if (r.tipo === "limite") mostrarLimite(r.esperar_s);
      else if (r.tipo === "fora_escopo") adicionarForaEscopo(r.motivo);
      else adicionarResposta(r);
    } catch (erro) {
      espera.remove();
      adicionarErro();
      console.error(erro);
    } finally {
      ocupado = false;
      atualizarCampo();
    }
  }

  // ---------- título da conversa no cabeçalho (clique para dar nome) ----------
  const botaoTitulo = $("#titulo-conversa");
  const campoTitulo = $("#titulo-campo");
  let tituloAtual = "";
  let nomePendente = null; // nome dado antes da 1ª pergunta: aplicado quando a conversa nascer

  function mostrarTitulo(titulo) {
    tituloAtual = titulo || "";
    $("#titulo-texto").textContent = tituloAtual || "Nova conversa";
    botaoTitulo.setAttribute("aria-label", `Nome da conversa: ${tituloAtual || "Nova conversa"}. Clique para renomear`);
    document.title = tituloAtual ? `${tituloAtual} · InfoSUS` : "InfoSUS · Pergunta";
  }
  document.addEventListener("infosus:conversa-renomeada", (e) => {
    if (e.detail.id === conversaId) mostrarTitulo(e.detail.titulo);
  });

  async function salvarNome(id, nome) {
    try {
      const r = await InfoSUSApi.renomearConversa(id, nome);
      mostrarTitulo(r.titulo);
      InfoSUSLateral.recarregar();
    } catch (erro) {
      mostrarTitulo(tituloAtual);
      console.error(erro);
    }
  }

  function editarTitulo() {
    campoTitulo.value = tituloAtual;
    botaoTitulo.classList.add("oculto");
    campoTitulo.classList.remove("oculto");
    campoTitulo.focus();
    campoTitulo.select();
  }

  function terminarEdicao(salvar) {
    if (campoTitulo.classList.contains("oculto")) return;
    const novo = campoTitulo.value.trim();
    campoTitulo.classList.add("oculto");
    botaoTitulo.classList.remove("oculto");
    if (!salvar || !novo || novo === tituloAtual) return;
    if (conversaId) salvarNome(conversaId, novo);
    else { nomePendente = novo; mostrarTitulo(novo); }
  }

  botaoTitulo.addEventListener("click", editarTitulo);
  campoTitulo.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); terminarEdicao(true); botaoTitulo.focus(); }
    if (e.key === "Escape") { e.preventDefault(); terminarEdicao(false); botaoTitulo.focus(); }
  });
  campoTitulo.addEventListener("blur", () => terminarEdicao(true));

  // saudação com o primeiro nome de quem está logado
  function saudar(usuario) {
    const nome = ((usuario && usuario.nome) || "").trim().split(/\s+/)[0];
    $("#saudacao").textContent = nome ? `Olá, ${nome.charAt(0).toUpperCase()}${nome.slice(1)}! 👋` : "Olá! 👋";
  }
  saudar(InfoSUSApi.usuario());
  InfoSUSApi.sincronizarUsuario().then(saudar).catch(() => {});

  // ---------- mensagens ----------
  function rolarAteFim(el) {
    el.scrollIntoView({ behavior: "smooth", block: "end" });
  }

  function adicionarUsuario(texto, quando) {
    const div = document.createElement("div");
    div.className = "msg msg-usuario";
    div.innerHTML = `
      <div class="balao balao-usuario">
        <p>${escaparHtml(texto)}</p>
        <time class="hora">${horaCurta(quando)}</time>
      </div>
      <span class="avatar avatar-usuario">${icone("usuario")}</span>`;
    conversa.append(div);
    rolarAteFim(div);
  }

  function mostrarProcessando() {
    const div = document.createElement("div");
    div.className = "processando";
    div.setAttribute("role", "status");
    div.innerHTML = `<div class="girando"></div>
      <strong>Sua pergunta está sendo processada...</strong>
      <small>Isso pode levar alguns segundos.</small>`;
    conversa.append(div);
    rolarAteFim(div);
    return div;
  }

  function adicionarResposta(r, quando) {
    const fontes = r.fontes || [];
    const div = document.createElement("div");
    div.className = "msg";
    div.innerHTML = `
      <div class="avatar"><img src="img/assistente.svg" alt=""></div>
      <div class="balao balao-bot">
        ${InfoSUSFonte.respostaEmHtml(r.resposta || "", fontes)}
        <time class="hora">${horaCurta(quando)}</time>
      </div>`;
    conversa.append(div);

    if (!quando) {
      const caixa = document.createElement("div");
      caixa.className = "avaliar";
      caixa.innerHTML = `
        <div><strong>Essa resposta foi útil?</strong><small>Sua avaliação nos ajuda a melhorar.</small></div>
        <button class="btn-icone" type="button" data-util="sim" aria-label="Sim, foi útil">${icone("polegar-cima")}</button>
        <button class="btn-icone" type="button" data-util="nao" aria-label="Não foi útil">${icone("polegar-baixo")}</button>`;
      caixa.addEventListener("click", (e) => {
        const b = e.target.closest("[data-util]");
        if (!b) return;
        avaliacaoAtual = { respostaId: r.id, caixa };
        if (b.dataset.util === "sim") avaliarPositivo();
        else abrirMotivo();
      });
      conversa.append(caixa);
      conversa.append(chipMais());
      rolarAteFim(caixa);
    }
    return div;
  }

  function chipMais() {
    conversa.querySelectorAll(".chip").forEach((c) => c.remove());
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip";
    chip.innerHTML = `${icone("conversa-duvida")} Você pode me perguntar algo mais?`;
    chip.addEventListener("click", () => campo.focus());
    return chip;
  }

  // PT07: recusa padrão. O texto varia com o motivo que o backend informa (RF004).
  const TEXTOS_FORA_ESCOPO = {
    clinica: {
      titulo: "Não posso responder!",
      texto: "O InfoSUS não faz diagnóstico, prescrição nem orientação clínica individual. Perguntas sobre sintomas, remédios ou tratamentos devem ser feitas a um profissional de saúde.",
      dica: "Procure a Unidade Básica de Saúde (UBS) mais próxima da sua região. Lá você será atendido por profissionais de saúde qualificados.",
    },
    ambigua: {
      titulo: "Não entendi sua pergunta.",
      texto: "Escreva a pergunta com mais detalhes, sem dados pessoais, para que eu possa buscá-la nos documentos oficiais do SUS.",
    },
    padrao: {
      titulo: "Não posso responder!",
      texto: "Essa pergunta está fora do escopo de informações institucionais que o InfoSUS pode fornecer.",
    },
  };

  function adicionarForaEscopo(motivo) {
    const t = TEXTOS_FORA_ESCOPO[motivo] || TEXTOS_FORA_ESCOPO.padrao;
    const div = document.createElement("div");
    div.className = "fora-escopo";
    div.setAttribute("role", "alert");
    div.innerHTML = `
      <header><span class="icone-alerta">${icone("alerta")}</span><h3>${escaparHtml(t.titulo)}</h3></header>
      <p>${escaparHtml(t.texto)}</p>
      ${t.dica ? `<div class="dica-ubs">${icone("ubs")}<span>${escaparHtml(t.dica)}</span></div>` : ""}
      <button class="btn btn-contorno-teal" type="button">Faça outra pergunta!</button>`;
    div.querySelector("button").addEventListener("click", () => campo.focus());
    conversa.append(div);
    rolarAteFim(div);
  }

  function adicionarErro() {
    const div = document.createElement("div");
    div.className = "aviso";
    div.setAttribute("role", "alert");
    div.innerHTML = `${icone("alerta")}<span>Não foi possível obter a resposta agora. Verifique sua conexão e tente novamente.</span>`;
    conversa.append(div);
    rolarAteFim(div);
  }

  // ---------- avaliação ----------
  function concluirAvaliacao(texto) {
    if (!avaliacaoAtual) return;
    const ok = document.createElement("div");
    ok.className = "avaliar-ok";
    ok.innerHTML = `${icone("check")} ${texto}`;
    avaliacaoAtual.caixa.replaceWith(ok);
    avaliacaoAtual = null;
  }

  async function avaliarPositivo() {
    const { respostaId } = avaliacaoAtual;
    concluirAvaliacao("Você avaliou esta resposta como útil.");
    modalObrigado.showModal();
    InfoSUSApi.avaliar(respostaId, true).catch(console.error);
  }

  function abrirMotivo() {
    formMotivo.reset();
    formMotivo.querySelector("[type=submit]").disabled = true;
    modalMotivo.showModal();
  }

  formMotivo.addEventListener("change", () => {
    formMotivo.querySelector("[type=submit]").disabled = !formMotivo.motivo.value;
  });
  modalMotivo.querySelectorAll("[data-fechar]").forEach((b) => b.addEventListener("click", () => modalMotivo.close()));
  formMotivo.addEventListener("submit", () => {
    if (!avaliacaoAtual) return;
    const { respostaId } = avaliacaoAtual;
    const motivo = formMotivo.motivo.value;
    const comentario = formMotivo.comentario.value.trim();
    concluirAvaliacao("Obrigado! Sua avaliação foi registrada.");
    InfoSUSApi.avaliar(respostaId, false, motivo, comentario).catch(console.error);
  });
  // fecha ao clicar fora do conteúdo
  [modalObrigado, modalMotivo].forEach((m) =>
    m.addEventListener("click", (e) => { if (e.target === m) m.close(); })
  );

  // ---------- PT12: limite ----------
  function mostrarLimite(segundos) {
    conversa.classList.add("oculto");
    form.classList.add("oculto");
    const painel = $("#limite");
    painel.classList.remove("oculto");
    const contagem = $("#contagem");
    const fim = Date.now() + segundos * 1000;
    const tique = () => {
      const resta = Math.max(0, Math.round((fim - Date.now()) / 1000));
      const h = String(Math.floor(resta / 3600)).padStart(2, "0");
      const m = String(Math.floor((resta % 3600) / 60)).padStart(2, "0");
      const s = String(resta % 60).padStart(2, "0");
      contagem.textContent = `${h}:${m}:${s}`;
      if (resta === 0) {
        clearInterval(timer);
        painel.classList.add("oculto");
        conversa.classList.remove("oculto");
        form.classList.remove("oculto");
        campo.focus();
      }
    };
    const timer = setInterval(tique, 1000);
    tique();
  }

  // ---------- conversa salva (?conversa=id) e telas do protótipo (?tela=PT04) ----------
  async function iniciar() {
    const params = new URLSearchParams(location.search);
    const id = params.get("conversa");
    if (id) {
      const c = await InfoSUSApi.abrirConversa(id).catch(() => null);
      if (c) {
        conversaId = c.id;
        mostrarTitulo(c.titulo);
        for (const m of c.mensagens || []) {
          if (m.autor === "usuario") adicionarUsuario(m.texto, m.quando);
          else if (m.tipo === "fora_escopo") adicionarForaEscopo(m.motivo);
          else adicionarResposta(m, m.quando);
        }
      }
    }

    const tela = (params.get("tela") || "").toUpperCase();
    const exemplo = "Quais são os meus direitos como paciente do SUS?";
    if (tela === "PT03") {
      adicionarUsuario(exemplo);
      mostrarProcessando();
    } else if (["PT04", "PT05", "PT06"].includes(tela)) {
      adicionarUsuario(exemplo);
      const r = { id: "exemplo", resposta: "", fontes: [] };
      Object.assign(r, await respostaExemplo(exemplo));
      adicionarResposta(r);
      if (tela !== "PT04") {
        avaliacaoAtual = { respostaId: r.id, caixa: conversa.querySelector(".avaliar") };
        if (tela === "PT05") avaliarPositivo(); else abrirMotivo();
      }
    } else if (tela === "PT07") {
      adicionarUsuario("Estou com dor de cabeça, que remédio devo tomar?");
      adicionarForaEscopo("clinica");
    } else if (tela === "PT12") {
      mostrarLimite(15);
    }
    atualizarCampo();
  }

  async function respostaExemplo(pergunta) {
    // Usa a mesma resposta simulada do modo demonstração, sem gastar o limite.
    return {
      resposta: "Como paciente do SUS, você tem direito a atendimento integral, humanizado e igualitário, conforme a Constituição Federal e a Lei Orgânica da Saúde [1]. Isso inclui acesso a consultas, exames, tratamentos, medicamentos e ações de prevenção e promoção da saúde.",
      fontes: [{
        numeros: [1],
        titulo: "Lei nº 8.080/1990 – Lei Orgânica da Saúde",
        descricao: "Documento oficial do Ministério da Saúde",
        url: "https://www.planalto.gov.br/ccivil_03/leis/l8080.htm",
      }],
      pergunta,
    };
  }

  document.addEventListener("DOMContentLoaded", iniciar);
})();
