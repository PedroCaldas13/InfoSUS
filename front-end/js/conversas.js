// PT09 — Lista de conversas. Os dados vêm da barra lateral (js/lateral.js), que já
// carrega o histórico; esta página mostra a lista completa, com busca no conteúdo,
// o menu "…" de cada conversa e a exclusão de todo o histórico (RN02).

(() => {
  const lista = document.getElementById("lista");
  const busca = document.getElementById("buscar");
  const contagem = document.getElementById("contagem");
  const botaoApagarTudo = document.getElementById("apagar-tudo");
  const modal = document.getElementById("modal-excluir");

  // logado: histórico da conta (em qualquer aparelho); visitante: só desta sessão
  function mostrarConta(usuario) {
    document.getElementById("aviso-visitante").classList.toggle("oculto", !!usuario);
  }
  mostrarConta(InfoSUSApi.usuario());
  InfoSUSApi.sincronizarUsuario().then(mostrarConta).catch(() => {});

  // ---------- exclusão definitiva (RN02) ----------
  function confirmar(titulo, texto, rotulo) {
    document.getElementById("excluir-titulo").textContent = titulo;
    document.getElementById("excluir-texto").textContent = texto;
    document.getElementById("excluir-confirmar").textContent = rotulo;
    return new Promise((resolver) => {
      modal.addEventListener("close", () => resolver(modal.returnValue === "confirmar"), { once: true });
      modal.showModal();
    });
  }

  botaoApagarTudo.addEventListener("click", async () => {
    if (!(await confirmar("Apagar todo o histórico?", "Todas as suas conversas serão apagadas de vez. Isso não pode ser desfeito.", "Apagar tudo"))) return;
    try {
      await InfoSUSApi.excluirHistorico();
      await InfoSUSLateral.recarregar();
    } catch {
      lista.insertAdjacentHTML("beforebegin", '<p class="aviso aviso-erro" role="alert">Não foi possível apagar o histórico. Tente de novo.</p>');
    }
  });

  // ---------- lista ----------
  function trecho(c) {
    const pergunta = (c.mensagens || []).find((m) => m.autor === "usuario");
    return pergunta && pergunta.texto !== c.titulo ? pergunta.texto : "";
  }

  function desenharLista(conversas) {
    if (conversas === null) {
      lista.innerHTML = '<li class="vazio">Não foi possível carregar as conversas.</li>';
      return;
    }
    if (!InfoSUSLateral.carregou()) return;
    botaoApagarTudo.disabled = !conversas.length;
    const termo = busca.value.trim().toLowerCase();
    const filtradas = conversas.filter((c) =>
      !termo || c.titulo.toLowerCase().includes(termo) ||
      (c.mensagens || []).some((m) => (m.texto || m.resposta || "").toLowerCase().includes(termo))
    );
    // fixadas primeiro; dentro de cada grupo, a mais recente no topo
    filtradas.sort((a, b) => (b.fixada - a.fixada) || (b.atualizada || "").localeCompare(a.atualizada || ""));

    const n = conversas.length;
    contagem.textContent = !n ? "" : termo
      ? `${filtradas.length} de ${n} ${n === 1 ? "conversa" : "conversas"}`
      : `Você tem ${n} ${n === 1 ? "conversa" : "conversas"}`;

    if (!filtradas.length) {
      lista.innerHTML = `<li class="vazio">${n ? "Nenhuma conversa encontrada." : "Você ainda não tem conversas."}</li>`;
      return;
    }
    lista.innerHTML = filtradas.map((c) => {
      const extra = trecho(c);
      return `
      <li>
        <a href="chat.html?conversa=${encodeURIComponent(c.id)}">
          <strong>${c.fixada ? `${icone("pino")}<span class="sr">Fixada: </span>` : ""}<span>${escaparHtml(c.titulo)}</span></strong>
          <small>Última mensagem: <time datetime="${escaparHtml(c.atualizada)}">${dataRelativa(c.atualizada)}</time>${extra ? ` · ${escaparHtml(extra)}` : ""}</small>
        </a>
        <button class="btn-icone lc-mais" type="button" data-menu="${escaparHtml(c.id)}" aria-haspopup="menu"
          aria-label="Opções da conversa ${escaparHtml(c.titulo)}">${icone("reticencias")}</button>
      </li>`;
    }).join("");
  }

  InfoSUSLateral.aoAtualizar(desenharLista);
  busca.addEventListener("input", () => desenharLista(InfoSUSLateral.conversas()));
})();
