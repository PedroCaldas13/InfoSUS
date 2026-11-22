// PT08 — Login e cadastro

(() => {
  const formLogin = document.getElementById("form-login");
  const formCadastro = document.getElementById("form-cadastro");

  const soDigitos = (v) => v.replace(/\D/g, "");

  function cpfValido(valor) {
    const c = soDigitos(valor);
    if (c.length !== 11 || /^(\d)\1{10}$/.test(c)) return false;
    const digito = (n) => {
      let soma = 0;
      for (let i = 0; i < n; i++) soma += Number(c[i]) * (n + 1 - i);
      const resto = (soma * 10) % 11;
      return resto === 10 ? 0 : resto;
    };
    return digito(9) === Number(c[9]) && digito(10) === Number(c[10]);
  }

  function mascararCpf(v) {
    const d = soDigitos(v).slice(0, 11);
    return d.replace(/^(\d{3})(\d)/, "$1.$2").replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d)/, ".$1-$2");
  }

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

  // foco no formulário indicado pelo endereço (#login / #cadastro)
  function focar() {
    const alvo = location.hash === "#cadastro" ? formCadastro : formLogin;
    alvo.querySelector("input").focus({ preventScroll: false });
  }
  window.addEventListener("hashchange", focar);
  document.addEventListener("DOMContentLoaded", focar);

  const cpf = document.getElementById("cad-cpf");
  cpf.addEventListener("input", () => { cpf.value = mascararCpf(cpf.value); });

  // ---------- login ----------
  formLogin.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { login, senha } = formLogin.elements;
    let ok = true;
    const valor = login.value.trim();
    const pareceCpf = /^[\d.\-\s]+$/.test(valor);
    if (!valor) ok = marcarErro(login, "Informe seu e-mail ou CPF.") && ok;
    else if (pareceCpf && !cpfValido(valor)) ok = marcarErro(login, "CPF inválido.") && ok;
    else if (!pareceCpf && !/^\S+@\S+\.\S+$/.test(valor)) ok = marcarErro(login, "E-mail inválido.") && ok;
    else marcarErro(login, "");
    ok = marcarErro(senha, senha.value ? "" : "Informe sua senha.") && ok;
    if (!ok) return;

    const botao = formLogin.querySelector("[type=submit]");
    botao.disabled = true;
    try {
      await InfoSUSApi.entrar(pareceCpf ? soDigitos(valor) : valor, senha.value);
      location.href = "conversas.html";
    } catch (erro) {
      mensagem(formLogin, erro.status === 401 ? "E-mail/CPF ou senha incorretos." : "Não foi possível entrar agora. Tente novamente.", "falha");
    } finally {
      botao.disabled = false;
    }
  });

  document.getElementById("esqueci").addEventListener("click", () => {
    mensagem(formLogin, "A recuperação de senha ainda não está disponível. Procure o administrador do InfoSUS.", "ok");
  });

  // ---------- cadastro ----------
  formCadastro.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { nome, email, cpf: campoCpf, senha } = formCadastro.elements;
    let ok = true;
    ok = marcarErro(nome, nome.value.trim().split(/\s+/).length >= 2 ? "" : "Informe nome e sobrenome.") && ok;
    ok = marcarErro(email, /^\S+@\S+\.\S+$/.test(email.value.trim()) ? "" : "E-mail inválido.") && ok;
    ok = marcarErro(campoCpf, cpfValido(campoCpf.value) ? "" : "CPF inválido.") && ok;
    ok = marcarErro(senha, senha.value.length >= 8 ? "" : "A senha precisa ter pelo menos 8 caracteres.") && ok;
    if (!ok) return;

    const botao = formCadastro.querySelector("[type=submit]");
    botao.disabled = true;
    try {
      await InfoSUSApi.cadastrar({
        nome: nome.value.trim(),
        email: email.value.trim(),
        cpf: soDigitos(campoCpf.value),
        senha: senha.value,
      });
      location.href = "conversas.html";
    } catch (erro) {
      mensagem(formCadastro, erro.status === 409 ? "Já existe uma conta com este e-mail ou CPF." : "Não foi possível cadastrar agora. Tente novamente.", "falha");
    } finally {
      botao.disabled = false;
    }
  });
})();
