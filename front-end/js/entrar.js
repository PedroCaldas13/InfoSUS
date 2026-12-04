// PT08 — Login (entrar.html) e cadastro (cadastrar.html), sem coleta de CPF (RN02 / LGPD).
// Cada página tem só um dos formulários; o código de cada um roda se ele existir.

(() => {
  // Depois de entrar ou cadastrar, abre direto uma conversa nova com a barra lateral
  // aberta (as conversas antigas ficam à esquerda), como nos assistentes de chat.
  function abrirInfoSUS() {
    try { localStorage.setItem("infosus_lateral_fechada", "0"); } catch { /* sem storage */ }
    location.href = "chat.html";
  }

  const formLogin = document.getElementById("form-login");
  const formCadastro = document.getElementById("form-cadastro");

  function marcarErro(campo, mensagem) {
    const erro = campo.closest(".grupo").querySelector(".erro");
    erro.textContent = mensagem || "";
    campo.setAttribute("aria-invalid", mensagem ? "true" : "false");
    if (mensagem) campo.setAttribute("aria-describedby", erro.id || (erro.id = `${campo.id}-erro`));
    else campo.removeAttribute("aria-describedby");
    return !mensagem;
  }

  function focarPrimeiroInvalido(form) {
    const invalido = form.querySelector('[aria-invalid="true"]');
    if (invalido) invalido.focus();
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
      b.setAttribute("aria-pressed", String(!visivel));
      b.setAttribute("aria-label", visivel ? "Mostrar senha" : "Ocultar senha");
    });
  });

  const TEM_EMOJI = /\p{Extended_Pictographic}|\uFE0F|\u200D/u;
  const NOME_VALIDO = /^[\p{L}\s'\-’.]+$/u;
  const LETRAS = /\p{L}/gu;

  function validarNome(valor) {
    const limpo = valor.trim();
    if (limpo.length < 2) return "Informe seu nome.";
    if (TEM_EMOJI.test(limpo) || !NOME_VALIDO.test(limpo) || (limpo.match(LETRAS) || []).length < 2) {
      return "Informe um nome válido (apenas letras, sem emojis ou símbolos).";
    }
    return "";
  }

  // ---------- login ----------
  if (formLogin) formLogin.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { login, senha } = formLogin.elements;
    let ok = true;
    const valor = login.value.trim();
    if (!valor) ok = marcarErro(login, "Informe seu e-mail ou usuário.") && ok;
    else if (TEM_EMOJI.test(valor)) ok = marcarErro(login, "Não use emojis no e-mail ou usuário.") && ok;
    else marcarErro(login, "");
    if (!senha.value) ok = marcarErro(senha, "Informe sua senha.") && ok;
    else if (TEM_EMOJI.test(senha.value)) ok = marcarErro(senha, "Não use emojis na senha.") && ok;
    else marcarErro(senha, "");
    if (!ok) { focarPrimeiroInvalido(formLogin); return; }

    const botao = formLogin.querySelector("[type=submit]");
    botao.disabled = true;
    try {
      await InfoSUSApi.entrar(valor, senha.value);
      abrirInfoSUS();
    } catch (erro) {
      mensagem(formLogin, erro.status === 401 ? "E-mail ou senha incorretos."
        : mensagemDoServidor(erro, "Não foi possível entrar agora. Tente novamente."), "falha");
    } finally {
      botao.disabled = false;
    }
  });


  // ---------- cadastro ----------
  if (formCadastro) formCadastro.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { nome, email, senha } = formCadastro.elements;
    let ok = true;
    ok = marcarErro(nome, validarNome(nome.value)) && ok;
    const emailLimpo = email.value.trim();
    const emailOk = !TEM_EMOJI.test(emailLimpo) && /^[^\s@]+@[^\s@]+\.[^\s@.]{2,}$/.test(emailLimpo);
    ok = marcarErro(email, emailOk ? "" : "E-mail inválido.") && ok;
    const erroSenha = senha.value.length < 8
      ? "A senha precisa ter pelo menos 8 caracteres."
      : TEM_EMOJI.test(senha.value) ? "A senha não pode conter emojis." : "";
    ok = marcarErro(senha, erroSenha) && ok;
    if (!ok) { focarPrimeiroInvalido(formCadastro); return; }

    const botao = formCadastro.querySelector("[type=submit]");
    botao.disabled = true;
    try {
      await InfoSUSApi.cadastrar({
        nome: nome.value.trim(),
        email: email.value.trim(),
        senha: senha.value,
      });
      abrirInfoSUS();
    } catch (erro) {
      mensagem(formCadastro, erro.status === 409 ? "Já existe uma conta com este e-mail."
        : [400, 429].includes(erro.status) ? mensagemDoServidor(erro, "Confira os dados informados.")
        : "Não foi possível cadastrar agora. Tente novamente.", "falha");
    } finally {
      botao.disabled = false;
    }
  });
})();
