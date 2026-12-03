// Tema claro/escuro. Carregado no <head> de todas as páginas, antes do CSS desenhar,
// para a página já abrir no tema escolhido (sem piscar). A escolha fica no navegador.
// Qualquer botão com [data-alternar-tema] troca o tema; [data-tema-opcao="claro|escuro"]
// escolhe um específico (usado nas Configurações).

const InfoSUSTema = (() => {
  const CHAVE = "infosus_tema";
  const raiz = document.documentElement;

  function lerEscolha() {
    try { return localStorage.getItem(CHAVE) === "claro" ? "claro" : "escuro"; } catch { return "escuro"; }
  }

  function atualizarBotoes(tema) {
    document.querySelectorAll("[data-alternar-tema]").forEach((b) => {
      const proximo = tema === "claro" ? "escuro" : "claro";
      const rotulo = `Mudar para o tema ${proximo}`;
      b.setAttribute("aria-label", rotulo);
      b.title = rotulo;
      b.setAttribute("aria-pressed", String(tema === "claro"));
      const texto = b.querySelector("[data-tema-texto]");
      if (texto) texto.textContent = tema === "claro" ? "Tema escuro" : "Tema claro";
    });
    document.querySelectorAll("[data-tema-opcao]").forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.temaOpcao === tema)));
  }

  function aplicar(tema) {
    raiz.dataset.tema = tema;
    raiz.style.colorScheme = tema === "claro" ? "light" : "dark";
    atualizarBotoes(tema);
  }

  function definir(tema) {
    try { localStorage.setItem(CHAVE, tema); } catch { /* sem storage: vale só nesta página */ }
    aplicar(tema);
  }

  aplicar(lerEscolha());

  document.addEventListener("DOMContentLoaded", () => atualizarBotoes(raiz.dataset.tema));
  document.addEventListener("click", (e) => {
    if (e.target.closest("[data-alternar-tema]")) definir(raiz.dataset.tema === "claro" ? "escuro" : "claro");
    const opcao = e.target.closest("[data-tema-opcao]");
    if (opcao) definir(opcao.dataset.temaOpcao);
  });
  // outra aba trocou o tema: acompanha
  window.addEventListener("storage", (e) => { if (e.key === CHAVE) aplicar(lerEscolha()); });

  return { atual: () => raiz.dataset.tema, definir };
})();
