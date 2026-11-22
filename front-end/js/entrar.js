// PT08 — Login (entrar.html) e cadastro (cadastrar.html), sem coleta de CPF (RN02 / LGPD).
// Cada página tem só um dos formulários; o código de cada um roda se ele existir.

(() => {
  const formLogin = document.getElementById("form-login");
  const formCadastro = document.getElementById("form-cadastro");

  function marcarErro(campo, mensagem) {
    const erro = campo.closest(".grupo").querySelector(".erro");
    erro.textContent = mensagem || "";
    campo.setAttribute("aria-invalid", mensagem ? "true" : "false");
    if (mensagem) campo.setAttribute("aria-describedby", erro.id || (erro.id = `${campo.id}-erro`));
    return !mensagem;
  }

  function mensagem(form, texto, tipo) {
    const caixa = form.querySelector(".mensagem-form");
    caixa.textContent = texto;
    caixa.className = `mensagem-form ${tipo}`;
  }

  // mostrar/ocultar senha
  document.querySelectorAll("[data-mostrar]").forEach((b) => {
    b.addEventListener("click", () => {
      const campo = b.parentElement.querySelector("input");
      const visivel = campo.type === "text";
      campo.type = visivel ? "password" : "text";
      b.innerHTML = icone(visivel ? "olho" : "olho-fechado");
      b.setAttribute("aria-label", visivel ? "Mostrar senha" : "Ocultar senha");
    });
  });

  // foco no primeiro campo do formulário da página
  document.addEventListener("DOMContentLoaded", () => {
    const form = formLogin || formCadastro;
    if (form) form.querySelector("input").focus();
  });

  // ---------- login ----------
  if (formLogin) formLogin.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { login, senha } = formLogin.elements;
    let ok = true;
    const valor = login.value.trim();
    if (!valor) ok = marcarErro(login, "Informe seu e-mail.") && ok;
    else if (!/^\S+@\S+\.\S+$/.test(valor)) ok = marcarErro(login, "E-mail inválido.") && ok;
    else marcarErro(login, "");
    ok = marcarErro(senha, senha.value ? "" : "Informe sua senha.") && ok;
    if (!ok) return;

    const botao = formLogin.querySelector("[type=submit]");
    botao.disabled = true;
    try {
      await InfoSUSApi.entrar(valor, senha.value);
      location.href = "conversas.html";
    } catch (erro) {
      mensagem(formLogin, erro.status === 401 ? "E-mail ou senha incorretos." : "Não foi possível entrar agora. Tente novamente.", "falha");
    } finally {
      botao.disabled = false;
    }
  });

  const esqueci = document.getElementById("esqueci");
  if (esqueci) esqueci.addEventListener("click", () => {
    mensagem(formLogin, "A recuperação de senha ainda não está disponível. Procure o administrador do InfoSUS.", "ok");
  });

  // ---------- cadastro ----------
  if (formCadastro) formCadastro.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { nome, email, senha } = formCadastro.elements;
    let ok = true;
    ok = marcarErro(nome, nome.value.trim().split(/\s+/).length >= 2 ? "" : "Informe nome e sobrenome.") && ok;
    ok = marcarErro(email, /^\S+@\S+\.\S+$/.test(email.value.trim()) ? "" : "E-mail inválido.") && ok;
    ok = marcarErro(senha, senha.value.length >= 8 ? "" : "A senha precisa ter pelo menos 8 caracteres.") && ok;
    if (!ok) return;

    const botao = formCadastro.querySelector("[type=submit]");
    botao.disabled = true;
    try {
      await InfoSUSApi.cadastrar({
        nome: nome.value.trim(),
        email: email.value.trim(),
        senha: senha.value,
      });
      location.href = "conversas.html";
    } catch (erro) {
      mensagem(formCadastro, erro.status === 409 ? "Já existe uma conta com este e-mail." : "Não foi possível cadastrar agora. Tente novamente.", "falha");
    } finally {
      botao.disabled = false;
    }
  });
})();
