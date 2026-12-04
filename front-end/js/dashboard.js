// PT10 — Dashboard administrativo

(() => {
  const numero = (n) => n.toLocaleString("pt-BR");
  const pct = (n) => n.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%";
  const periodo = document.getElementById("periodo");

  // ---------- perguntas frequentes por tópico (RF008) ----------
  let topicos = [];
  let topico = ""; // "" = todos os tópicos
  const filtro = document.getElementById("filtro-topicos");

  function desenharTopicos(gerais) {
    const total = topicos.reduce((soma, t) => soma + t.quantidade, 0);
    const botoes = [{ topico: "", quantidade: total }, ...topicos];
    filtro.innerHTML = botoes.map((t) => `
      <button type="button" class="chip" data-topico="${escaparHtml(t.topico)}" aria-pressed="${t.topico === topico}">
        ${escaparHtml(t.topico || "Todos")}<b>${numero(t.quantidade)}</b></button>`).join("");
    filtro.classList.toggle("oculto", !topicos.length);
    ultimasGerais = gerais;
  }

  function desenharRanking(gerais) {
    const itens = topico
      ? (topicos.find((t) => t.topico === topico) || { perguntas: [] }).perguntas
      : gerais;
    const maior = Math.max(...itens.map((p) => p.quantidade), 1);
    document.getElementById("ranking").innerHTML = itens.length ? itens.map((p) => `
      <li><span>${escaparHtml(p.tema)}${!topico && p.topico ? `<small class="etiqueta">${escaparHtml(p.topico)}</small>` : ""}</span><b>${numero(p.quantidade)}</b>
        <span class="barra"><i style="width:${(p.quantidade / maior) * 100}%"></i></span></li>`).join("")
      : `<li class="vazio">Nenhuma pergunta no período.</li>`;
  }

  let ultimasGerais = [];
  filtro.addEventListener("click", (e) => {
    const botao = e.target.closest("[data-topico]");
    if (!botao) return;
    topico = botao.dataset.topico;
    desenharTopicos(ultimasGerais);
    desenharRanking(ultimasGerais);
    const focado = filtro.querySelector(`button[data-topico="${CSS.escape(topico)}"]`);
    if (focado) focado.focus();
  });

  async function carregar() {
    const d = await InfoSUSApi.indicadores(Number(periodo.value));
    // F25: sem avaliação no período, 0% nos dois e gráfico vazio (antes o negativo dava 100%).
    const avaliadas = d.avaliacoes_positivas + d.avaliacoes_negativas;
    const pPos = d.percentual_positivas ?? (avaliadas ? (d.avaliacoes_positivas / avaliadas) * 100 : 0);
    const pNeg = d.percentual_negativas ?? (avaliadas ? 100 - pPos : 0);

    document.getElementById("kpi-total").textContent = numero(d.total_perguntas);
    const v = d.variacao_percentual;
    document.getElementById("kpi-variacao").innerHTML = v == null ? "" :
      `<span class="${v >= 0 ? "sobe" : ""}"><span aria-hidden="true">${v >= 0 ? "↑" : "↓"}</span> <span class="sr">${v >= 0 ? "aumento de " : "queda de "}</span>${Math.abs(v)}%</span> vs. período anterior`;
    document.getElementById("kpi-pos").textContent = numero(d.avaliacoes_positivas);
    document.getElementById("kpi-pos-pct").textContent = `${pct(pPos)} do total`;
    document.getElementById("kpi-neg").textContent = numero(d.avaliacoes_negativas);
    document.getElementById("kpi-neg-pct").textContent = `${pct(pNeg)} do total`;

    topicos = d.topicos || [];
    if (topico !== "" && !topicos.some((t) => t.topico === topico)) topico = "";
    desenharTopicos(d.perguntas_frequentes);
    desenharRanking(d.perguntas_frequentes);

    const rosca = document.getElementById("rosca");
    rosca.style.background = avaliadas
      ? `conic-gradient(var(--sucesso) 0 ${pPos}%, var(--perigo) ${pPos}% 100%)`
      : "var(--painel-3)";
    rosca.classList.toggle("rosca-vazia", !avaliadas);
    rosca.dataset.vazia = avaliadas ? "" : "Sem avaliações no período";
    rosca.setAttribute("aria-label", avaliadas ? `Positivo ${pct(pPos)}, negativo ${pct(pNeg)}` : "Sem avaliações no período");
    const lista = (id, itens, vazio) => {
      document.getElementById(id).innerHTML = itens.length ? itens.join("") : `<li class="vazio">${vazio}</li>`;
    };
    lista("motivos", (d.motivos || []).map((m) => `<li><span>${escaparHtml(m.motivo)}</span><b>${numero(m.quantidade)}</b></li>`),
      "Nenhuma avaliação negativa no período.");
    lista("comentarios", (d.comentarios || []).map((c) =>
      `<li><span><span aria-hidden="true">${c.util ? "👍" : "👎"}</span><span class="sr">${c.util ? "Avaliação positiva: " : "Avaliação negativa: "}</span> ${escaparHtml(c.comentario)}</span></li>`), "Nenhum comentário no período.");
    document.getElementById("leg-pos").textContent = pct(pPos);
    document.getElementById("leg-neg").textContent = pct(pNeg);
  }

  // Menu lateral: "Perguntas frequentes" e "Feedback" abrem só a seção escolhida;
  // "Dashboard" volta à visão geral.
  const principal = document.querySelector(".principal");
  const titulo = document.querySelector(".cabeca h1");
  const TITULOS = { perguntas: "Perguntas frequentes", feedback: "Feedback" };
  function mostrarSecao() {
    const secao = TITULOS[location.hash.slice(1)] ? location.hash.slice(1) : "";
    principal.dataset.secao = secao;
    titulo.textContent = TITULOS[secao] || "Dashboard";
    document.querySelectorAll(".menu a[href^='dashboard.html']").forEach((a) => {
      const alvo = a.dataset.secao || "";
      if (alvo === secao) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    document.getElementById("lateral").classList.remove("aberta");
  }
  window.addEventListener("hashchange", mostrarSecao);
  mostrarSecao();

  periodo.addEventListener("change", carregar);
  carregar().catch(console.error);
})();
