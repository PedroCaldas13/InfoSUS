// PT11 — Envio de documentos (admin)

(() => {
  const MAX_BYTES = 10 * 1024 * 1024;
  const EXTENSOES = [".pdf", ".html", ".htm"]; // os formatos que o leitor (knowledge/services/leitor.py) converte
  const soltar = document.getElementById("soltar");
  const entrada = document.getElementById("arquivo");
  const erro = document.getElementById("erro-envio");
  const corpo = document.getElementById("documentos");

  const STATUS = {
    processando: ["status-processando", "Processando"],
    indexado: ["status-indexado", `Indexado ${icone("check")}`],
    erro: ["status-erro", "Erro"],
  };

  async function desenhar() {
    const docs = await InfoSUSApi.listarDocumentos();
    corpo.innerHTML = docs.length ? docs.map((d) => {
      const [classe, rotulo] = STATUS[d.status] || ["", escaparHtml(d.status)];
      const data = new Date(d.enviado + "T12:00:00").toLocaleDateString("pt-BR");
      return `<tr><td>${escaparHtml(d.nome)}</td><td>${data}</td><td><span class="status ${classe}">${rotulo}</span></td></tr>`;
    }).join("") : '<tr><td colspan="3" class="vazio">Nenhum documento enviado.</td></tr>';
  }

  async function enviar(arquivo) {
    erro.textContent = "";
    const ext = arquivo.name.slice(arquivo.name.lastIndexOf(".")).toLowerCase();
    if (!EXTENSOES.includes(ext)) { erro.textContent = "Formato não aceito. Envie um PDF ou HTML."; return; }
    if (arquivo.size > MAX_BYTES) { erro.textContent = "O arquivo passa de 10 MB."; return; }
    try {
      const url = document.getElementById("fonte-url").value.trim();
      const data = document.getElementById("fonte-data").value;
      if (!InfoSUSApi.demo && (!url || !data)) { erro.textContent = "Informe a URL oficial e a data de publicação."; return; }
      await InfoSUSApi.enviarDocumento(arquivo, url, data.split("-").reverse().join("/"));
      await desenhar();
    } catch (e) {
      // 409 (arquivo repetido) e 400 trazem o motivo do servidor; o resto, mensagem genérica
      erro.textContent = [400, 409].includes(e.status)
        ? mensagemDoServidor(e, "Não foi possível enviar o documento.")
        : "Não foi possível enviar o documento. Tente novamente.";
      console.error(e);
    }
  }

  entrada.addEventListener("change", () => {
    if (entrada.files[0]) enviar(entrada.files[0]);
    entrada.value = "";
  });
  ["dragenter", "dragover"].forEach((t) => soltar.addEventListener(t, (e) => { e.preventDefault(); soltar.classList.add("ativo"); }));
  ["dragleave", "drop"].forEach((t) => soltar.addEventListener(t, (e) => { e.preventDefault(); soltar.classList.remove("ativo"); }));
  soltar.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) enviar(e.dataTransfer.files[0]); });
  document.addEventListener("infosus:documentos", desenhar);

  desenhar().catch(console.error);
})();
