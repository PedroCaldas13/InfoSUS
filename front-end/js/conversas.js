// PT09 — Lista de conversas

(() => {
  const lista = document.getElementById("lista");
  const previa = document.getElementById("previa");
  const busca = document.getElementById("buscar");
  let conversas = [];
  let selecionada = null;

  // logado: histórico da conta (em qualquer aparelho); visitante: só desta sessão
  function mostrarConta(usuario) {
    document.getElementById("link-admin").classList.toggle("oculto", !(usuario && usuario.admin));
    document.getElementById("aviso-visitante").classList.toggle("oculto", !!usuario);
    document.querySelectorAll("[data-sair]").forEach((b) => b.classList.toggle("oculto", !usuario));
  }
  mostrarConta(InfoSUSApi.usuario());
  InfoSUSApi.sincronizarUsuario().then(mostrarConta).catch(() => {});

  function desenharLista() {
    const termo = busca.value.trim().toLowerCase();
    const filtradas = conversas.filter((c) =>
      !termo || c.titulo.toLowerCase().includes(termo) ||
      (c.mensagens || []).some((m) => (m.texto || m.resposta || "").toLowerCase().includes(termo))
    );
    if (!filtradas.length) {
      lista.innerHTML = `<li class="vazio">${conversas.length ? "Nenhuma conversa encontrada." : "Você ainda não tem conversas."}</li>`;
      return;
    }
    lista.innerHTML = filtradas.map((c) => `
      <li><button type="button" data-id="${escaparHtml(c.id)}" aria-current="${c.id === selecionada}">
        <span>${escaparHtml(c.titulo)}</span>
        <time datetime="${escaparHtml(c.atualizada)}">${dataRelativa(c.atualizada)}</time>
      </button></li>`).join("");
  }

  function desenharPrevia(c) {
    const pergunta = (c.mensagens || []).find((m) => m.autor === "usuario");
    const resposta = (c.mensagens || []).find((m) => m.autor === "bot");
    const textoResposta = resposta
      ? resposta.tipo === "fora_escopo" ? "Pergunta fora do escopo do InfoSUS." : resposta.resposta
      : "";
    previa.innerHTML = `
      <header>
        <h2>${escaparHtml(c.titulo)}</h2>
        <time datetime="${escaparHtml(c.atualizada)}">${dataRelativa(c.atualizada)}</time>
      </header>
      ${pergunta ? `<div class="msg msg-usuario"><div class="balao balao-usuario"><p>${escaparHtml(pergunta.texto)}</p></div></div>` : ""}
      ${textoResposta ? `<div class="msg"><div class="avatar"><img src="img/assistente.svg" alt=""></div>
        <div class="balao balao-bot"><p>${escaparHtml(textoResposta.replace(/\s*\[\d+\]/g, ""))}</p></div></div>` : ""}
      <div class="previa-acoes">
        <a class="btn btn-contorno-teal" href="chat.html?conversa=${encodeURIComponent(c.id)}">Ver conversa completa ${icone("seta-dir")}</a>
        <button type="button" class="btn btn-perigo" data-excluir="${escaparHtml(c.id)}">${icone("lixeira")} Excluir conversa</button>
      </div>`;
  }

  previa.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-excluir]");
    if (!b) return;
    const id = b.dataset.excluir;
    b.disabled = true;
    try {
      await InfoSUSApi.excluirConversa(id);
      conversas = conversas.filter((c) => c.id !== id);
      selecionada = conversas.length ? conversas[0].id : null;
      desenharLista();
      if (selecionada) desenharPrevia(conversas[0]);
      else previa.innerHTML = '<p class="vazio">Selecione uma conversa para ver a prévia.</p>';
    } catch {
      b.disabled = false;
    }
  });

  lista.addEventListener("click", (e) => {
    const b = e.target.closest("[data-id]");
    if (!b) return;
    selecionada = b.dataset.id;
    desenharLista();
    desenharPrevia(conversas.find((c) => c.id === selecionada));
  });
  busca.addEventListener("input", desenharLista);

  InfoSUSApi.listarConversas()
    .then((dados) => {
      conversas = [...dados].sort((a, b) => (b.atualizada || "").localeCompare(a.atualizada || ""));
      if (conversas.length) selecionada = conversas[0].id;
      desenharLista();
      if (selecionada) desenharPrevia(conversas[0]);
    })
    .catch(() => { lista.innerHTML = '<li class="vazio">Não foi possível carregar as conversas.</li>'; });
})();
