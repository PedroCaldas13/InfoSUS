// PT11 — Documentos da base (admin): envio com título oficial, lista do que está na base
// (inclusive o que entrou por script), edição do título e exclusão. A indexação roda em segundo
// plano: enquanto houver documento "processando", a lista se atualiza sozinha.

(() => {
  const MAX_BYTES = 10 * 1024 * 1024;
  const EXTENSOES = [".pdf", ".html", ".htm"]; // os formatos que o leitor (knowledge/services/leitor.py) converte
  const ATUALIZAR_A_CADA_MS = 3000;
  const soltar = document.getElementById("soltar");
  const entrada = document.getElementById("arquivo");
  const erro = document.getElementById("erro-envio");
  const corpo = document.getElementById("documentos");
  let documentos = [];
  let temporizador = null;

  const STATUS = {
    processando: ["status-processando", "Processando"],
    indexado: ["status-indexado", `Indexado ${icone("check")}`],
    erro: ["status-erro", "Erro"],
  };

  const dataBr = (iso) => (iso ? new Date(iso + "T12:00:00").toLocaleDateString("pt-BR") : "—");

  function linha(d) {
    const [classe, rotulo] = STATUS[d.status] || ["", escaparHtml(d.status)];
    const origem = d.origem === "script" ? "carregado por script" : `${escaparHtml(d.nome || "")} · enviado em ${dataBr(d.enviado)}`;
    const titulo = d.url
      ? `<a href="${escaparHtml(d.url)}" target="_blank" rel="noopener noreferrer">${escaparHtml(d.titulo || d.nome)}</a>`
      : escaparHtml(d.titulo || d.nome);
    return `<tr>
      <td><strong class="doc-titulo">${titulo}</strong><small class="doc-origem">${origem}</small></td>
      <td>${dataBr(d.data_documento)}</td>
      <td>${d.trechos ?? "—"}</td>
      <td><span class="status ${classe}">${rotulo}</span></td>
      <td class="doc-acoes">
        ${d.status === "indexado" ? `<button class="btn-icone" type="button" data-renomear="${escaparHtml(d.id)}" aria-label="Editar título de ${escaparHtml(d.titulo || d.nome)}" title="Editar título">${icone("lapis")}</button>` : ""}
        ${d.status !== "processando" ? `<button class="btn-icone" type="button" data-excluir="${escaparHtml(d.id)}" aria-label="Excluir ${escaparHtml(d.titulo || d.nome)}" title="Excluir">${icone("lixeira")}</button>` : ""}
      </td></tr>`;
  }

  async function desenhar() {
    clearTimeout(temporizador);
    const resposta = await InfoSUSApi.listarDocumentos();
    documentos = Array.isArray(resposta) ? resposta : resposta.documentos;  // modo demo devolve a lista
    document.getElementById("aviso-base").classList.toggle("oculto", Array.isArray(resposta) || resposta.base_disponivel);
    corpo.innerHTML = documentos.length ? documentos.map(linha).join("")
      : '<tr><td colspan="5" class="vazio">Nenhum documento na base.</td></tr>';
    if (documentos.some((d) => d.status === "processando")) {
      temporizador = setTimeout(() => desenhar().catch(console.error), ATUALIZAR_A_CADA_MS);
    }
  }

  async function enviar(arquivo) {
    erro.textContent = "";
    const ext = arquivo.name.slice(arquivo.name.lastIndexOf(".")).toLowerCase();
    if (!EXTENSOES.includes(ext)) { erro.textContent = "Formato não aceito. Envie um PDF ou HTML."; return; }
    if (arquivo.size > MAX_BYTES) { erro.textContent = "O arquivo passa de 10 MB."; return; }
    const titulo = document.getElementById("fonte-titulo").value.trim();
    const url = document.getElementById("fonte-url").value.trim();
    const data = document.getElementById("fonte-data").value;
    if (!InfoSUSApi.demo && (titulo.length < 5 || !url || !data)) {
      erro.textContent = "Informe o título oficial, a URL oficial e a data de publicação.";
      return;
    }
    try {
      await InfoSUSApi.enviarDocumento(arquivo, url, data.split("-").reverse().join("/"), titulo);
      document.getElementById("form-envio").reset();
      await desenhar();
    } catch (e) {
      // 400, 409 (arquivo repetido) e 503 trazem o motivo do servidor
      erro.textContent = [400, 409, 503].includes(e.status)
        ? mensagemDoServidor(e, "Não foi possível enviar o documento.")
        : "Não foi possível enviar o documento. Tente novamente.";
      console.error(e);
    }
  }

  function abrirDialogo(id) {
    const dialogo = document.getElementById(id);
    dialogo.returnValue = "";
    return new Promise((resolver) => {
      dialogo.addEventListener("close", () => resolver(dialogo.returnValue), { once: true });
      dialogo.showModal();
    });
  }

  corpo.addEventListener("click", async (e) => {
    const renomear = e.target.closest("[data-renomear]");
    const excluir = e.target.closest("[data-excluir]");
    const doc = documentos.find((d) => d.id === (renomear || excluir)?.dataset[renomear ? "renomear" : "excluir"]);
    if (!doc) return;
    erro.textContent = "";
    try {
      if (renomear) {
        const campo = document.getElementById("novo-titulo");
        campo.value = doc.titulo || doc.nome;
        if (await abrirDialogo("modal-titulo") !== "salvar" || campo.value.trim() === doc.titulo) return;
        await InfoSUSApi.renomearDocumento(doc.id, campo.value.trim());
      } else {
        document.getElementById("texto-excluir-doc").textContent =
          `"${doc.titulo || doc.nome}" sai da base e deixa de ser usado nas respostas. Isso não pode ser desfeito.`;
        if (await abrirDialogo("modal-excluir-doc") !== "confirmar") return;
        await InfoSUSApi.excluirDocumento(doc.id);
      }
      await desenhar();
    } catch (falha) {
      erro.textContent = mensagemDoServidor(falha, "Não foi possível concluir. Tente novamente.");
    }
  });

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
