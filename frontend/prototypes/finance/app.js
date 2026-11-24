/*
 * FlightScout Finance — low-fidelity prototype.
 * Vanilla JS, no build step. Reads window.FS_FINANCE_SAMPLE (data.js).
 *
 * Journey:  #/overview  →  #/analysis  →  #/analysis/driver/<id>  (source panel)
 *
 * All user-facing UI strings live in the `T` dictionary (pt-PT), per BRIEF §9.
 * Content strings (accounting labels, analyst text) come from the data object.
 */
(function () {
  "use strict";

  const DATA = window.FS_FINANCE_SAMPLE;
  const R = DATA.report;
  const CUR = R.current_period.label;
  const PRI = R.prior_period.label;

  /* ------------------------------------------------------------------ i18n */
  const T = {
    app_name: "FlightScout",
    app_tag: "protótipo",
    nav_section_product: "Produto",
    nav_rankings: "Rankings",
    nav_search: "Pesquisa de jogador",
    nav_profile: "Perfil de jogador",
    nav_compare: "Comparação",
    nav_backtest: "Backtest",
    nav_watchlist: "Watchlist e alertas",
    nav_finance: "Finanças",
    nav_settings: "Definições",
    nav_out_of_scope: "Fora do protótipo",
    nav_foot: "Protótipo de baixa fidelidade. Só a área Finanças é navegável.",

    sample_badge: "Dados de exemplo",
    sample_banner_lead: "Protótipo de baixa fidelidade.",

    crumb_finance: "Finanças",
    crumb_overview: "Visão financeira",
    crumb_analysis: "Resultados e caixa",

    overview_title: "Visão financeira",
    overview_sub: (entity, cur, pri) => `${entity} · exercício ${cur} comparado com ${pri}`,
    meta_entity: "Entidade que reporta",
    meta_period: "Período",
    meta_comparative: "Comparativo",
    meta_units: "Unidades",
    meta_units_value: (disp, rep) => `${disp}; valores reportados em ${rep}`,
    meta_source: "Fonte",
    meta_published: (d) => `publicado em ${d}`,
    meta_prepared: (by, at) => `Preparado por ${by} em ${at}`,
    period_range: (s, e) => `${fmtDate(s)} – ${fmtDate(e)}`,

    conclusion_title: "Conclusão analítica",
    conclusion_chip: "Interpretação do analista",
    caveats_title: "Ressalvas",

    comparison_title: (pri, cur) => `Comparação ${pri} vs ${cur}`,
    comparison_sub: "Indicadores em M€. Variações assinaladas face ao período comparativo.",
    kpi_prior: (pri) => `${pri}:`,
    kpi_vs: (pri) => `vs ${pri}`,
    chip_reported: "Reportado",
    chip_derived: "Cálculo do analista",

    pl_title: "Demonstração dos resultados (resumo)",
    pl_sub: "Valores em M€, como reportados (gastos a negativo).",
    col_line: "Rubrica",
    col_delta: "Δ",
    col_impact: "Impacto",
    col_source: "Fonte",
    col_flow: "Fluxo",

    open_analysis: "Abrir análise de resultados e caixa",
    back_overview: "Voltar à visão financeira",

    analysis_title: "Resultados e caixa",
    analysis_sub: (cur, pri) => `Porque mudou o resultado de ${pri} para ${cur}, e o que aconteceu à caixa.`,
    earnings_title: "Ponte de resultados",
    earnings_sub: (a, b, d) => `Do resultado líquido de ${a} M€ (${PRI}) ao de ${b} M€ (${CUR}): ${d} M€.`,
    cash_title: "Movimento de caixa",
    cash_sub: (a, b, d) => `Da caixa inicial de ${a} M€ à caixa final de ${b} M€ em ${CUR}: ${d} M€.`,
    legend_up_pl: "Aumenta o resultado",
    legend_down_pl: "Reduz o resultado",
    legend_up_cf: "Entrada de caixa",
    legend_down_cf: "Saída de caixa",
    legend_total: "Totais reportados",
    hint_click: "Clique numa barra, ou numa linha da tabela, para abrir a fonte e o cálculo.",
    materiality_note: (basis) => `Materialidade: ${basis}. Variações abaixo do limiar agrupadas em «Outros».`,
    footing_ok: (a, b, c) => `Verificação: ${a} + ${b} = ${c} M€`,
    footing_bad: (a, b, c, d) => `A ponte não fecha: ${a} + ${b} = ${c} M€, mas o total reportado é ${d} M€`,
    others: (n) => `Outros (${n} rubricas)`,
    table_view: "Ver em tabela",
    source_btn: "Fonte",
    not_applicable: "—",

    p_eyebrow: "Fonte e cálculo",
    p_close: "Fechar",
    p_impact_pl: "Impacto no resultado",
    p_impact_cf: "Impacto na caixa",
    p_material: "Material",
    p_immaterial: "Imaterial",
    p_fact: "Facto reportado",
    p_fact_hint: "Tal como consta do Relatório e Contas",
    p_calc: "Cálculo",
    p_interp: "Interpretação do analista",
    p_interp_hint: "Leitura, não facto",
    p_reported_values: (unit) => `Valores reportados · ${unit}`,
    p_statement: "Demonstração",
    p_statement_line: "Linha da demonstração",
    p_note: "Desagregação",
    p_standard: "Referencial",
    p_sources: "Suporte no Relatório e Contas",
    p_page: "p.",
    p_author: "Autor",
    p_date: "Data",
    p_confidence: "Confiança",
    p_method: "Método",
    p_components: "Rubricas agrupadas",
    p_components_hint: (t) => `Agrupadas por ficarem abaixo do limiar de materialidade (${t} M€). Abra cada uma para ver a sua fonte.`,
    p_result: "Resultado",
    p_in_display: (v) => `= ${v} M€`,
    p_group: "Grupo",
    p_prior_flow: (pri) => `Mesmo fluxo em ${pri}`,

    statements: { DR: "Demonstração dos resultados", DFC: "Demonstração dos fluxos de caixa", BAL: "Balanço" },
    groups: { operating: "Operacional", players: "Passes de jogadores", financing: "Financiamento", tax: "Imposto", other: "Outros" },
    confidence: { alta: "Alta", "média": "Média", baixa: "Baixa" },
    nature: { income: "Rendimento", expense: "Gasto", cash_flow: "Fluxo de caixa" },
    axis_unit: "M€",
  };

  /* ------------------------------------------------------------ formatting */
  const NBSP = " ";
  const MINUS = "−";

  function fmtNum(n, decimals) {
    const rounded = Number(Math.abs(n).toFixed(decimals));
    const neg = n < 0 && rounded !== 0;
    let [int, frac] = rounded.toFixed(decimals).split(".");
    int = int.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP);
    return (neg ? MINUS : "") + int + (frac ? "," + frac : "");
  }
  /** reported unit (k€) → display unit (M€) */
  function fmtM(k, opts) {
    const sign = opts && opts.sign;
    const m = k / R.reported_unit.divisor_to_display;
    const s = fmtNum(m, R.display_unit.decimals);
    return sign && Number(m.toFixed(R.display_unit.decimals)) > 0 ? "+" + s : s;
  }
  /** reported unit, as reported (k€) */
  function fmtK(k, opts) {
    const sign = opts && opts.sign;
    const s = fmtNum(k, 0);
    return sign && k > 0 ? "+" + s : s;
  }
  function fmtDate(iso) {
    const [y, m, d] = iso.split("-");
    return `${d}/${m}/${y}`;
  }
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  /* ------------------------------------------------------------ model math */
  function impactOf(d) {
    if (d.nature === "cash_flow") return d.value_current;
    const delta = d.value_current - d.value_prior;
    return d.nature === "expense" ? -delta : delta;
  }

  /** Material drivers stay as steps; the rest fold into one "Outros" step. */
  function buildSteps(items, otherId) {
    const th = R.materiality_threshold;
    const material = [], small = [];
    items.forEach((d) => (Math.abs(impactOf(d)) >= th ? material : small).push(d));
    const steps = material.map((d) => ({ id: d.id, label: d.short_label_pt, kind: "delta", value: impactOf(d), driver: d, clickable: true }));
    if (small.length) {
      steps.push({ id: otherId, label: T.others(small.length), kind: "delta", value: small.reduce((s, d) => s + impactOf(d), 0), components: small, clickable: true });
    }
    return steps;
  }

  const BRIDGES = {
    pl: {
      kind: "pl",
      otherId: "other_pl",
      items: DATA.earnings_bridge.drivers,
      start: DATA.earnings_bridge.start,
      end: DATA.earnings_bridge.end,
    },
    cf: {
      kind: "cf",
      otherId: "other_cf",
      items: DATA.cash_bridge.flows,
      start: DATA.cash_bridge.opening,
      end: DATA.cash_bridge.closing,
    },
  };

  function bridgeSteps(b) {
    const mid = buildSteps(b.items, b.otherId);
    return [
      { id: b.kind + "_start", label: b.start.short_label_pt || b.start.label_pt, kind: "total", value: b.start.value, clickable: false, source_ref: b.start.source_ref },
      ...mid,
      { id: b.kind + "_end", label: b.end.short_label_pt || b.end.label_pt, kind: "total", value: b.end.value, clickable: false, source_ref: b.end.source_ref },
    ];
  }

  function footing(b) {
    const sum = b.items.reduce((s, d) => s + impactOf(d), 0);
    const computed = b.start.value + sum;
    return { sum, computed, ok: Math.abs(computed - b.end.value) < 0.5 };
  }

  /** Resolve a driver id (real or synthetic "Outros") to a panel model. */
  function findDriver(id) {
    for (const key of ["pl", "cf"]) {
      const b = BRIDGES[key];
      const d = b.items.find((x) => x.id === id);
      if (d) return { driver: d, bridge: b };
      if (id === b.otherId) {
        const comps = b.items.filter((x) => Math.abs(impactOf(x)) < R.materiality_threshold);
        return { synthetic: true, bridge: b, components: comps, label: T.others(comps.length) };
      }
    }
    return null;
  }

  /* ---------------------------------------------------------------- router */
  function parseRoute() {
    const h = location.hash.replace(/^#\/?/, "");
    const parts = h.split("/").filter(Boolean);
    if (parts[0] === "analysis") {
      return { view: "analysis", driverId: parts[1] === "driver" && parts[2] ? decodeURIComponent(parts[2]) : null };
    }
    return { view: "overview", driverId: null };
  }

  let currentView = null;
  let lastTrigger = null;

  function render() {
    const route = parseRoute();
    renderSidebar();
    renderTopbar(route);
    renderBanner();
    if (route.view !== currentView) {
      currentView = route.view;
      const view = document.getElementById("view");
      view.innerHTML = route.view === "analysis" ? renderAnalysis() : renderOverview();
      if (route.view === "analysis") mountWaterfalls();
      window.scrollTo(0, 0);
    }
    if (route.driverId) openPanel(route.driverId);
    else closePanel();
  }

  /* ---------------------------------------------------------------- shell */
  function renderSidebar() {
    const items = [
      [T.nav_rankings], [T.nav_search], [T.nav_profile], [T.nav_compare], [T.nav_backtest], [T.nav_watchlist],
      [T.nav_finance, true], [T.nav_settings],
    ];
    document.getElementById("sidebar").innerHTML = `
      <div class="brand"><div class="brand-mark">FS</div><div class="brand-name">${T.app_name}</div><div class="brand-sub">${T.app_tag}</div></div>
      <div>
        <div class="nav-section">${T.nav_section_product}</div>
        <ul class="nav">
          ${items.map(([label, active]) => active
            ? `<li><a class="nav-item active" href="#/overview" aria-current="page"><span class="nav-icon"></span>${esc(label)}</a></li>`
            : `<li><span class="nav-item disabled" title="${T.nav_out_of_scope}" aria-disabled="true"><span class="nav-icon"></span>${esc(label)}</span></li>`).join("")}
        </ul>
      </div>
      <div class="nav-foot">${T.nav_foot}</div>`;
  }

  function renderTopbar(route) {
    const crumbs = [
      `<a href="#/overview">${T.crumb_finance}</a>`,
      `<span class="sep">›</span>`,
      `<a href="#/overview">${esc(R.entity_short)}</a>`,
      `<span class="sep">›</span>`,
      `<a href="#/overview">${esc(CUR)}</a>`,
    ];
    if (route.view === "analysis") crumbs.push(`<span class="sep">›</span>`, `<span class="current">${T.crumb_analysis}</span>`);
    else crumbs.push(`<span class="sep">›</span>`, `<span class="current">${T.crumb_overview}</span>`);
    document.getElementById("topbar").innerHTML = `
      <nav class="crumbs" aria-label="Breadcrumb">${crumbs.join("")}</nav>
      <div class="topbar-right">
        <span class="badge badge-neutral">${esc(CUR)} vs ${esc(PRI)}</span>
        <span class="badge badge-warn">${T.sample_badge}</span>
      </div>`;
  }

  function renderBanner() {
    document.getElementById("sample-banner").innerHTML =
      `<strong>${T.sample_banner_lead}</strong> <span>${esc(DATA.sample_notice_pt)}</span>`;
  }

  /* -------------------------------------------------------------- overview */
  function renderOverview() {
    const doc = R.source_documents[0];
    const docPrior = R.source_documents[1];

    const kpis = DATA.kpis.map((k) => {
      const delta = k.value_current - k.value_prior;
      const good = delta === 0 ? null : (delta > 0) === k.up_is_good;
      const arrow = delta > 0 ? "▲" : delta < 0 ? "▼" : "•";
      return `
        <div class="kpi ${k.kind === "derived" ? "kpi-derived" : ""}">
          <div class="kpi-label">${esc(k.label_pt)}</div>
          <div class="kpi-value">${fmtM(k.value_current)}<span class="kpi-unit">${T.axis_unit}</span></div>
          <div class="kpi-prior">${T.kpi_prior(PRI)} ${fmtM(k.value_prior)} ${T.axis_unit}</div>
          <div class="kpi-delta ${good === null ? "" : good ? "good" : "bad"}"><span aria-hidden="true">${arrow}</span>${fmtM(delta, { sign: true })} <span class="muted" style="font-weight:500">${T.kpi_vs(PRI)}</span></div>
          <div class="chip-row" style="margin-top:6px">
            ${k.kind === "derived"
              ? `<span class="badge badge-accent" title="${esc(k.formula_pt || "")}">${T.chip_derived}</span>`
              : `<span class="badge badge-neutral" title="${esc(k.source_ref)}">${T.chip_reported} · ${esc(k.source_ref)}</span>`}
          </div>
        </div>`;
    }).join("");

    const rows = DATA.summary_lines.map((l) => {
      const delta = l.value_current - l.value_prior;
      const cls = [l.level === 1 ? "lvl-1" : "", l.subtotal ? "subtotal" : "", l.total ? "total" : ""].join(" ");
      return `<tr class="${cls}">
        <td>${esc(l.label_pt)}</td>
        <td class="num">${fmtM(l.value_prior)}</td>
        <td class="num">${fmtM(l.value_current)}</td>
        <td class="num ${delta > 0 ? "delta-pos" : delta < 0 ? "delta-neg" : ""}">${fmtM(delta, { sign: true })}</td>
      </tr>`;
    }).join("");

    return `
      <div>
        <h1 class="page-title">${T.overview_title}</h1>
        <p class="page-sub">${esc(T.overview_sub(R.entity_name, CUR, PRI))}</p>
      </div>

      <section class="card" aria-label="${T.meta_entity}">
        <div class="meta-grid">
          <div class="meta-item"><div class="eyebrow">${T.meta_entity}</div><div class="meta-value">${esc(R.entity_name)}</div><div class="meta-note">${esc(R.entity_descriptor_pt)}</div></div>
          <div class="meta-item"><div class="eyebrow">${T.meta_period}</div><div class="meta-value">${esc(CUR)}</div><div class="meta-note">${T.period_range(R.current_period.start, R.current_period.end)}</div></div>
          <div class="meta-item"><div class="eyebrow">${T.meta_comparative}</div><div class="meta-value">${esc(PRI)}</div><div class="meta-note">${T.period_range(R.prior_period.start, R.prior_period.end)}</div></div>
          <div class="meta-item"><div class="eyebrow">${T.meta_units}</div><div class="meta-value">${esc(R.display_unit.label_pt)}</div><div class="meta-note">${esc(T.meta_units_value("", R.reported_unit.label_pt)).replace(/^; /, "")}</div></div>
          <div class="meta-item"><div class="eyebrow">${T.meta_source}</div><div class="meta-value">${esc(doc.title)}</div><div class="meta-note">${esc(doc.publisher)} · ${T.meta_published(fmtDate(doc.published_on))} · ${esc(docPrior.title)}</div></div>
        </div>
        <p class="small muted" style="margin-top:14px">${esc(T.meta_prepared(R.prepared_by, fmtDate(R.prepared_at)))}</p>
      </section>

      <section class="card conclusion">
        <div class="card-head">
          <div><div class="card-title">${T.conclusion_title}</div></div>
          <span class="badge badge-accent">${T.conclusion_chip}</span>
        </div>
        <p class="headline">${esc(DATA.conclusion.headline_pt)}</p>
        <div class="body">${DATA.conclusion.paragraphs_pt.map((p) => `<p>${esc(p)}</p>`).join("")}</div>
        <div class="eyebrow" style="margin-top:16px">${T.caveats_title}</div>
        <ul class="caveats">${DATA.conclusion.caveats_pt.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>
      </section>

      <section aria-label="${esc(T.comparison_title(PRI, CUR))}">
        <div class="card-head" style="margin-bottom:10px">
          <div><div class="card-title">${esc(T.comparison_title(PRI, CUR))}</div><div class="card-sub">${T.comparison_sub}</div></div>
        </div>
        <div class="kpi-grid">${kpis}</div>
      </section>

      <section class="card">
        <div class="card-head">
          <div><div class="card-title">${T.pl_title}</div><div class="card-sub">${T.pl_sub}</div></div>
          <span class="badge badge-neutral">${esc(T.statements.DR)} · ${esc(doc.title)}</span>
        </div>
        <table class="table">
          <thead><tr><th>${T.col_line}</th><th class="num">${esc(PRI)}</th><th class="num">${esc(CUR)}</th><th class="num">${T.col_delta}</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </section>

      <div class="cta-row">
        <a class="btn btn-primary" href="#/analysis">${T.open_analysis} <span aria-hidden="true">→</span></a>
      </div>`;
  }

  /* -------------------------------------------------------------- analysis */
  function renderAnalysis() {
    const pl = BRIDGES.pl, cf = BRIDGES.cf;
    const fpl = footing(pl), fcf = footing(cf);
    return `
      <div>
        <a class="btn-link small" href="#/overview">← ${T.back_overview}</a>
        <h1 class="page-title" style="margin-top:6px">${T.analysis_title}</h1>
        <p class="page-sub">${esc(T.analysis_sub(CUR, PRI))}</p>
      </div>

      ${bridgeCard(pl, {
        title: T.earnings_title,
        sub: T.earnings_sub(fmtM(pl.start.value), fmtM(pl.end.value), fmtM(pl.end.value - pl.start.value, { sign: true })),
        legendUp: T.legend_up_pl, legendDown: T.legend_down_pl, footing: fpl,
      })}

      ${bridgeCard(cf, {
        title: T.cash_title,
        sub: T.cash_sub(fmtM(cf.start.value), fmtM(cf.end.value), fmtM(cf.end.value - cf.start.value, { sign: true })),
        legendUp: T.legend_up_cf, legendDown: T.legend_down_cf, footing: fcf,
      })}`;
  }

  function bridgeCard(b, o) {
    const steps = bridgeSteps(b);
    const f = o.footing;
    const footText = f.ok
      ? T.footing_ok(fmtM(b.start.value), fmtM(f.sum, { sign: true }), fmtM(f.computed))
      : T.footing_bad(fmtM(b.start.value), fmtM(f.sum, { sign: true }), fmtM(f.computed), fmtM(b.end.value));
    const isPl = b.kind === "pl";

    const rows = steps.map((s) => {
      if (s.kind === "total") {
        return `<tr><td><b>${esc(s.label)}</b></td><td class="num">${T.not_applicable}</td><td class="num">${T.not_applicable}</td><td class="num"><b>${fmtM(s.value)}</b></td><td class="muted small">${esc(s.source_ref || "")}</td></tr>`;
      }
      const d = s.driver;
      const prior = d ? fmtM(isPl ? (d.nature === "expense" ? -d.value_prior : d.value_prior) : d.value_prior) : T.not_applicable;
      const cur = d ? fmtM(isPl ? (d.nature === "expense" ? -d.value_current : d.value_current) : d.value_current) : T.not_applicable;
      return `<tr class="clickable" data-driver="${esc(s.id)}" tabindex="0" role="button">
        <td>${esc(s.label)}</td>
        <td class="num">${prior}</td>
        <td class="num">${cur}</td>
        <td class="num ${s.value > 0 ? "delta-pos" : s.value < 0 ? "delta-neg" : ""}"><b>${fmtM(s.value, { sign: true })}</b></td>
        <td><button class="btn btn-sm" data-driver="${esc(s.id)}">${T.source_btn}</button></td>
      </tr>`;
    }).join("");

    return `
      <section class="card">
        <div class="card-head">
          <div><div class="card-title">${o.title}</div><div class="card-sub">${esc(o.sub)}</div></div>
          <div class="legend" aria-label="Legenda">
            <span class="legend-item"><span class="swatch up"></span>${o.legendUp}</span>
            <span class="legend-item"><span class="swatch down"></span>${o.legendDown}</span>
            <span class="legend-item"><span class="swatch total"></span>${T.legend_total}</span>
          </div>
        </div>
        <div class="wf-host" data-bridge="${b.kind}"></div>
        <div class="hint">
          <span>${T.hint_click}</span>
          <span class="footing ${f.ok ? "ok" : "bad"}">${esc(footText)}</span>
        </div>
        <p class="small muted" style="margin-top:4px">${esc(T.materiality_note(R.materiality_basis_pt))}</p>
        <details class="table-view" open>
          <summary>${T.table_view}</summary>
          <table class="table">
            <thead><tr>
              <th>${T.col_line}</th>
              <th class="num">${isPl ? esc(PRI) : esc(PRI) + " (" + T.col_flow.toLowerCase() + ")"}</th>
              <th class="num">${isPl ? esc(CUR) : esc(CUR) + " (" + T.col_flow.toLowerCase() + ")"}</th>
              <th class="num">${isPl ? T.col_impact : T.p_impact_cf}</th>
              <th>${T.col_source}</th>
            </tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </details>
      </section>`;
  }

  function mountWaterfalls() {
    document.querySelectorAll(".wf-host").forEach((host) => {
      const b = BRIDGES[host.dataset.bridge];
      host.innerHTML = renderWaterfall(bridgeSteps(b), b);
      wireWaterfall(host, b);
    });
    document.querySelectorAll("tr.clickable[data-driver], button[data-driver]").forEach((el) => {
      el.addEventListener("click", (e) => { e.stopPropagation(); lastTrigger = el; go(el.dataset.driver); });
      el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); lastTrigger = el; go(el.dataset.driver); } });
    });
  }

  function go(driverId) {
    location.hash = `#/analysis/driver/${encodeURIComponent(driverId)}`;
  }

  /* ------------------------------------------------------------- waterfall */
  function niceTicks(minM, maxM, count) {
    const raw = (maxM - minM) / count;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
    const ticks = [];
    for (let t = Math.ceil(minM / step) * step; t <= maxM + 1e-9; t += step) ticks.push(Number(t.toFixed(6)));
    return ticks;
  }

  function barPath(x, yTop, w, h, roundEnd) {
    const r = Math.min(4, w / 2, h / 2);
    if (roundEnd === "top") {
      return `M${x},${yTop + h} V${yTop + r} Q${x},${yTop} ${x + r},${yTop} H${x + w - r} Q${x + w},${yTop} ${x + w},${yTop + r} V${yTop + h} Z`;
    }
    return `M${x},${yTop} H${x + w} V${yTop + h - r} Q${x + w},${yTop + h} ${x + w - r},${yTop + h} H${x + r} Q${x},${yTop + h} ${x},${yTop + h - r} Z`;
  }

  function wrapLabel(label, max) {
    const words = label.split(" ");
    const lines = [""];
    words.forEach((w) => {
      const cur = lines[lines.length - 1];
      if (cur && (cur + " " + w).length > max) lines.push(w);
      else lines[lines.length - 1] = cur ? cur + " " + w : w;
    });
    if (lines.length > 2) { lines[1] = lines.slice(1).join(" "); lines.length = 2; if (lines[1].length > max + 4) lines[1] = lines[1].slice(0, max + 2) + "…"; }
    return lines;
  }

  function renderWaterfall(steps, b) {
    const W = 960, H = 380, mL = 60, mR = 20, mT = 30, mB = 66;
    const plotW = W - mL - mR, plotH = H - mT - mB;
    const div = R.reported_unit.divisor_to_display;

    let level = 0;
    const bars = steps.map((s) => {
      let from, to;
      if (s.kind === "total") { from = 0; to = s.value; level = s.value; }
      else { from = level; to = level + s.value; level = to; }
      return { ...s, from, to };
    });

    const vals = bars.flatMap((x) => [x.from, x.to]).concat([0]);
    let vMin = Math.min(...vals) / div, vMax = Math.max(...vals) / div;
    const pad = Math.max((vMax - vMin) * 0.14, 1);
    vMin -= pad; vMax += pad;
    const y = (k) => mT + ((vMax - k / div) / (vMax - vMin)) * plotH;
    const ticks = niceTicks(vMin, vMax, 6);

    const slotW = plotW / bars.length;
    const barW = Math.min(24, slotW * 0.5);

    let svg = `<svg class="wf" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(b.kind === "pl" ? T.earnings_title : T.cash_title)}">`;
    // gridlines + ticks
    ticks.forEach((t) => {
      const yy = y(t * div);
      svg += `<line class="${t === 0 ? "zero" : "grid"}" x1="${mL}" x2="${W - mR}" y1="${yy.toFixed(1)}" y2="${yy.toFixed(1)}"/>`;
      svg += `<text class="tick" x="${mL - 8}" y="${(yy + 3.5).toFixed(1)}" text-anchor="end">${fmtNum(t, 0)}</text>`;
    });
    svg += `<text class="tick" x="${mL - 8}" y="${mT - 14}" text-anchor="end">${T.axis_unit}</text>`;

    // connectors
    for (let i = 0; i < bars.length - 1; i++) {
      const yy = y(bars[i].to).toFixed(1);
      const x1 = mL + slotW * i + slotW / 2 + barW / 2;
      const x2 = mL + slotW * (i + 1) + slotW / 2 - barW / 2;
      svg += `<line class="connector" x1="${x1.toFixed(1)}" x2="${x2.toFixed(1)}" y1="${yy}" y2="${yy}"/>`;
    }

    // bars
    bars.forEach((bar, i) => {
      const cx = mL + slotW * i + slotW / 2;
      const x = cx - barW / 2;
      const yA = y(bar.from), yB = y(bar.to);
      const top = Math.min(yA, yB);
      const h = Math.max(Math.abs(yA - yB), 2);
      const up = bar.to >= bar.from;
      const cls = bar.kind === "total" ? "bar-total" : up ? "bar-up" : "bar-down";
      const roundEnd = bar.kind === "total" ? (bar.value >= 0 ? "top" : "bottom") : (up ? "top" : "bottom");
      const labelText = bar.kind === "total" ? fmtM(bar.value) : fmtM(bar.value, { sign: true });
      const labelY = roundEnd === "top" ? top - 7 : top + h + 15;
      const lines = wrapLabel(bar.label, 15);
      const aria = `${bar.label}: ${labelText} ${T.axis_unit}`;
      svg += `<g class="slot ${bar.clickable ? "clickable" : ""}" data-id="${esc(bar.id)}" ${bar.clickable ? `tabindex="0" role="button" aria-label="${esc(aria)}"` : `aria-label="${esc(aria)}"`}>`;
      svg += `<rect class="hit" x="${(mL + slotW * i).toFixed(1)}" y="${mT}" width="${slotW.toFixed(1)}" height="${plotH + mB - 10}"/>`;
      svg += `<path class="bar ${cls}" d="${barPath(x, top, barW, h, roundEnd)}"/>`;
      svg += `<text class="val" x="${cx.toFixed(1)}" y="${labelY.toFixed(1)}">${labelText}</text>`;
      svg += `<text class="cat" x="${cx.toFixed(1)}" y="${H - mB + 20}">${lines.map((l, j) => `<tspan x="${cx.toFixed(1)}" dy="${j === 0 ? 0 : 14}">${esc(l)}</tspan>`).join("")}</text>`;
      svg += `</g>`;
    });
    svg += `</svg>`;
    return svg;
  }

  function wireWaterfall(host, b) {
    const steps = bridgeSteps(b);
    const byId = Object.fromEntries(steps.map((s) => [s.id, s]));
    const tip = document.getElementById("tooltip");
    host.querySelectorAll(".slot").forEach((g) => {
      const s = byId[g.dataset.id];
      const open = () => { if (!s.clickable) return; lastTrigger = g; go(s.id); };
      g.addEventListener("click", open);
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
      g.addEventListener("mouseenter", () => { tip.innerHTML = tooltipHtml(s, b); tip.hidden = false; });
      g.addEventListener("mousemove", (e) => {
        const pad = 14, w = tip.offsetWidth, h = tip.offsetHeight;
        let x = e.clientX + pad, yy = e.clientY + pad;
        if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
        if (yy + h > window.innerHeight - 8) yy = e.clientY - h - pad;
        tip.style.left = x + "px"; tip.style.top = yy + "px";
      });
      g.addEventListener("mouseleave", () => { tip.hidden = true; });
    });
  }

  function tooltipHtml(s, b) {
    if (s.kind === "total") {
      return `<b>${esc(s.label)}</b><div class="tt-row"><span>${esc(T.axis_unit)}</span><span>${fmtM(s.value)}</span></div><div class="tt-muted">${esc(s.source_ref || "")}</div>`;
    }
    const d = s.driver;
    let rows = "";
    if (d) {
      if (b.kind === "pl") {
        rows += `<div class="tt-row"><span>${esc(PRI)}</span><span>${fmtM(d.value_prior)}</span></div><div class="tt-row"><span>${esc(CUR)}</span><span>${fmtM(d.value_current)}</span></div>`;
      } else {
        rows += `<div class="tt-row"><span>${esc(PRI)}</span><span>${fmtM(d.value_prior, { sign: true })}</span></div>`;
      }
    } else {
      rows += `<div class="tt-muted">${esc(s.components.map((c) => c.short_label_pt).join(", "))}</div>`;
    }
    return `<b>${esc(s.label)}</b>${rows}<div class="tt-row"><span>${b.kind === "pl" ? T.p_impact_pl : T.p_impact_cf}</span><span><b>${fmtM(s.value, { sign: true })} ${T.axis_unit}</b></span></div><div class="tt-muted">${T.source_btn} →</div>`;
  }

  /* ----------------------------------------------------------- source panel */
  function openPanel(id) {
    const found = findDriver(id);
    const panel = document.getElementById("panel");
    const scrim = document.getElementById("scrim");
    if (!found) { closePanel(); return; }
    panel.innerHTML = found.synthetic ? renderGroupPanel(found) : renderDriverPanel(found.driver, found.bridge);
    panel.hidden = false; scrim.hidden = false;
    panel.scrollTop = 0;
    panel.querySelector(".panel-close").focus();
    panel.querySelectorAll("[data-driver]").forEach((el) => el.addEventListener("click", () => go(el.dataset.driver)));
  }

  function closePanel() {
    const panel = document.getElementById("panel");
    const scrim = document.getElementById("scrim");
    const wasOpen = !panel.hidden;
    panel.hidden = true; scrim.hidden = true;
    if (wasOpen && lastTrigger && document.body.contains(lastTrigger)) lastTrigger.focus();
  }

  function dismissPanel() {
    if (parseRoute().driverId) location.hash = "#/analysis";
  }

  function docById(id) { return R.source_documents.find((d) => d.id === id); }

  function renderSources(sources) {
    return `<ul class="sources">${sources.map((s) => {
      const doc = docById(s.document_id);
      return `<li class="source">
        <span class="page-pill">${T.p_page} ${esc(s.page)}</span>
        <div><div class="doc">${esc(doc ? doc.title : s.document_id)}${s.note ? ` · ${esc(s.note)}` : ""}</div>
        <div class="doc-meta">${esc(s.table_pt || "")}${doc ? ` · ${esc(doc.publisher)}, ${T.meta_published(fmtDate(doc.published_on))}` : ""}</div></div>
      </li>`;
    }).join("")}</ul>`;
  }

  function renderDriverPanel(d, b) {
    const isPl = b.kind === "pl";
    const impact = impactOf(d);
    const material = Math.abs(impact) >= R.materiality_threshold;
    const unitLabel = R.reported_unit.label_pt;
    const deltaReported = d.value_current - d.value_prior;

    const reportedTable = isPl
      ? `<table class="mini-table">
          <thead><tr><th>${esc(T.nature[d.nature])}</th><th class="num">${esc(PRI)}</th><th class="num">${esc(CUR)}</th><th class="num">${T.col_delta}</th></tr></thead>
          <tbody><tr><td>${esc(d.statement_line_pt)}${d.disaggregation_note ? ` <span class="muted">(${esc(d.disaggregation_note)})</span>` : ""}</td>
            <td class="num">${fmtK(d.value_prior)}</td><td class="num">${fmtK(d.value_current)}</td><td class="num">${fmtK(deltaReported, { sign: true })}</td></tr></tbody>
        </table>`
      : `<table class="mini-table">
          <thead><tr><th>${esc(T.nature[d.nature])}</th><th class="num">${esc(PRI)}</th><th class="num">${esc(CUR)}</th></tr></thead>
          <tbody><tr><td>${esc(d.statement_line_pt)}</td><td class="num">${fmtK(d.value_prior, { sign: true })}</td><td class="num">${fmtK(d.value_current, { sign: true })}</td></tr></tbody>
        </table>`;

    const calcRows = d.calculation.inputs.map((i) => `<tr><td>${esc(i.label_pt)}</td><td class="num">${fmtK(i.value, { sign: i.value < 0 })}</td></tr>`).join("");

    return `
      <div class="panel-top">
        <div>
          <div class="eyebrow">${T.p_eyebrow} · ${esc(T.statements[d.statement] || d.statement)}</div>
          <h2 class="panel-title" id="panel-title">${esc(d.short_label_pt)}</h2>
          <div class="panel-acct"><q>${esc(d.accounting_label_pt)}</q></div>
        </div>
        <button class="panel-close" type="button" aria-label="${T.p_close}" onclick="FS_FINANCE.dismiss()">×</button>
      </div>

      <div class="impact-row">
        <div class="impact-value ${impact > 0 ? "pos" : impact < 0 ? "neg" : ""}">${fmtM(impact, { sign: true })}<span class="unit">${T.axis_unit}</span></div>
        <div class="chip-row">
          <span class="badge ${impact >= 0 ? "badge-up" : "badge-down"}">${isPl ? T.p_impact_pl : T.p_impact_cf}</span>
          <span class="badge badge-neutral">${material ? T.p_material : T.p_immaterial}</span>
          <span class="badge badge-neutral">${esc(T.groups[d.group] || d.group)}</span>
        </div>
      </div>

      <section class="block">
        <div class="block-head"><span class="eyebrow">${T.p_fact}</span><span class="small muted">${T.p_fact_hint}</span></div>
        <div class="eyebrow" style="font-weight:500;text-transform:none;letter-spacing:0">${esc(T.p_reported_values(unitLabel))}</div>
        ${reportedTable}
        <dl class="kv">
          <dt>${T.p_statement}</dt><dd>${esc(T.statements[d.statement] || d.statement)}</dd>
          <dt>${T.p_statement_line}</dt><dd>${esc(d.statement_line_pt)}</dd>
          <dt>${T.p_note}</dt><dd>${esc(d.disaggregation_note || T.not_applicable)}</dd>
          <dt>${T.p_standard}</dt><dd>${esc(d.standard_ref)}</dd>
        </dl>
        <p style="margin-top:10px">${esc(d.reported_fact_pt)}</p>
        <div class="eyebrow" style="margin-top:12px">${T.p_sources}</div>
        ${renderSources(d.sources)}
      </section>

      <section class="block">
        <div class="block-head"><span class="eyebrow">${T.p_calc}</span><span class="small muted">${esc(unitLabel)}</span></div>
        <div class="formula">${esc(d.calculation.formula_pt)}</div>
        <table class="mini-table">
          <tbody>
            ${calcRows}
            <tr class="result"><td>${isPl ? T.p_impact_pl : T.p_impact_cf}</td><td class="num">${fmtK(impact, { sign: true })} <span class="muted">${esc(T.p_in_display(fmtM(impact, { sign: true })))}</span></td></tr>
          </tbody>
        </table>
      </section>

      <section class="block block-interp">
        <div class="block-head"><span class="eyebrow">${T.p_interp}</span><span class="small muted">${T.p_interp_hint}</span></div>
        <p>${esc(d.interpretation.text_pt)}</p>
        <div class="meta">
          <span><b>${T.p_author}:</b> ${esc(d.interpretation.author)}</span>
          <span><b>${T.p_date}:</b> ${fmtDate(d.interpretation.date)}</span>
          <span><b>${T.p_confidence}:</b> ${esc(T.confidence[d.interpretation.confidence] || d.interpretation.confidence)}</span>
          <span><b>${T.p_method}:</b> ${esc(d.interpretation.method_pt)}</span>
        </div>
      </section>`;
  }

  function renderGroupPanel(g) {
    const isPl = g.bridge.kind === "pl";
    const total = g.components.reduce((s, c) => s + impactOf(c), 0);
    return `
      <div class="panel-top">
        <div>
          <div class="eyebrow">${T.p_eyebrow} · ${esc(isPl ? T.statements.DR : T.statements.DFC)}</div>
          <h2 class="panel-title" id="panel-title">${esc(g.label)}</h2>
          <div class="panel-acct">${esc(T.p_components_hint(fmtM(R.materiality_threshold)))}</div>
        </div>
        <button class="panel-close" type="button" aria-label="${T.p_close}" onclick="FS_FINANCE.dismiss()">×</button>
      </div>
      <div class="impact-row">
        <div class="impact-value ${total > 0 ? "pos" : total < 0 ? "neg" : ""}">${fmtM(total, { sign: true })}<span class="unit">${T.axis_unit}</span></div>
        <div class="chip-row"><span class="badge ${total >= 0 ? "badge-up" : "badge-down"}">${isPl ? T.p_impact_pl : T.p_impact_cf}</span><span class="badge badge-neutral">${T.p_immaterial}</span></div>
      </div>
      <section class="block">
        <div class="block-head"><span class="eyebrow">${T.p_components}</span></div>
        <ul class="components">
          ${g.components.map((c) => `<li><button class="btn-link" data-driver="${esc(c.id)}">${esc(c.accounting_label_pt)}</button><span class="num">${fmtM(impactOf(c), { sign: true })} ${T.axis_unit}</span></li>`).join("")}
        </ul>
      </section>`;
  }

  /* ----------------------------------------------------------------- boot */
  window.FS_FINANCE = { dismiss: dismissPanel, data: DATA, impactOf, footing: () => ({ pl: footing(BRIDGES.pl), cf: footing(BRIDGES.cf) }) };
  document.getElementById("scrim").addEventListener("click", dismissPanel);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") dismissPanel(); });
  window.addEventListener("hashchange", render);
  if (!location.hash) location.replace("#/overview");
  render();
})();
