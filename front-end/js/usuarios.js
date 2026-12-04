// Usuários (admin): promover e remover administradores sem precisar do terminal.

(() => {
  const corpo = document.getElementById("usuarios");
  const erro = document.getElementById("erro-usuarios");
  const modal = document.getElementById("modal-perfil");
  let contas = [];

  const data = (iso) => (iso ? new Date(iso).toLocaleDateString("pt-BR") : "—");

  function confirmarRemocao(conta) {
    document.getElementById("perfil-texto").textContent =
      `${conta.nome} (${conta.email}) deixará de acessar o painel e o envio de documentos.`;
    return new Promise((resolver) => {
      modal.addEventListener("close", () => resolver(modal.returnValue === "confirmar"), { once: true });
      modal.showModal();
    });
  }

  function acao(conta) {
    const nome = escaparHtml(conta.nome);
    if (!conta.admin) return `<button type="button" class="btn btn-contorno-teal" data-id="${conta.id}" data-admin="true" aria-label="Tornar ${nome} administrador">Tornar administrador</button>`;
    if (conta.voce) return '<small class="etiqueta">você</small>';
    if (conta.fixo) return '<small class="etiqueta" title="Definido no .env ou criado no terminal">fixo</small>';
    return `<button type="button" class="btn btn-perigo" data-id="${conta.id}" data-admin="false" aria-label="Remover acesso administrativo de ${nome}">Remover acesso</button>`;
  }

  function desenhar() {
    corpo.innerHTML = contas.length ? contas.map((c) => `
      <tr>
        <td>${escaparHtml(c.nome)}</td>
        <td>${escaparHtml(c.email)}</td>
        <td>${data(c.cadastro)}</td>
        <td>${data(c.ultimo_acesso)}</td>
        <td><span class="perfil ${c.admin ? "perfil-admin" : ""}">${c.admin ? "Administrador" : "Usuário"}</span></td>
        <td>${acao(c)}</td>
      </tr>`).join("") : '<tr><td colspan="6" class="vazio">Nenhuma conta cadastrada.</td></tr>';
  }

  async function carregar() {
    try {
      contas = await InfoSUSApi.listarUsuarios();
      desenhar();
    } catch (e) {
      corpo.innerHTML = "";
      erro.textContent = e.status === 401 || e.status === 403
        ? "Acesso restrito a administradores. Entre com uma conta de administrador."
        : "Não foi possível carregar as contas. Tente novamente.";
    }
  }

  corpo.addEventListener("click", async (evento) => {
    const botao = evento.target.closest("button[data-id]");
    if (!botao) return;
    const conta = contas.find((c) => String(c.id) === botao.dataset.id);
    const admin = botao.dataset.admin === "true";
    if (!admin && !(await confirmarRemocao(conta))) return;
    erro.textContent = "";
    botao.disabled = true;
    try {
      const atualizada = await InfoSUSApi.definirAdmin(conta.id, admin);
      contas = contas.map((c) => (c.id === atualizada.id ? atualizada : c));
      desenhar();
      const botaoNovo = corpo.querySelector(`button[data-id="${CSS.escape(String(conta.id))}"]`);
      if (botaoNovo) botaoNovo.focus();
    } catch (e) {
      erro.textContent = mensagemDoServidor(e, "Não foi possível alterar o perfil. Tente novamente.");
      botao.disabled = false;
    }
  });

  carregar();
})();
