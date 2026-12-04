// Recuperação de senha: recuperar.html (pede o link) e redefinir.html (senha nova).
// Nunca revela se o e-mail tem conta (resposta igual nos dois casos, UC-09 FA02).

(() => {
  const formRecuperar = document.getElementById("form-recuperar");
  const formRedefinir = document.getElementById("form-redefinir");

  function marcarErro(campo, texto) {
    const erro = campo.closest(".grupo").querySelector(".erro");
    erro.textContent = texto || "";
    campo.setAttribute("aria-invalid", texto ? "true" : "false");
    if (texto) campo.setAttribute("aria-describedby", erro.id || (erro.id = `${campo.id}-erro`));
    else campo.removeAttribute("aria-describedby");
    return !texto;
  }

  function mensagem(form, texto, tipo) {
    const caixa = form.querySelector(".mensagem-form");
    caixa.textContent = texto;
    caixa.className = `mensagem-form ${tipo}`;
  }

  document.querySelectorAll("[data-mostrar]").forEach((b) => {
    b.addEventListener("click", () => {
      const campo = b.parentElement.querySelector("input");
      const visivel = campo.type === "text";
      campo.type = visivel ? "password" : "text";
      b.innerHTML = icone(visivel ? "olho" : "olho-fechado");
      b.setAttribute("aria-pressed", String(!visivel));
      b.setAttribute("aria-label", visivel ? "Mostrar senha" : "Ocultar senha");
    });
  });

  // ---------- pedir o link ----------
  if (formRecuperar) formRecuperar.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { email } = formRecuperar.elements;
    if (!marcarErro(email, /^\S+@\S+\.\S+$/.test(email.value.trim()) ? "" : "E-mail inválido.")) { email.focus(); return; }
    const botao = formRecuperar.querySelector("[type=submit]");
    botao.disabled = true;
    try {
      await InfoSUSApi.recuperarSenha(email.value.trim());
      mensagem(formRecuperar, "Se o e-mail estiver cadastrado, você receberá o link em instantes. Ele vale por 1 hora.", "ok");
    } catch (erro) {
      mensagem(formRecuperar, erro.status === 429
        ? "Muitos pedidos. Aguarde alguns minutos e tente de novo."
        : mensagemDoServidor(erro, "Não foi possível enviar agora. Tente novamente."), "falha");
    } finally {
      botao.disabled = false;
    }
  });

  // ---------- criar a senha nova ----------
  if (formRedefinir) {
    const parametros = new URLSearchParams(location.search);
    const uid = parametros.get("uid") || "";
    const token = parametros.get("token") || "";
    if (!uid || !token) {
      mensagem(formRedefinir, "Link inválido. Peça um novo em \"Esqueceu a senha?\".", "falha");
    }
    formRedefinir.addEventListener("submit", async (e) => {
      e.preventDefault();
      const { senha, confirma } = formRedefinir.elements;
      let ok = marcarErro(senha, senha.value.length >= 8 ? "" : "A senha precisa ter pelo menos 8 caracteres.");
      ok = marcarErro(confirma, confirma.value === senha.value ? "" : "As senhas não coincidem.") && ok;
      if (!ok) {
        const invalido = formRedefinir.querySelector('[aria-invalid="true"]');
        if (invalido) invalido.focus();
        return;
      }
      if (!uid || !token) return;
      const botao = formRedefinir.querySelector("[type=submit]");
      botao.disabled = true;
      try {
        await InfoSUSApi.redefinirSenha(uid, token, senha.value);
        mensagem(formRedefinir, "Senha alterada. Redirecionando para o login...", "ok");
        setTimeout(() => { location.href = "entrar.html"; }, 1500);
      } catch (erro) {
        mensagem(formRedefinir, mensagemDoServidor(erro, "Não foi possível salvar agora. Tente novamente."), "falha");
        botao.disabled = false;
      }
    });
  }
})();
