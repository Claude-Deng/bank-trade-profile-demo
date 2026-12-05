/* W1 entity tabs, KPI strip and event timeline */
(function () {
  if (window.__gtiTabs) return;
  window.__gtiTabs = true;

  const css = document.createElement("style");
  css.textContent = `
  .etabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin:6px 0 14px;overflow-x:auto}
  .etab{border:0;background:transparent;padding:10px 14px;font-size:13px;color:var(--ink-2);
    border-bottom:2px solid transparent;cursor:pointer;white-space:nowrap;font-weight:600}
  .etab b{font-weight:700;color:var(--ink);margin-left:6px}
  .etab.on{color:var(--navy);border-bottom-color:var(--cyan)}
  .tab-pane{display:none}
  .tab-pane.on{display:block}
  .kpi-strip{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:10px;margin-bottom:14px}
  @media(max-width:1280px){.kpi-strip{grid-template-columns:repeat(4,minmax(0,1fr))}}
  @media(max-width:680px){.kpi-strip{grid-template-columns:repeat(2,minmax(0,1fr))}}
  .kpi-cell{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px}
  .kpi-cell .k{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--ink-3);font-weight:700}
  .kpi-cell .v{font-size:19px;font-weight:700;color:var(--ink);margin-top:4px;line-height:1.15}
  .kpi-cell .s{font-size:10.5px;color:var(--ink-3);margin-top:2px}
  .ev-sum{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 12px}
  .ev-chip{border:1px solid var(--line);background:#fff;border-radius:999px;padding:6px 11px;font-size:12px;cursor:pointer}
  .ev-chip.on{border-color:var(--cyan);color:var(--navy);background:var(--tint-2)}
  .ev-chip b{margin-left:6px}
  .ev-list{display:flex;flex-direction:column}
  .ev-item{display:grid;grid-template-columns:92px 84px 1fr 110px 92px;gap:10px;padding:10px 4px;
    border-bottom:1px solid var(--line);align-items:center;font-size:12.5px}
  .ev-item:last-child{border-bottom:0}
  .ev-item .d{color:var(--ink-3);font-variant-numeric:tabular-nums}
  .ev-item .t{color:var(--ink);font-weight:600}
  .ev-item .x{color:var(--ink-2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .ev-item .a{text-align:right;font-variant-numeric:tabular-nums}
  .sev{display:inline-block;padding:2px 7px;border-radius:6px;font-size:10.5px;font-weight:700}
  .sev.s1{background:var(--tint-2);color:var(--ink-2)}
  .sev.s2{background:#FDF0DC;color:#B06A00}
  .sev.s3{background:#FBE3E3;color:#B42318}
  .mini-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:14px}
  @media(max-width:980px){.mini-grid{grid-template-columns:1fr}}
  .mini{border:1px solid var(--line);background:#fff;border-radius:10px;padding:12px 14px}
  .mini h4{margin:0 0 8px;font-size:12.5px;color:var(--ink-2);font-weight:700}
  .mini .row{display:flex;justify-content:space-between;gap:10px;padding:5px 0;font-size:12px;border-bottom:1px dashed var(--line)}
  .mini .row:last-child{border-bottom:0}
  .mini .row span:first-child{color:var(--ink-2)}
  .mini .row span:last-child{font-weight:600;font-variant-numeric:tabular-nums}
  `;
  document.head.appendChild(css);

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function fmt(usd) {
    const n = Number(usd || 0);
    if (!n) return "—";
    if (n >= 1e6) return "$" + (n / 1e6).toFixed(1) + "M";
    if (n >= 1e3) return "$" + (n / 1e3).toFixed(0) + "K";
    return "$" + n.toFixed(0);
  }

  function sev(n) { return `<span class="sev s${n || 1}">${n === 3 ? "高" : n === 2 ? "中" : "低"}</span>`; }

  function overviewPane(ctx) {
    const { e, rel, ev, t } = ctx;
    const c = (rel && rel.coverage) || {};
    const idn = (e.identifiers || [])[0] || {};
    const counts = ev.counts || {};
    const kpis = [
      [t("kpi.export"), fmt(c.export_usd), t("kpi.scope_lifetime")],
      [t("kpi.import"), fmt(c.import_usd), t("kpi.scope_lifetime")],
      [t("kpi.markets"), c.markets || 0, t("kpi.scope_lifetime")],
      [t("kpi.capital"), e.registered_capital ? fmt(e.registered_capital) : "—", t("kpi.asof")],
      [t("kpi.shareholders"), e.shareholder_count != null ? e.shareholder_count : "—", t("kpi.asof")],
      [t("kpi.officers"), e.officer_count != null ? e.officer_count : "—", t("kpi.asof")],
      [t("kpi.events"), ev.total || 0, t("kpi.last") + " " + (ev.latest || "—")],
      [t("kpi.licenses"), e.license_count != null ? e.license_count : "—", t("kpi.asof")],
    ];
    const strip = kpis.map(([k, v, s]) => `<div class="kpi-cell">
        <div class="k">${esc(k)}</div><div class="v">${esc(String(v))}</div><div class="s">${esc(s)}</div>
      </div>`).join("");

    const riskRows = Object.entries(counts).filter(([, n]) => n).map(([k, n]) => `<div class="row">
        <span>${esc(t("ev.cat." + k))}</span><span>${n}</span></div>`).join("")
      || `<div class="row"><span>${esc(t("ev.none"))}</span><span>0</span></div>`;

    const recent = (ev.items || []).slice(0, 5).map((it) => `<div class="row">
        <span>${esc(it.event_date)} · ${esc(t("ev.cat." + it.category))}</span>
        <span>${esc(t("ev.type." + it.event_type))}</span></div>`).join("")
      || `<div class="row"><span>${esc(t("ev.none"))}</span><span>—</span></div>`;

    const tradeMini = (rel.markets || []).slice(0, 5).map((m) => `<div class="row">
        <span>${esc(m.country_name || m.label || m.code)}</span><span>${fmt(m.export_usd)}</span></div>`).join("")
      || `<div class="row"><span>${esc(t("ev.none"))}</span><span>—</span></div>`;

    return `<div class="tab-pane" id="tab-overview">
      <div class="kpi-strip">${strip}</div>
      <div class="mini-grid">
        <div class="mini"><h4>${esc(t("ov.risk"))} · ${ev.total || 0}</h4>${riskRows}</div>
        <div class="mini"><h4>${esc(t("ov.recent"))}</h4>${recent}</div>
        <div class="mini"><h4>${esc(t("ov.markets"))}</h4>${tradeMini}</div>
      </div>
    </div>`;
  }

  function riskPane(ctx) {
    const { ev, t, uid } = ctx;
    const chips = [["all", t("ev.all"), ev.total || 0]].concat(
      Object.keys(ev.counts || {}).map((k) => [k, t("ev.cat." + k), ev.counts[k] || 0])
    ).map(([k, label, n]) => `<button class="ev-chip${k === "all" ? " on" : ""}" data-cat="${k}">${esc(label)}<b>${n}</b></button>`).join("");

    const items = (ev.items || []).map((it) => `<div class="ev-item" data-cat="${it.category}">
        <span class="d">${esc(it.event_date)}</span>
        <span>${sev(it.severity)}</span>
        <span class="t">${esc(t("ev.type." + it.event_type))}<span class="x"> ${esc(it.detail || "")}</span></span>
        <span class="a">${it.amount_usd ? esc(fmt(it.amount_usd)) : "—"}</span>
        <span class="a">${esc(t("ev.status." + (it.status || "effective")))}</span>
      </div>`).join("") || `<div class="empty">${esc(t("ev.none"))}</div>`;

    return `<div class="tab-pane" id="tab-risk">
      <div class="card">
        <div class="card-head"><div><h3>${esc(t("risk.title"))}</h3>
          <div class="sub">${esc(t("risk.sub"))}</div></div>
          <span class="mute">${esc(t("risk.window"))}</span></div>
        <div class="ev-sum">${chips}</div>
        <div class="ev-list" id="ev-list">${items}</div>
      </div>
    </div>`;
  }

  window.mountEntityTabs = function (view, ctx) {
    const children = Array.from(view.children);
    if (children.length < 2) return;
    const identity = children[0];
    const rest = children.slice(1);

    const trade = document.createElement("div");
    trade.className = "tab-pane";
    trade.id = "tab-trade";
    rest.forEach((el) => trade.appendChild(el));

    const bar = document.createElement("div");
    bar.className = "etabs";
    const t = ctx.t;
    const tabs = [
      ["overview", t("tab.overview"), null],
      ["risk", t("tab.risk"), (ctx.ev && ctx.ev.total) || 0],
      ["trade", t("tab.trade"), (ctx.rel && ctx.rel.coverage && ctx.rel.coverage.markets) || 0],
    ];
    bar.innerHTML = tabs.map(([k, label, n], i) =>
      `<button class="etab${i === 0 ? " on" : ""}" data-tab="${k}">${esc(label)}${n != null ? `<b>${n}</b>` : ""}</button>`
    ).join("");

    const overview = document.createElement("div");
    overview.innerHTML = overviewPane(ctx);
    const risk = document.createElement("div");
    risk.innerHTML = riskPane(ctx);

    view.appendChild(trade);
    view.appendChild(overview.firstElementChild);
    view.appendChild(risk.firstElementChild);
    view.insertBefore(bar, view.children[1]);

    function show(key) {
      ["overview", "risk", "trade"].forEach((k) => {
        const el = view.querySelector("#tab-" + k);
        if (el) el.classList.toggle("on", k === key);
      });
      bar.querySelectorAll(".etab").forEach((b) => b.classList.toggle("on", b.dataset.tab === key));
    }
    bar.addEventListener("click", (e) => {
      const b = e.target.closest(".etab");
      if (b) show(b.dataset.tab);
    });
    show("overview");

    const chips = view.querySelector(".ev-sum");
    if (chips) {
      chips.addEventListener("click", (e) => {
        const b = e.target.closest(".ev-chip");
        if (!b) return;
        chips.querySelectorAll(".ev-chip").forEach((c) => c.classList.toggle("on", c === b));
        const cat = b.dataset.cat;
        view.querySelectorAll("#ev-list .ev-item").forEach((it) => {
          it.style.display = cat === "all" || it.dataset.cat === cat ? "" : "none";
        });
      });
    }
  };
})();
