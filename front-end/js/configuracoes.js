// Configurações da conta: o básico (nome, e-mail, tipo, datas), atalho para o painel
// administrativo (só admin), conversas salvas, alterar senha e sair.

(() => {
  const $ = (id) => document.getElementById(id);
  const formNome = $("form-nome");
  const campoNome = $("config-nome");
  const botaoSalvar = formNome.querySelector("[type=submit]");
  let conta = null;

  const dataLonga = (iso) => iso
    ? new Date(iso).toLocaleDateString("pt-BR", { day: "numeric", month: "long", year: "numeric" })
    : "—";
  const dataHora = (iso) => iso
    ? `${new Date(iso).toLocaleDateString("pt-BR")} às ${horaCurta(iso)}`
    : "—";

  function mostrar(c) {
    conta = c;
    const nome = c.nome || c.email;
    $("config-carregando").classList.add("oculto");
    $("config-conta").classList.remove("oculto");
    $("config-avatar").textContent = nome.trim().charAt(0).toUpperCase();
    $("config-nome-exibido").textContent = nome;
    $("config-email-exibido").textContent = c.email;
    campoNome.value = c.nome || "";
    botaoSalvar.disabled = true;
    $("config-email").textContent = c.email;
    $("config-tipo").innerHTML = c.admin
      ? `<span class="perfil perfil-admin">Administrador</span>${c.admin_fixo ? '<span class="etiqueta">definido no servidor</span>' : ""}`
      : '<span class="perfil">Usuário</span>';
    $("config-cadastro").textContent = dataLonga(c.cadastro);
    $("config-acesso").textContent = dataHora(c.ultimo_acesso);
    $("config-conversas").textContent = c.conversas === 1 ? "1 conversa no seu histórico." : `${c.conversas} conversas no seu histórico.`;
    $("config-admin").classList.toggle("oculto", !c.admin);
  }

  function visitante() {
    $("config-carregando").classList.add("oculto");
    $("config-conta").classList.add("oculto");
    $("config-visitante").classList.remove("oculto");
  }

  campoNome.addEventListener("input", () => {
    $("erro-nome").textContent = "";
    campoNome.removeAttribute("aria-invalid");
    botaoSalvar.disabled = !campoNome.value.trim() || campoNome.value.trim() === (conta && conta.nome);
  });

  formNome.addEventListener("submit", async (e) => {
    e.preventDefault();
    const nome = campoNome.value.trim();
    if (nome.length < 2) {
      $("erro-nome").textContent = "Informe seu nome.";
      campoNome.setAttribute("aria-invalid", "true");
      return;
    }
    botaoSalvar.disabled = true;
    try {
      mostrar(await InfoSUSApi.alterarNome(nome));
      // o rodapé da barra lateral mostra o nome novo
      InfoSUSApi.sincronizarUsuario().catch(() => {});
      document.dispatchEvent(new CustomEvent("infosus:conta-alterada"));
    } catch (erro) {
      $("erro-nome").textContent = mensagemDoServidor(erro, "Não foi possível salvar. Tente de novo.").replace(/^Nome: /, "");
      campoNome.setAttribute("aria-invalid", "true");
      botaoSalvar.disabled = false;
    }
  });

  $("config-sair").addEventListener("click", async () => {
    await InfoSUSApi.sair();
    location.href = "index.html";
  });

  InfoSUSApi.detalhesDaConta()
    .then(mostrar)
    .catch((erro) => {
      if (erro.status === 401) visitante();
      else $("config-carregando").textContent = "Não foi possível carregar sua conta. Tente de novo.";
    });
})();
