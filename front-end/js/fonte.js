// RF003 / RN04: toda resposta informativa termina com "Fonte: Título - Link".
// Funções puras (sem DOM), usadas pelo chat e testadas com Node em tests/.

(() => {
  const escapar = (texto) => String(texto).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const e_link = (url) => /^https?:\/\//.test(url || "");

  // "Fonte: Título do documento - https://..." (só o título, sem link válido)
  function linhaDeFonte(fonte) {
    return e_link(fonte.url) ? `Fonte: ${fonte.titulo} - ${fonte.url}` : `Fonte: ${fonte.titulo}`;
  }

  // O servidor já entrega o rodapé; isto cobre respostas simuladas ou antigas.
  function comRodape(texto, fontes) {
    const base = String(texto || "").trimEnd();
    if (!fontes || !fontes.length || /(^|\n)Fonte: [^\n]*$/.test(base)) return base;
    return `${base}\n\n${fontes.map(linhaDeFonte).join("\n")}`;
  }

  // F21: só vira link a URL de uma fonte que o servidor devolveu em `fontes`. Uma linha
  // "Fonte: ... - https://..." escrita pelo modelo no meio do texto fica como texto puro.
  function linhaComLink(linhaEscapada, permitidas) {
    const m = linhaEscapada.match(/^Fonte:\s*(.*?)(?:\s+-\s+(https?:\/\/\S+))?$/);
    if (!m) return linhaEscapada;
    const [, titulo, url] = m;
    return url && permitidas.has(url)
      ? `<span class="rotulo">Fonte:</span> <a href="${url}" target="_blank" rel="noopener noreferrer">${titulo || url}<span class="sr"> (abre em nova aba)</span></a>`
      : `<span class="rotulo">Fonte:</span> ${titulo}${url ? ` - ${url}` : ""}`;
  }

  // Parágrafos do texto; as linhas "Fonte:" viram um bloco, com link só para as fontes oficiais.
  function respostaEmHtml(texto, fontes) {
    const permitidas = new Set((fontes || []).filter((f) => e_link(f.url)).map((f) => escapar(f.url)));
    return escapar(comRodape(texto, fontes))
      .split(/\n{2,}/)
      .map((par) => {
        const linhas = par.split("\n");
        if (linhas.every((l) => l.startsWith("Fonte:"))) {
          return `<p class="linha-fonte">${linhas.map((l) => linhaComLink(l, permitidas)).join("<br>")}</p>`;
        }
        return `<p>${par.replace(/\[(\d+)\]/g, '<span class="cit" aria-label="Referência $1">[$1]</span>')}</p>`;
      })
      .join("");
  }

  const api = { linhaDeFonte, comRodape, respostaEmHtml };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.InfoSUSFonte = api;
})();
