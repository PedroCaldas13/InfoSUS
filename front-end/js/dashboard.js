// PT10 — Dashboard administrativo

(() => {
  const numero = (n) => n.toLocaleString("pt-BR");
  const pct = (n) => n.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%";
  const periodo = document.getElementById("periodo");

  async function carregar() {
    const d = await InfoSUSApi.indicadores(Number(periodo.value));
    const avaliadas = d.avaliacoes_positivas + d.avaliacoes_negativas || 1;
    const pPos = (d.avaliacoes_positivas / avaliadas) * 100;
    const pNeg = 100 - pPos;

    document.getElementById("kpi-total").textContent = numero(d.total_perguntas);
    const v = d.variacao_percentual;
    document.getElementById("kpi-variacao").innerHTML = v == null ? "" :
      `<span class="${v >= 0 ? "sobe" : ""}">${v >= 0 ? "↑" : "↓"} ${Math.abs(v)}%</span> vs. período anterior`;
    document.getElementById("kpi-pos").textContent = numero(d.avaliacoes_positivas);
    document.getElementById("kpi-pos-pct").textContent = `${pct(pPos)} do total`;
    document.getElementById("kpi-neg").textContent = numero(d.avaliacoes_negativas);
    document.getElementById("kpi-neg-pct").textContent = `${pct(pNeg)} do total`;

    const maior = Math.max(...d.perguntas_frequentes.map((p) => p.quantidade), 1);
    document.getElementById("ranking").innerHTML = d.perguntas_frequentes.map((p) => `
      <li><span>${escaparHtml(p.tema)}</span><b>${numero(p.quantidade)}</b>
        <span class="barra"><i style="width:${(p.quantidade / maior) * 100}%"></i></span></li>`).join("");

    const rosca = document.getElementById("rosca");
    rosca.style.background = `conic-gradient(var(--sucesso) 0 ${pPos}%, var(--perigo) ${pPos}% 100%)`;
    rosca.setAttribute("aria-label", `Positivo ${pct(pPos)}, negativo ${pct(pNeg)}`);
    document.getElementById("leg-pos").textContent = pct(pPos);
    document.getElementById("leg-neg").textContent = pct(pNeg);
  }

  periodo.addEventListener("change", carregar);
  carregar().catch(console.error);
})();
