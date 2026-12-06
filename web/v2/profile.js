/* Company profile tabs: overview, registration & ownership, people & group, risk, licences, trade. */
(function () {
  "use strict";

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }
  function fmt(usd) {
    if (usd == null || isNaN(usd)) return "—";
    const n = Number(usd);
    if (Math.abs(n) >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
    if (Math.abs(n) >= 1e6) return "$" + (n / 1e6).toFixed(2) + "M";
    if (Math.abs(n) >= 1e3) return "$" + (n / 1e3).toFixed(0) + "K";
    return "$" + n.toFixed(0);
  }
  function pct(v) { return v == null ? "—" : Number(v).toFixed(1) + "%"; }
  function plabel(x) {
    return x.label_zh || x.label_en || x.label || x.label_vi || x.chapter || x.hs_chapter || "—";
  }

  function trim(s, n) {
    s = String(s == null ? "" : s).replace(/\s+/g, " ").trim();
    return s.length > n ? s.slice(0, n - 1) + "…" : s;
  }

  function num(v) { return v == null ? "—" : Number(v).toLocaleString("en-US"); }
  function T(k, v) {
    var lang = (window.STATE && window.STATE.lang) || localStorage.getItem("gti.lang") || "en";
    return window.L ? window.L(lang, k, v) : k;
  }

  function injectStyles() {
    if (document.getElementById("gti-tabs-style")) return;
    const css = `
    .gnode text{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}
  .etabs{display:flex;gap:22px;border-bottom:1px solid #e3e9f0;margin:18px 0 18px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
.etabs::-webkit-scrollbar{display:none}
.etab{flex:0 0 auto}
    .etab{border:0;background:none;padding:10px 2px;font:600 13.5px/1.2 var(--font,inherit);color:#5b6f82;cursor:pointer;position:relative}
    .etab .n{display:inline-block;margin-left:6px;padding:1px 6px;border-radius:9px;background:#eef3f8;color:#33506b;font-size:11px}
    .etab.on{color:#102a43}
    .etab.on:after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:#1675b9}
    .tab-pane{display:none}.tab-pane.on{display:block}
    .kpi-strip{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:14px}
    .kpi-cell{background:#fff;border:1px solid #e3e9f0;border-radius:12px;padding:12px 14px}
    .kpi-cell .k{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#7c8fa3}
    .kpi-cell .v{font:700 22px/1.2 var(--font,inherit);color:#102a43;margin-top:4px}
    .kpi-cell .s{font-size:11px;color:#8b9cad;margin-top:2px}
    .mini-grid{display:grid;grid-template-columns:1.15fr 1fr 1fr;gap:14px}
    .mini-grid .card{margin:0}
    .kv{display:grid;grid-template-columns:104px 1fr;gap:6px 12px;font-size:12.5px;margin:0}
    .kv dt{color:#7c8fa3}.kv dd{margin:0;color:#1c2f42}
    .mini-grid .ev-row{grid-template-columns:76px 40px minmax(96px,1fr) 64px 52px;gap:8px;font-size:12px}
  .ev-row{display:grid;grid-template-columns:88px 62px 1fr 92px 74px;gap:10px;align-items:center;padding:9px 0;border-bottom:1px dashed #e8eef4;font-size:12.5px}
    .ev-row:last-child{border-bottom:0}
    .ev-date{color:#7c8fa3;font-variant-numeric:tabular-nums;white-space:nowrap}
    .sev{display:inline-block;padding:1px 7px;border-radius:9px;font-size:11px;font-weight:600}
    .sev.h{background:#fdecec;color:#b3261e}.sev.m{background:#fff4e2;color:#a35a00}.sev.l{background:#eef3f8;color:#33506b}
    .ev-type{font-weight:600;color:#21384d;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .ev-amt{text-align:right;font-variant-numeric:tabular-nums;color:#21384d}
    .ev-status{text-align:right;color:#5b6f82}
    .chips{display:flex;gap:8px;flex-wrap:wrap;margin:4px 0 12px}
    .chip{border:1px solid #dbe4ee;background:#fff;border-radius:999px;padding:4px 10px;font-size:12px;color:#4a6076;cursor:pointer}
    .chip.on{background:#102a43;color:#fff;border-color:#102a43}
    .tbl{width:100%;border-collapse:collapse;font-size:12.5px}
    .tbl th{text-align:left;color:#fff;background:#102a43;padding:8px 10px;font-weight:600;font-size:11px;letter-spacing:.04em}
    .tbl td{padding:9px 10px;border-bottom:1px solid #edf2f7;color:#1c2f42;cursor:pointer}
    .tbl tr:hover td{background:#f6f9fc}
    .tbl .r{text-align:right;font-variant-numeric:tabular-nums}
    .link{color:#1675b9;text-decoration:none;font-weight:600}
    .badge{display:inline-block;padding:1px 7px;border-radius:9px;font-size:11px;background:#eef3f8;color:#33506b}
    .badge.exp{background:#fdecec;color:#b3261e}
    .drawer-mask{position:fixed;inset:0;background:rgba(11,31,51,.28);z-index:60;display:none}
    .drawer-mask.on{display:block}
    .drawer{position:fixed;top:0;right:0;height:100%;width:520px;max-width:92vw;background:#fff;z-index:61;transform:translateX(100%);transition:transform .22s ease;display:flex;flex-direction:column}
    .drawer.on{transform:none}
    .drawer .h{display:flex;align-items:center;gap:10px;padding:16px 18px;border-bottom:1px solid #e8eef4}
    .drawer .h b{font-size:14px}
    .drawer .b{padding:16px 18px;overflow:auto;flex:1}
    .drawer .f{padding:12px 18px;border-top:1px solid #e8eef4;display:flex;gap:10px;justify-content:flex-end}
    .btn{border:1px solid #dbe4ee;background:#fff;border-radius:9px;padding:7px 12px;font-size:12.5px;cursor:pointer;color:#21384d}
    .btn.primary{background:#102a43;color:#fff;border-color:#102a43}
    .empty{padding:26px;text-align:center;color:#7c8fa3;font-size:12.5px}
    @media(max-width:860px){.kpi-strip{grid-template-columns:repeat(2,1fr)}.mini-grid{grid-template-columns:1fr}}
    `;
    const st = document.createElement("style");
    st.id = "gti-tabs-style";
    st.textContent = css;
    document.head.appendChild(st);
  }

  function drawer(title, rows, opts) {
    injectStyles();
    let mask = document.getElementById("gt-drawer-mask");
    if (!mask) {
      mask = document.createElement("div");
      mask.id = "gt-drawer-mask";
      mask.className = "drawer-mask";
      mask.innerHTML = '<aside class="drawer" id="gt-drawer"><div class="h"><b id="gt-drawer-title"></b><span class="badge" id="gt-drawer-type"></span><span style="flex:1"></span><button class="btn" id="gt-drawer-x">×</button></div><div class="b" id="gt-drawer-body"></div><div class="f" id="gt-drawer-foot"></div></aside>';
      document.body.appendChild(mask);
      mask.addEventListener("click", (e) => { if (e.target === mask) close(); });
      document.getElementById("gt-drawer-x").addEventListener("click", close);
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
    }
    function close() { mask.classList.remove("on"); }
    document.getElementById("gt-drawer-title").textContent = title;
    document.getElementById("gt-drawer-type").textContent = (opts && opts.type) || "";
    document.getElementById("gt-drawer-body").innerHTML = rows;
    const foot = document.getElementById("gt-drawer-foot");
    foot.innerHTML = "";
    if (opts && opts.href) {
      const a = document.createElement("a");
      a.className = "btn primary";
      a.href = opts.href;
      a.textContent = opts.hrefLabel || "Open";
      foot.appendChild(a);
    }
    const b = document.createElement("button");
    b.className = "btn";
    b.textContent = "Close";
    b.addEventListener("click", close);
    foot.appendChild(b);
    mask.classList.add("on");
  }

  function kv(rows) {
    return '<dl class="kv">' + rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v == null || v === "" ? "—" : esc(v)}</dd>`).join("") + "</dl>";
  }

  function sevClass(s) { return s >= 3 ? "h" : s === 2 ? "m" : "l"; }
  function sevLabel(s) { const k = s >= 3 ? "high" : s === 2 ? "med" : "low"; return (typeof T === "function" && T("ev.sev." + k)) || k.toUpperCase(); }

  /* ---------------- panes ---------------- */

  function overviewPane(e, rel, ev, ctx) {
    const c = (rel && rel.coverage) || {};
    const counts = ev && ev.counts ? ev.counts : {};
    const riskCount = (counts.judicial || 0) + (counts.admin || 0) + (counts.operation || 0);
    const cell = (k, v, s) => `<div class="kpi-cell"><div class="k">${esc(k)}</div><div class="v">${v}</div><div class="s">${esc(s || "")}</div></div>`;
    const riskRows = Object.entries(counts).filter(([k]) => k !== "all").map(([k, v]) =>
      `<div class="ev-row"><div class="ev-date"></div><div></div><div class="ev-type">${esc(T("ev.cat." + k, {}) || k)}</div><div class="ev-amt">${v}</div><div></div></div>`).join("");
    const recent = (ev.items || []).slice(0, 5).map((x) =>
      `<div class="ev-row"><div class="ev-date">${esc(x.event_date)}</div><div><span class="sev ${sevClass(x.severity)}">${sevLabel(x.severity)}</span></div><div class="ev-type">${esc(x.title_zh || x.title_en)}</div><div class="ev-amt">${x.amount_usd ? fmt(x.amount_usd) : "—"}</div><div class="ev-status">${esc(T("ev.status." + (x.status || ""), {}) || (x.status || ""))}</div></div>`).join("")
      || `<div class="empty">${esc(T("ev.none"))}</div>`;
    const markets = ((rel && rel.markets) || []).slice(0, 5).map((m) =>
      `<div class="ev-row"><div class="ev-date"></div><div></div><div class="ev-type">${esc(document.documentElement.lang === "zh" ? (m.label || m.label_en) : (m.label_en || m.label || m.code))}</div><div class="ev-amt">${fmt(m.export_usd || m.company_export_usd || m.usd)}</div><div class="ev-status">${pct(m.share_pct)}</div></div>`).join("")
      || `<div class="empty">—</div>`;
    const x = ((ctx && ctx.ext) || {}).profile || null;
    const intro = x && (x.intro_zh || x.intro_en) ? `
      <div class="card" style="margin-bottom:14px">
        <div class="card-head"><div><h3>${esc(T("dx.intro"))}</h3><div class="sub">${esc((x.industry_zh || "") + (x.founded_year ? " · " + T("dx.founded") + " " + x.founded_year : ""))}</div></div></div>
        <div style="padding:0 16px 16px">
          <p style="margin:6px 0 12px;line-height:1.7">${esc(document.documentElement.lang === "zh" ? x.intro_zh : (x.intro_en || x.intro_zh))}</p>
          <div class="mini-grid" style="grid-template-columns:repeat(3,minmax(0,1fr))">
            <div><div class="k">${esc(T("dx.model"))}</div><div>${esc(x.business_model_zh || x.business_model_en || "—")}</div></div>
            <div><div class="k">${esc(T("dx.customers"))}</div><div>${esc(x.customers_zh || x.customers_en || "—")}</div></div>
            <div><div class="k">${esc(T("dx.certs"))}</div><div>${esc((x.certifications || []).join("、") || "—")}</div></div>
          </div>
          ${(x.milestones || []).length ? `<div style="margin-top:12px"><div class="k" style="font-size:11px;color:#6B7C8C;text-transform:uppercase;letter-spacing:.04em">${esc(T("dx.milestones"))}</div>
            <ul style="margin:6px 0 0;padding-left:18px;line-height:1.9">${(x.milestones || []).map((m) => `<li><b>${esc(String(m.year || ""))}</b> ${esc((window.STATE && window.STATE.lang) === "zh" ? (m.zh || "") : (m.en || m.zh || ""))}</li>`).join("")}</ul></div>` : ""}
        </div>
      </div>` : "";
    const pv = e && e.provenance;
    const pvCard = pv ? `
      <div class="card" style="margin-bottom:14px">
        <div class="card-head"><div><h3>${esc(T("pv.title"))}</h3><div class="sub">${esc(T("pv.sub"))}</div></div></div>
        <div style="padding:0 16px 16px">
          <div class="mini-grid" style="grid-template-columns:repeat(4,minmax(0,1fr))">
            <div><div class="k">${esc(T("pv.source"))}</div><div>${esc((pv.source_type_label || {})[(window.STATE && window.STATE.lang) || 'zh'] || (pv.source_type_label || {}).en || pv.source_type || "—")}</div></div>
            <div><div class="k">${esc(T("pv.status"))}</div><div>${esc((pv.verification_label || {})[(window.STATE && window.STATE.lang) || 'zh'] || (pv.verification_label || {}).en || pv.verification_status || "—")}</div></div>
            <div><div class="k">${esc(T("pv.confidence"))}</div><div>${pv.confidence != null ? pv.confidence : "—"}</div></div>
            <div><div class="k">${esc(T("pv.asof"))}</div><div>${esc(pv.as_of || "—")}</div></div>
          </div>
          <div style="margin-top:10px;font-size:12px;color:#6B7C8C">${esc(pv.evidence_description || "")}</div>
        </div>
      </div>` : "";
    return `
      ${intro}
      ${pvCard}
      <div class="kpi-strip">
        ${cell(T("kpi.export"), fmt(c.export_usd), T("kpi.scope_lifetime"))}
        ${cell(T("kpi.import"), fmt(c.import_usd), T("kpi.scope_lifetime"))}
        ${cell(T("kpi.markets"), num(c.markets), T("kpi.scope_lifetime"))}
        ${cell(T("kpi.events"), num(ev.total || 0), T("kpi.last") + " " + (((ev.items || [])[0] || {}).event_date || "—"))}
        ${cell(T("reg.capital"), ctx && ctx.reg && ctx.reg.registration ? fmt(ctx.reg.registration.capital_usd) : "—", T("kpi.as_of"))}
        ${cell(T("sh.title"), num(ctx && ctx.shs ? ctx.shs.total : 0), T("kpi.as_of"))}
        ${cell(T("off.title"), num(ctx && ctx.off ? ctx.off.total : 0), T("kpi.as_of"))}
        ${cell(T("lic.title"), num(ctx && ctx.lic ? ctx.lic.total : 0), T("kpi.as_of"))}
      </div>
      <div class="mini-grid">
        <div class="card"><div class="card-head"><div><h3>${esc(T("ov.risk"))} · ${riskCount}</h3></div></div>
          <div style="padding:6px 16px 14px">${riskRows || '<div class="empty">—</div>'}</div></div>
        <div class="card"><div class="card-head"><div><h3>${esc(T("ov.recent"))}</h3></div></div>
          <div style="padding:6px 16px 14px">${recent}</div></div>
        <div class="card"><div class="card-head"><div><h3>${esc(T("ov.markets"))}</h3></div></div>
          <div style="padding:6px 16px 14px">${markets}</div></div>
      </div>`;
  }

  function registrationPane(reg, shs, ctrl) {
    return profilePane(reg, null) + ownershipPane(reg, shs, ctrl);
  }


  function overviewPane(e, rel, ev, grp, shs, off, ip, lic, ext, uid) {
    const cov = (rel && rel.coverage) || {};
    const months = Number(cov.months_with_data != null ? cov.months_with_data : cov.months || 0);
    const partners = (rel && rel.markets || []).length;
    const grpN = grp && grp.group ? (grp.group.member_count || (grp.members || []).length) : 0;
    const shsN = (shs && (shs.total != null ? shs.total : (shs.items || []).length)) || 0;
    const offN = (off && (off.total != null ? off.total : (off.items || []).length)) || 0;
    const evN = (ev && ev.total) || 0;
    const ipN = (ip && ip.total) || 0;
    const licN = (lic && lic.total) || 0;
    const idn = (e.identifiers || [])[0] || {};
    const kpi = (lab, val, note) =>
      `<div class="card kpi"><div class="accent"></div><div class="lab">${esc(lab)}</div>
        <div class="val">${val == null ? "—" : esc(val)}</div>${note ? `<div class="note">${esc(note)}</div>` : ""}</div>`;
    const hasTrade = months > 0;
    const monthly = (rel && rel.monthly) || [];
    const exp = Number(cov.export_usd || 0), imp = Number(cov.import_usd || 0);
    const chapters = (exp >= imp ? (rel && rel.chapters) : (rel && rel.sourcing_chapters)) || [];
    const prod = chapters.slice(0, 6).map((p) => ({ label: plabel(p), value: p.usd }));
    const flowHtml = hasTrade && monthly.length
      ? `<div id="ov-flow" style="position:relative"></div>`
      : `<div class="empty">${esc(T("company.kpi.no_rel"))}</div>`;
    const topEvents = ((ev && ev.items) || []).slice(0, 5).map((x, i) => {
      const t = x.event_date || x.date || "";
      const cat = x.category || x.type || "";
      const title = x.title_zh || x.title || x.cause || x.summary || "";
      const sev = Number(x.severity || 0);
      const badge = sev >= 3 ? "warn" : (sev >= 2 ? "info" : "mut");
      return `<tr data-kind="ev" data-id="${esc(x.event_id || x.id || "")}" data-i="${i}" style="cursor:pointer">
        <td class="mono">${esc(t)}</td><td><span class="badge ${badge} dot">${esc(cat)}</span></td>
        <td>${esc(trim(title, 46))}</td></tr>`;
    }).join("") || `<tr><td colspan="3" class="sub">${esc(T("common.none"))}</td></tr>`;
    const holders = ((shs && shs.items) || []).slice(0, 3).map((h) =>
      `<div class="rowlink" data-kind="${(h.holder_type || "").toUpperCase() === "E" && h.holder_uid ? "entity" : ""}" ${h.holder_uid ? `data-id="${esc(h.holder_uid)}"` : ""}>
        <span>${esc(h.holder_name || "—")}</span><b>${esc(pct(h.share_pct))}</b></div>`).join("") ||
      `<div class="sub">${esc(T("common.none"))}</div>`;
    const people = ((off && off.items) || []).slice(0, 3).map((o) =>
      `<div class="rowlink" data-kind="person" data-id="${esc(o.person_uid || "")}">
        <span>${esc(o.person_name || "—")}</span><span class="sub">${esc(o.role || o.title || "")}</span></div>`).join("") ||
      `<div class="sub">${esc(T("common.none"))}</div>`;
    return `
      <div class="card" style="margin-bottom:12px">
        <div class="identity">
          <div style="min-width:0">
            <div class="meta">
              <span>${esc(e.country_code || "")}${e.province ? " · " + esc(e.province) : ""}</span>
              ${e.industry ? `<span>${esc(e.industry)}</span>` : ""}
              ${e.established_year ? `<span>${esc(T("company.established"))} ${esc(e.established_year)}</span>` : ""}
              ${idn.identifier_value ? `<span class="mono">${esc(idn.identifier_type)} ${esc(idn.identifier_value)}</span>` : ""}
            </div>
            <div class="meta" style="margin-top:8px">
              <span class="badge warn dot">${esc(T("data." + (e.data_status || "synthetic")))}</span>
              <span class="badge mut">${esc(T("tier." + (e.identity_status || "unverified")))}</span>
              ${e.status ? `<span class="badge mut">${esc(e.status)}</span>` : ""}
            </div>
          </div>
          <div class="right"><a class="btn ghost" href="#/report/${esc(uid)}">${esc(T("ov.ai.open"))}</a></div>
        </div>
      </div>
      <div class="kpis" style="margin-bottom:12px">
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.related"))}</div><div class="val">${grpN}</div><div class="note">${esc(T("ov.kpi.related.note"))}</div></div>
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.holders"))}</div><div class="val">${shsN}</div></div>
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.people"))}</div><div class="val">${offN}</div></div>
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.events"))}</div><div class="val">${evN}</div><div class="note">${esc(T("ov.kpi.events.note"))}</div></div>
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.ip"))}</div><div class="val">${ipN}</div></div>
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.licences"))}</div><div class="val">${licN}</div></div>
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.months"))}</div><div class="val">${hasTrade ? months : "—"}</div><div class="note">${esc(hasTrade ? ((cov.first_month || "—") + " → " + (cov.last_month || "—")) : T("company.kpi.no_rel"))}</div></div>
        <div class="card kpi"><div class="accent"></div><div class="lab">${esc(T("ov.kpi.partners"))}</div><div class="val">${hasTrade ? partners : "—"}</div></div>
      </div>
      <div class="grid g-2-1" style="margin-bottom:12px">
        <div class="card"><div class="card-head"><div><h3>${esc(T("company.trend"))}</h3>
          <div class="sub">${esc(T("company.trend.sub"))}</div></div></div>${flowHtml}</div>
        <div class="card"><div class="card-head"><div><h3>${esc(T("company.products"))}</h3>
          <div class="sub">${esc(T("company.products.sub"))}</div></div></div>
          ${prod.length ? `<div id="ov-bars" class="bars"></div>` : `<div class="empty">—</div>`}</div>
      </div>
      <div class="grid g2">
        <div class="card"><div class="card-head"><div><h3>${esc(T("ov.recent"))}</h3>
          <div class="sub">${esc(T("ov.recent.sub"))}</div></div></div>
          <table><thead><tr><th>${esc(T("risk.col.date"))}</th><th>${esc(T("risk.col.type"))}</th><th>${esc(T("ov.col.title"))}</th></tr></thead><tbody>${topEvents}</tbody></table></div>
        <div class="card"><div class="card-head"><div><h3>${esc(T("ov.relations"))}</h3>
          <div class="sub">${esc(T("ov.relations.sub"))}</div></div></div>
          <div class="sub" style="margin:6px 0 2px">${esc(T("tab.ownership"))}</div>${holders}
          <div class="sub" style="margin:10px 0 2px">${esc(T("tab.people"))}</div>${people}
          ${grpN ? `<div class="sub" style="margin:10px 0 2px">${esc(T("tab.group"))}</div>
            <div class="sub">${esc(T("ov.group.note", { n: grpN }))}</div>` : ""}
        </div>
      </div>`;
  }

  function profilePane(reg, ext) {
    const r = (reg && reg.registration) || {};
    const info = kv([
      ["reg.no", r.reg_no], ["reg.authority", r.reg_authority], ["reg.date", r.reg_date],
      ["reg.form", r.legal_form],
      ["reg.capital", (r.capital_amount ? Number(r.capital_amount).toLocaleString("en-US") + " " + r.capital_currency : "—")],
      ["reg.capital_usd", fmt(r.capital_usd)], ["reg.paid", pct((r.paid_in_ratio || 0) * 100)],
      ["reg.status", regStatus(r.status)], ["reg.address", r.address],
    ]);
    const x = ext || {};
    const lang = document.documentElement.lang;
    const intro = (x.intro_zh || x.intro_en) ? `
      <div class="card" style="margin-top:14px"><div class="card-head"><div><h3>${esc(T("dx.intro"))}</h3>
        <div class="sub">${esc((x.industry_zh || "") + (x.founded_year ? " · " + T("dx.founded") + " " + x.founded_year : ""))}</div></div></div>
        <div style="padding:0 18px 16px">
          <p style="margin:6px 0 12px;line-height:1.7">${esc(lang === "zh" ? x.intro_zh : (x.intro_en || x.intro_zh))}</p>
          ${(x.milestones || []).length ? `<div class="k" style="font-size:11px;color:#6B7C8C;text-transform:uppercase">${esc(T("dx.milestones"))}</div>
          <ul style="margin:6px 0 0;padding-left:18px;line-height:1.9">${(x.milestones || []).map((m) => `<li><b>${esc(String(m.year || ""))}</b> ${esc(lang === "zh" ? (m.zh || "") : (m.en || m.zh || ""))}</li>`).join("")}</ul>` : ""}
        </div></div>` : "";
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("tab.profile"))}</h3><div class="sub">${esc(T("reg.title"))}</div></div></div>
      <div style="padding:8px 18px 16px">${info}</div></div>${intro}`;
  }

  function ownershipPane(reg, shs, ctrl) {
    window.__regChanges = (reg && reg.changes) || [];
    const changes = (window.__regChanges || []).map((c, ci) =>
      `<div class="ev-row ev-click" data-kind="chg" data-i="${ci}"><div class="ev-date">${esc(c.change_date)}</div><div></div><div class="ev-type">${esc(T("ev.type." + c.field, {}) || c.field)}</div><div class="ev-amt">${esc(c.old_value || "—")}</div><div class="ev-status">${esc(c.new_value || "")}</div></div>`).join("")
      || `<div class="empty">—</div>`;
    const rows = ((shs && shs.items) || []).map((x) =>
      `<tr data-kind="sh" data-id="${esc(x.id)}"><td><span class="badge">${x.holder_type === "person" || x.holder_type === "P" ? T("sh.type.person") : T("sh.type.entity")}</span> ${esc(x.holder_name)}</td>
       <td class="r">${pct(x.share_pct)}</td><td class="r">${fmt(x.capital_usd)}</td><td>${esc(x.since || "")}</td>
       <td>${x.until ? esc(x.until) : `<span class="badge">${esc(T("off.current"))}</span>`}</td></tr>`).join("");
    return `
      <div class="mini-grid" style="margin-top:14px;grid-template-columns:1fr 1fr">
        <div class="card"><div class="card-head"><div><h3>${esc(T("reg.changes"))} · ${(window.__regChanges || []).length}</h3></div></div><div style="padding:6px 16px 14px">${changes}</div></div>
        <div class="card"><div class="card-head"><div><h3>${esc(T("ov.ctrl"))}</h3></div></div><div style="padding:10px 18px 16px">${ctrl || '<div class="empty">—</div>'}</div></div>
      </div>
      <div class="card" style="margin-top:14px"><div class="card-head"><div><h3>${esc(T("sh.title"))} · ${(shs && shs.total) || 0}</h3></div></div>
        <table class="tbl"><thead><tr><th>${esc(T("sh.holder"))}</th><th class="r">${esc(T("sh.pct"))}</th><th class="r">${esc(T("sh.capital"))}</th><th>${esc(T("sh.since"))}</th><th>${esc(T("sh.until"))}</th></tr></thead>
        <tbody>${rows || `<tr><td colspan="5"><div class="empty">${esc(T("sh.none"))}</div></td></tr>`}</tbody></table></div>`;
  }

  function peoplePane(off) {
    const rows = (off.items || []).map((o) =>
      `<tr data-kind="person" data-id="${esc(o.person_uid)}"><td>${esc(o.name_zh || o.name_en)}</td><td><span class="badge">${esc(T("off.role." + o.role, {}) || o.role)}</span></td>
       <td>${esc(o.since || "")}</td><td>${o.until ? esc(o.until) : `<span class="badge">${esc(T("off.current"))}</span>`}</td></tr>`).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("off.title"))} · ${off.total || 0}</h3></div></div>
        <table class="tbl"><thead><tr><th>${esc(T("off.name"))}</th><th>${esc(T("off.role"))}</th><th>${esc(T("off.since"))}</th><th>${esc(T("off.until"))}</th></tr></thead>
        <tbody>${rows || `<tr><td colspan="4"><div class="empty">—</div></td></tr>`}</tbody></table></div>`;
  }

  function groupPane(grp) {
    const group = grp && grp.group;
    if (!group) return `<div class="card"><div class="empty">${esc(T("grp.none"))}</div></div>`;
    const members = (grp.members || []).map((m) =>
      `<tr data-kind="entity" data-id="${esc(m.member_uid)}"><td>${esc(m.entity_name)}</td><td>${esc(m.relation)}</td><td class="r">${pct(m.share_pct)}</td><td class="r">${fmt(m.capital_usd)}</td></tr>`).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(group.group_name)}</h3><div class="sub">${esc(T("grp.sub", { n: group.member_count, cap: fmt(group.total_capital_usd) }))}</div></div>
        <a class="link" href="#/group/${esc(group.group_id)}">${esc(T("grp.open"))}</a></div>
        <table class="tbl"><thead><tr><th>${esc(T("grp.member"))}</th><th>${esc(T("grp.relation"))}</th><th class="r">${esc(T("sh.pct"))}</th><th class="r">${esc(T("sh.capital"))}</th></tr></thead>
        <tbody>${members || `<tr><td colspan="4"><div class="empty">—</div></td></tr>`}</tbody></table></div>`;
  }

  function licensesPane(lic) {
    const rows = (lic.items || []).map((l) => {
      const exp = l.status === "expired";
      return `<tr data-kind="lic" data-id="${esc(l.license_id)}"><td>${esc(T("lic.type." + l.license_type, {}) || l.license_type)}</td>
        <td>${esc(l.license_no)}</td><td>${esc(l.authority)}</td><td>${esc(l.issued_at)}</td>
        <td>${esc(l.expires_at)}</td><td><span class="badge ${exp ? "exp" : ""}">${esc(l.status)}</span></td></tr>`;
    }).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("lic.title"))} · ${lic.total || 0}</h3><div class="sub">${esc(T("lic.sub"))}</div></div></div>
      <table class="tbl"><thead><tr><th>${esc(T("lic.type"))}</th><th>${esc(T("lic.no"))}</th><th>${esc(T("lic.authority"))}</th><th>${esc(T("lic.issued"))}</th><th>${esc(T("lic.expires"))}</th><th>${esc(T("lic.status"))}</th></tr></thead>
      <tbody>${rows || `<tr><td colspan="6"><div class="empty">—</div></td></tr>`}</tbody></table></div>`;
  }




  function holderType(t) {
    const k = String(t || "").toUpperCase();
    if (k === "E" || k === "ENTITY") return T("sh.type.entity");
    if (k === "P" || k === "PERSON") return T("sh.type.person");
    return t || "—";
  }

  function regStatus(s) {
    const map = { active: "reg.status.active", cancelled: "reg.status.cancelled", revoked: "reg.status.revoked", suspended: "reg.status.suspended" };
    return map[s] ? T(map[s]) : (s || "—");
  }

  function roleLabel(role) {
    const map = { legal_rep: "off.role.legal", chair: "off.role.chair", gm: "off.role.gm", director: "off.role.director", supervisor: "off.role.supervisor", cfo: "off.role.cfo" };
    return map[role] ? T(map[role]) : role;
  }

  function licType(t) {
    const map = { business: "lic.type.business", import_export: "lic.type.export", export: "lic.type.export", iso9001: "lic.type.quality", quality: "lic.type.quality", customs: "lic.type.customs", trademark: "lic.type.trademark", patent: "lic.type.patent", software: "lic.type.software" };
    return map[t] ? T(map[t]) : t;
  }

  function sigPane(intel) {
    const sig = (intel && intel.risk_signals) || { items: [] };
    const items = sig.items || [];
    if (!items.length) return "";
    const rows = items.map((x) => `<tr>
      <td><span class="tag ${x.severity === "high" ? "warn" : ""}">${esc(T("rs.code." + x.code, {}) || x.code)}</span></td>
      <td>${esc(x.target || (x.metric && x.metric.market) || "—")}</td>
      <td class="num">${esc(x.metric && x.metric.share_pct != null ? x.metric.share_pct + "%" : x.metric && x.metric.change_pct != null ? x.metric.change_pct + "%" : x.metric && x.metric.departed_customers != null ? x.metric.departed_customers : "—")}</td>
      <td class="mono">${esc(x.evidence_no || "—")}</td></tr>`).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("rs.title"))}</h3>
      <div class="sub">${esc(T("rs.sub"))}</div></div></div>
      <div class="table-wrap"><table><thead><tr><th>${esc(T("rs.col.code"))}</th><th>${esc(T("rs.col.target"))}</th><th class="num">${esc(T("rs.col.metric"))}</th><th>${esc(T("rs.col.evidence"))}</th></tr></thead>
      <tbody>${rows}</tbody></table></div></div>`;
  }

  function lcPane(lc) {
    const items = (lc && lc.items) || [];
    const body = items.map((c) => `<tr data-kind="case" data-id="${esc(c.case_id)}">
      <td>${esc(c.filed_at || "—")}</td><td class="mono">${esc(c.case_no || "—")}</td>
      <td>${esc(c.cause || "—")}</td><td>${esc(T("lc.role." + (c.role || ""), {}) || c.role || "—")}</td>
      <td>${esc(c.court || "—")}</td><td class="num">${c.amount_usd ? fmt(c.amount_usd) : "—"}</td>
      <td><span class="badge">${esc(T("lc.status." + (c.status || ""), {}) || c.status || "—")}</span></td></tr>`).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("lc.title"))}</h3><div class="sub">${esc(T("lc.sub"))}</div></div></div>
      <table class="tbl"><thead><tr><th>${esc(T("lc.filed"))}</th><th>${esc(T("lc.no"))}</th><th>${esc(T("lc.cause"))}</th><th>${esc(T("lc.role"))}</th><th>${esc(T("lc.court"))}</th><th class="num">${esc(T("lc.amount"))}</th><th>${esc(T("lc.status"))}</th></tr></thead>
      <tbody>${body || `<tr><td colspan="7" class="empty">${esc(T("lc.none"))}</td></tr>`}</tbody></table></div>`;
  }

  function penPane(pen, ev) {
    let items = (pen && pen.items) || [];
    if (!items.length && ev) {
      items = (ev.items || []).filter((x) => x.category === "admin").map((x) => ({
        penalty_id: x.event_id || x.title_zh, decided_at: x.event_date, authority: "—",
        reason: x.title_zh, amount_usd: x.amount_usd, penalty_type: T("ev.cat.admin"),
      }));
    }
    const body = items.map((p) => `<tr data-kind="pen" data-id="${esc(p.penalty_id)}">
      <td>${esc(p.decided_at || "—")}</td><td>${esc(p.authority || "—")}</td><td>${esc(p.reason || "—")}</td>
      <td class="num">${p.amount_usd ? fmt(p.amount_usd) : "—"}</td><td><span class="badge">${esc(p.penalty_type || "—")}</span></td></tr>`).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("pen.title"))}</h3><div class="sub">${esc(T("pen.sub"))}</div></div></div>
      <table class="tbl"><thead><tr><th>${esc(T("pen.date"))}</th><th>${esc(T("pen.authority"))}</th><th>${esc(T("pen.reason"))}</th><th class="num">${esc(T("pen.amount"))}</th><th>${esc(T("pen.type"))}</th></tr></thead>
      <tbody>${body || `<tr><td colspan="5" class="empty">${esc(T("pen.none"))}</td></tr>`}</tbody></table></div>`;
  }

  function cleanIpTitle(t) {
  let x = String(t || "");
  const pat = /^(本发明公开了一种|本发明公开了|外观设计|发明专利|实用新型|商标注册|软件著作权|软件|商标)+/;
  for (let i = 0; i < 8; i += 1) x = x.replace(pat, "").trim();
  x = x.replace(/(\s*·\s*(外观设计|发明专利|实用新型|商标|软件著作权))+$/, "").trim();
  return x.replace(/\s+/g, " ");
}

function ipPane(ip) {
    const items = (ip && ip.items) || [];
    const body = items.map((x) => `<tr data-kind="ip" data-id="${esc(x.ip_id)}">
      <td><span class="badge">${esc(T("ip.type." + (x.ip_type || ""), {}) || x.ip_type || "—")}</span></td>
      <td>${esc(cleanIpTitle(x.title) || "—")}</td><td class="mono">${esc(x.reg_no || "—")}</td>
      <td>${esc(x.granted_at || x.filed_at || "—")}</td><td>${esc(T("ip.status." + (x.status || ""), {}) || x.status || "—")}</td></tr>`).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("ip.title"))}</h3><div class="sub">${esc(T("ip.sub"))}</div></div></div>
      <table class="tbl"><thead><tr><th>${esc(T("ip.type"))}</th><th>${esc(T("ip.name"))}</th><th>${esc(T("ip.reg"))}</th><th>${esc(T("ip.date"))}</th><th>${esc(T("ip.status"))}</th></tr></thead>
      <tbody>${body || `<tr><td colspan="5" class="empty">${esc(T("ip.none"))}</td></tr>`}</tbody></table></div>`;
  }


  function othersHeight(nodes) {
    const n = Math.max(0, (nodes || []).length - 1);
    return n > 14 ? 620 : 420;
  }

  function graphPane(graph, e) {
    const nodes = (graph && graph.nodes) || [];
    const edges = (graph && graph.edges) || [];
    const W = 980, H = othersHeight(nodes), cx = W / 2, cy = H / 2;
    const others = nodes.filter((n) => n.uid !== (graph && graph.center && graph.center.uid));
    const pos = {};
    const dense = others.length > 14;
    others.forEach((n, i) => {
      const a = (-Math.PI / 2) + (i * 2 * Math.PI) / Math.max(1, others.length);
      const ring = dense && i >= 14 ? 1 : 0;
      const base = ring ? 250 : (n.type === "company" ? 128 : 178);
      const r = base + (dense ? (i % 3) * 8 : 0);
      pos[n.uid] = [cx + r * Math.cos(a), cy + r * Math.sin(a), a, ring];
    });
    const idOf = (n) => (n.country || "") + "-" + (n.name || "").slice(0, 6);
    const lines = edges.map((ed) => {
      const a = ed.src_uid === (graph.center || {}).uid ? [cx, cy] : pos[ed.src_uid];
      const b = ed.dst_uid === (graph.center || {}).uid ? [cx, cy] : pos[ed.dst_uid];
      if (!a || !b) return "";
      const color = ed.relation_type === "shareholder" ? "#1675B9" : ed.relation_type === "subsidiary" ? "#14A6A0" : "#8394A4";
      const dash = ed.relation_type === "executive" ? ' stroke-dasharray="5 4"' : "";
      return `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${color}" stroke-width="${1 + (ed.weight || 0) * 2}" stroke-opacity="0.55"${dash} />`;
    }).join("");
    const circles = others.map((n) => {
      const [x, y, a, ring] = pos[n.uid];
      const right = Math.cos(a) >= 0;
      if (ring === 1 && n.type !== "company") return "";
      const isCo = n.type === "company";
      const raw = ((localStorage.getItem("gti.lang") || "zh") === "zh" ? (n.name || "") : (n.name_en || n.name || ""));
      const label = raw.length > 12 ? raw.slice(0, 11) + "…" : raw;
      return `<g class="gnode" data-uid="${esc(n.uid)}" style="cursor:pointer">
        <circle cx="${x}" cy="${y}" r="${isCo ? 13 : 9}" fill="${isCo ? "#14A6A0" : "#1675B9"}" />
        <text x="${x + (right ? 16 : -16)}" y="${y + 4}" text-anchor="${right ? "start" : "end"}" font-size="11" fill="#33475b">${esc(label)}</text></g>`;
    }).join("");
    const dep = (graph && graph.depth) || 1;
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("gr.title"))}</h3><div class="sub">${esc(T("gr.sub"))}</div></div>
      <div class="card-tools">
        <button class="btn ghost sm${dep === 1 ? " on" : ""}" data-gdepth="1">${esc(T("gr.depth1"))}</button>
        <button class="btn ghost sm${dep === 2 ? " on" : ""}" data-gdepth="2">${esc(T("gr.depth2"))}</button>
        <a class="btn ghost sm" href="#/network/${esc((graph.center || {}).uid || "")}?from=graph&returnTo=${encodeURIComponent("#/entity/" + ((graph.center || {}).uid || "") + "/graph")}">${esc(T("gr.trade"))}</a>
      </div></div>
      <div style="padding:8px 12px 16px"><svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}">
        ${lines}
        <circle cx="${cx}" cy="${cy}" r="22" fill="#102A43" />
        <text x="${cx}" y="${cy + 5}" text-anchor="middle" font-size="9" fill="#ffffff" font-weight="700">GEI</text>
        ${circles}
      </svg><div class="legendline">${esc(T("gr.legend"))}</div></div></div>`;
  }

  function riskPane(ev, lc, pen, intel) {
    const items = ev.items || [];
    window.__events = items;
    const cats = [["all", T("ev.all")], ["judicial", T("ev.cat.judicial")], ["admin", T("ev.cat.admin")], ["change", T("ev.cat.change")], ["tender", T("ev.cat.tender")], ["operation", T("ev.cat.operation")]];
    const counts = ev.counts || {};
    const chips = cats.map(([k, label]) => `<span class="chip${k === "all" ? " on" : ""}" data-cat="${k}">${esc(label)} ${k === "all" ? (ev.total || 0) : (counts[k] || 0)}</span>`).join("");
    const rows = items.map((x, i) => {
      const evi = x.evidence || {};
      const has = !!(evi.no || evi.authority);
      return `<div class="ev-row ev-click" data-cat="${esc(x.category)}" data-i="${i}"${has ? ' title="' + esc((evi.no || "") + " · " + (evi.authority || "")) + '"' : ""}>
      <div class="ev-date">${esc(x.event_date)}</div>
      <div><span class="sev ${sevClass(x.severity)}">${sevLabel(x.severity)}</span></div>
      <div class="ev-type">${esc(x.title_zh || x.title_en)}</div>
      <div class="ev-amt">${x.amount_usd ? fmt(x.amount_usd) : "—"}</div>
      <div class="ev-status">${esc(T("ev.status." + (x.status || ""), {}) || (x.status || ""))}</div></div>`;
    }).join("");
    return `<div class="card"><div class="card-head"><div><h3>${esc(T("risk.title"))}</h3><div class="sub">${esc(T("risk.sub"))} · ${esc(T("risk.window"))}</div></div></div>
      <div style="padding:12px 18px 18px"><div class="chips">${chips}</div><div id="ev-list">${rows || `<div class="empty">${esc(T("ev.none"))}</div>`}</div></div></div>
      <div class="card"><div class="card-head"><div><h3>${esc(T("ev.evidence.title"))}</h3><div class="sub">${esc(T("ev.evidence.sub"))}</div></div></div>
        <div class="table-wrap"><table><thead><tr><th>${esc(T("ev.evidence.no"))}</th><th>${esc(T("ev.evidence.authority"))}</th><th>${esc(T("ev.evidence.type"))}</th><th>${esc(T("ev.evidence.conf"))}</th></tr></thead><tbody>
        ${items.slice(0, 6).map((x, ei) => { const evi = x.evidence || {}; return `<tr class="ev-click" data-kind="ev" data-i="${ei}"><td class="mono">${esc(evi.no || "—")}</td><td>${esc(evi.authority || "—")}</td><td>${esc(T("ev.etype." + (evi.type || ""), {}) || (evi.type || "—"))}</td><td>${esc(T("ev.econf." + (evi.confidence || ""), {}) || (evi.confidence || "—"))}</td></tr>`; }).join("") || `<tr><td colspan="4" class="mute">${esc(T("ev.none"))}</td></tr>`}
        </tbody></table></div></div>
      ${sigPane(intel)}
      ${lcPane(lc)}
      ${penPane(pen, ev)}`;
  }

  /* ---------------- mount ---------------- */

  /* Pane registry: id -> builder. Kept as the single source of the ten windows. */
  const PANES = {
    overview: overviewPane, profile: profilePane, ownership: ownershipPane,
    people: peoplePane, group: groupPane, graph: graphSection,
    legal: riskPane, ip: ipPane, licences: licensesPane, trade: tradePane,
  };

  function tradePane(html) { return html || ""; }

  function graphSection(uid, e, graph) {
    return graphPane(graph || { center: { uid: uid, name: (e && e.entity_name) || "" }, nodes: [], edges: [] }, e || { entity_name: "" });
  }

  function paneSkeleton(lines) {
    return `<div class="card"><div class="skel skel-line" style="width:38%"></div>` +
      Array.from({ length: lines || 3 }).map((_, i) =>
        `<div class="skel skel-line" style="width:${88 - i * 9}%"></div>`).join("") + `</div>`;
  }

  async function mount(view, ctx) {
    if (location.hash && !location.hash.startsWith("#/entity/")) return;
    injectStyles();
    const { e, rel, ev, uid, tradeHtml } = ctx;
    const t = ctx.t || T;
    const api = window.GTI_API || ((p) => fetch("/v1" + p).then((r) => (r.ok ? r.json() : null)));
    const token = (window.__ENTITY_TOKEN = (window.__ENTITY_TOKEN || 0) + 1);
    const samePage = () => window.__ENTITY_TOKEN === token && location.hash.startsWith("#/entity/" + uid);

    // ---- 1. structure first: identical geometry to the finished page ----
    const TABS = [
      ["overview", T("tab.overview"), null], ["profile", T("tab.profile"), null],
      ["ownership", T("tab.ownership"), null], ["people", T("tab.people"), null],
      ["group", T("tab.group"), null], ["graph", T("tab.graph"), null],
      ["legal", T("tab.legal"), null], ["ip", T("tab.ip"), null],
      ["licences", T("tab.licences"), null], ["trade", T("tab.trade"), null],
    ];
    const cur = (location.hash.split("/")[3] || "overview").toLowerCase();
    const tabs = document.createElement("div");
    tabs.className = "etabs";
    tabs.id = "ent-tabs";
    tabs.innerHTML = TABS.map(([id, label]) =>
      `<button class="etab${id === (TABS.some((x) => x[0] === cur) ? cur : "overview") ? " on" : ""}" data-tab="${id}">${esc(label)}</button>`).join("");

    const panes = {};
    const body = document.getElementById("ent-panes") || view;
    body.innerHTML = "";  // drop the first-paint placeholder, keep the shell
    ["overview", "profile", "ownership", "people", "group", "graph", "legal", "ip", "licences", "trade"].forEach((id) => {
      const el = document.createElement("section");
      el.className = "tab-pane";
      if (id === "graph") el.id = "tab-graph";
      else el.id = "tab-" + id;
      el.innerHTML = id === "trade" && tradeHtml ? tradePane(tradeHtml) : paneSkeleton(id === "graph" ? 1 : 4);
      panes[id] = el;
    });
    body.appendChild(tabs);
    Object.values(panes).forEach((el) => body.appendChild(el));

    function applyTab(id, push) {
      id = PANES[id] ? id : "overview";
      tabs.querySelectorAll(".etab").forEach((x) => x.classList.toggle("on", x.dataset.tab === id));
      Object.entries(panes).forEach(([k, el]) => el.classList.toggle("on", k === id));
      if (id === "trade") {
        if (typeof window.__companyCharts === "function") requestAnimationFrame(() => window.__companyCharts());
        if (typeof window.__companyAfter === "function") requestAnimationFrame(() => window.__companyAfter());
      }
      if (location.hash.startsWith("#/entity/")) {
        const parts = location.hash.split("/");
        const base = parts.slice(0, 3).join("/");
        const target = base + "/" + id;
        if (location.hash !== target) {
          if (push) history.pushState({ tab: id, entity: uid }, "", target);
          else history.replaceState({ tab: id }, "", target);
        }
      }
    }
    window.__applyEntityTab = applyTab;
    tabs.addEventListener("click", (evt) => {
      const b = evt.target.closest(".etab");
      if (b) applyTab(b.dataset.tab, true);
    });
    applyTab(TABS.some((x) => x[0] === cur) ? cur : "overview", false);

    // ---- 2. data: every pane resolves on its own; failures stay local ----
    const [reg, shs, off, grp, lic, lc, pen, ip, graph, intel, ext] = await Promise.all([
      api("/entities/" + encodeURIComponent(uid) + "/registration"),
      api("/entities/" + encodeURIComponent(uid) + "/shareholders?size=20"),
      api("/entities/" + encodeURIComponent(uid) + "/officers?size=20"),
      api("/entities/" + encodeURIComponent(uid) + "/group"),
      api("/entities/" + encodeURIComponent(uid) + "/licenses?size=20"),
      api("/entities/" + encodeURIComponent(uid) + "/legal-cases?size=20"),
      api("/entities/" + encodeURIComponent(uid) + "/penalties?size=20"),
      api("/entities/" + encodeURIComponent(uid) + "/ip-assets?size=20"),
      api("/entities/" + encodeURIComponent(uid) + "/corporate-graph?limit=30"),
      api("/intelligence/" + encodeURIComponent(uid) + "?months=18"),
      api("/entities/" + encodeURIComponent(uid) + "/profile-ext"),
    ]).catch(() => [null, null, null, null, null, null, null, null, null, null, null]);
    if (!samePage()) return;

    let events = ev || { total: 0, counts: {}, items: [] };
    if (lc && lc.total) {
      events = Object.assign({}, events, {
        total: (events.total || 0) + lc.total,
        counts: Object.assign({}, events.counts, { judicial: lc.total }),
        items: (events.items || []).concat((lc.items || []).map((c) => ({
          category: "judicial", event_date: c.closed_at || c.filed_at, severity: 2,
          title_zh: c.cause, amount_usd: c.amount_usd, status: c.status === "closed" ? "effective" : "pending",
        }))),
      });
    }
    if (pen && pen.total) {
      events = Object.assign({}, events, {
        total: (events.total || 0) + pen.total,
        counts: Object.assign({}, events.counts, { admin: Math.max((events.counts && events.counts.admin) || 0, pen.total) }),
      });
    }

    // ---- 3. fill existing containers only (no re-creation, no moving) ----
    panes.overview.innerHTML = overviewPane(e, rel, events, grp, shs, off, ip, lic, ext, uid);
    panes.profile.innerHTML = profilePane(reg, ext);
    let ctrl = null;
    if (shs && (shs.items || []).length) {
      const top = [...shs.items].sort((a, b) => (b.share_pct || 0) - (a.share_pct || 0))[0];
      ctrl = `<div style="font-size:12.5px;line-height:1.7">${esc(t("ov.ctrl.line", { p: top.holder_name, n: ((shs.items || []).find((x) => (x.holder_type || "").toUpperCase() === "P") || {}).holder_name || "—" }))}<br><span class="badge">${esc(t("ov.ctrl.inferred"))}</span></div>`;
    }
    panes.ownership.innerHTML = ownershipPane(reg, shs || { items: [], total: 0 }, ctrl);
    panes.people.innerHTML = peoplePane(off || { items: [], total: 0 });
    panes.group.innerHTML = groupPane(grp);
    panes.legal.innerHTML = riskPane(events, lc, pen, intel);
    panes.ip.innerHTML = ipPane(ip || { items: [], total: 0 });
    panes.licences.innerHTML = licensesPane(lic || { items: [], total: 0 });
    panes.graph.innerHTML = PANES.graph(uid, e, graph);

    // counts on tabs, updated in place
    const counts = {
      ownership: (shs && shs.total) || null, people: (off && off.total) || null,
      group: grp && grp.group ? grp.group.member_count : null,
      legal: events.total || null, ip: (ip && ip.total) || null, licences: (lic && lic.total) || null,
    };
    tabs.querySelectorAll(".etab").forEach((b) => {
      const n = counts[b.dataset.tab];
      if (n != null && !b.querySelector(".n")) b.insertAdjacentHTML("beforeend", `<span class="n">${n}</span>`);
      if (n != null) { const el = b.querySelector(".n"); if (el) el.textContent = n; }
    });

    // ---- 4. charts once, into fixed-height hosts ----
    if (window.Charts) {
      const m = ((rel && rel.monthly) || []).map((x) => ({
        month: x.month || x.period || "",
        export: x.export != null ? x.export : (x.export_usd || 0),
        import: x.import != null ? x.import : (x.import_usd || 0),
      }));
      const fh = panes.overview.querySelector("#ov-flow");
      if (fh && m.length) Charts.flow(fh, m, { height: 170, legendExport: t("common.export"), legendImport: t("common.import") });
      const bh = panes.overview.querySelector("#ov-bars");
      const cov2 = (rel && rel.coverage) || {};
      const ch2 = Number(cov2.export_usd || 0) >= Number(cov2.import_usd || 0) ? (rel.chapters || []) : (rel.sourcing_chapters || []);
      if (bh && ch2.length) Charts.bars(bh, ch2.slice(0, 6).map((x) => ({ label: plabel(x), value: x.usd })), { count: false });
    }
    if (typeof window.__companyAfter === "function") {
      try { window.__companyAfter(e, rel); } catch (err) { /* charts/market intel are optional */ }
    }

    panes.graph.addEventListener("click", async (evt) => {
      const b = evt.target.closest("[data-gdepth]");
      if (!b) return;
      const dep = b.getAttribute("data-gdepth");
      const myToken = token;
      try {
        const g2 = await (await fetch("/v1/entities/" + encodeURIComponent(uid) + "/corporate-graph?limit=40&depth=" + dep)).json();
        if (myToken !== window.__ENTITY_TOKEN) return;
        panes.graph.innerHTML = graphPane(g2, e);
      } catch (err) { /* keep current graph on failure */ }
    });

    // row → drawer
    view.addEventListener("click", (evt) => {
      const tr = evt.target.closest("[data-kind]");
      if (!tr) return;
      const kind = tr.dataset.kind, id = tr.dataset.id;
      if (kind === "person") { location.hash = "#/person/" + id; return; }
      if (kind === "entity") { location.hash = "#/entity/" + id; return; }
      if (kind === "chg") {
        const ci = Number(tr.dataset.i), c = ((window.__regChanges || [])[ci]) || {};
        drawer(T("reg.change"), kv([["Date", c.change_date], ["Field", T("ev.type." + c.field, {}) || c.field], ["Before", c.old_value || "—"], ["After", c.new_value || "—"], ["Source", c.provenance || "synthetic_created"]]), { type: "change" });
        return;
      }
      if (kind === "ev") {
        const ei = Number(tr.dataset.i), x = ((window.__events || [])[ei]) || {};
        const v = x.evidence || {};
        drawer(x.title_zh || x.title_en || T("risk.title"), kv([["Date", x.event_date], ["Severity", sevLabel(x.severity)], ["Status", T("ev.status." + (x.status || ""), {}) || (x.status || "")], ["Amount", x.amount_usd ? fmt(x.amount_usd) : "—"], ["Evidence", v.no || "—"], ["Authority", v.authority || "—"], ["Type", T("ev.etype." + (v.type || ""), {}) || (v.type || "—")]]), { type: "event" });
        return;
      }
      if (kind === "sh" && shs) {
        const s = (shs.items || []).find((x) => x.id === id);
        if (s) drawer(s.holder_name, kv([["Type", s.holder_type], ["Share", pct(s.share_pct)], ["Capital", fmt(s.capital_usd)], ["Since", s.since], ["Until", s.until || "—"]]), { type: "shareholder", href: s.profile_url, hrefLabel: "Open" });
      }
      const gn = evt.target.closest(".gnode");
      if (gn && gn.dataset.uid) { location.hash = "#/entity/" + gn.dataset.uid; return; }
      if (kind === "lic" && lic) {
        const l = (lic.items || []).find((x) => x.license_id === id);
        api("/licenses/" + encodeURIComponent(id)).then((r) => {
          const d = (r && r.detail) || {};
          drawer(T("lic.type." + (l || {}).license_type, {}) || (l || {}).license_type || T("lic.title"), kv([
            [T("dx.lic.no"), (l || {}).license_no || "—"],
            [T("dx.lic.authority"), (l || {}).authority || "—"],
            [T("dx.lic.issued"), (l || {}).issued_at || "—"],
            [T("dx.lic.expires"), (l || {}).expires_at || "—"],
            [T("dx.lic.status"), (l || {}).status || "—"],
            [T("dx.lic.level"), d.issuing_level || "—"],
            [T("dx.lic.scope"), d.scope_detail_zh || (l || {}).scope || "—"],
            [T("dx.lic.conditions"), d.conditions_zh || "—"],
            [T("dx.lic.renewal"), d.renewal_note_zh || "—"],
          ]), { type: "licence" });
        });
        return;
      }
      if (kind === "ip") {
        api("/ip/" + encodeURIComponent(id)).then((r) => {
          const a = (r && r.asset) || {}, d = (r && r.detail) || {};
          const zh = document.documentElement.lang === "zh";
          const rows = [
            [T("dx.ip.type"), T("ip.type." + (a.ip_type || ""), {}) || a.ip_type || "—"],
            [T("dx.ip.reg"), a.reg_no || "—"],
            [T("dx.ip.status"), T("ip.status." + (a.status || ""), {}) || a.status || "—"],
            [T("dx.ip.app"), d.app_no || "—"],
            [T("dx.ip.pub"), d.pub_no || "—"],
            [T("dx.ip.pubdate"), d.pub_date || "—"],
            [T("dx.ip.expire"), d.expire_date || "—"],
            [T("dx.ip.inventors"), (d.inventors || []).join("、") || "—"],
            [T("dx.ip.ipc"), d.ipc_class || "—"],
            [T("dx.ip.legal"), d.legal_status_zh || "—"],
          ];
          if (a.ip_type === "trademark") {
            rows.push([T("dx.ip.classes"), (d.trademark_classes || []).join(", ") || "—"]);
            rows.push([T("dx.ip.goods"), d.goods_zh || "—"]);
          }
          if (a.ip_type === "design") rows.push([T("dx.ip.design"), d.design_desc_zh || "—"]);
          if (a.ip_type === "software") rows.push([T("dx.ip.version"), d.software_version || "—"]);
          const body = `<div style="line-height:1.75">
            <div style="font-size:11px;color:#6B7C8C;text-transform:uppercase;letter-spacing:.04em;margin-bottom:4px">${esc(T("dx.ip.abstract"))}</div>
            <p style="margin:0 0 12px">${esc(zh ? (d.abstract_zh || "—") : (d.abstract_en || d.abstract_zh || "—"))}</p>
            ${(a.ip_type === "patent" || d.claim_1_zh) ? `<div style="font-size:11px;color:#6B7C8C;text-transform:uppercase;letter-spacing:.04em;margin-bottom:4px">${esc(T("dx.ip.claims"))} · ${esc(String(d.claims_n || 0))}</div>
              <p style="margin:0 0 12px;padding:10px;background:#F7F9FB;border-radius:8px">${esc(d.claim_1_zh || "—")}</p>` : ""}
            <table style="width:100%;border-collapse:collapse">${rows.map(([k, v]) => `<tr><td style="padding:5px 0;color:#6B7C8C;width:120px">${esc(k)}</td><td>${esc(String(v))}</td></tr>`).join("")}</table>
          </div>`;
          drawer(cleanIpTitle(a.title) || T("ip.title"), body, { type: "ip" });
        });
        return;
      }
      if (kind === "case") {
        api("/legal-cases/" + encodeURIComponent(id)).then((r) => {
          const c = (r && r.case) || {}, d = (r && r.detail) || {};
          const body = `<div style="line-height:1.75">
            <p style="margin:0 0 10px"><b>${esc(T("dx.case.facts"))}</b><br>${esc(d.facts_zh || "—")}</p>
            <p style="margin:0 0 10px"><b>${esc(T("dx.case.claim"))}</b><br>${esc(d.claim_zh || "—")}</p>
            <p style="margin:0 0 10px"><b>${esc(T("dx.case.judgment"))}</b><br>${esc(d.judgment_zh || c.result || "—")}</p>
            <table style="width:100%;border-collapse:collapse">${[
              [T("dx.case.no"), c.case_no], [T("dx.case.cause"), c.cause], [T("dx.case.role"), T("lc.role." + (c.role || ""), {}) || c.role],
              [T("dx.case.court"), c.court], [T("dx.case.filed"), c.filed_at], [T("dx.case.closed"), c.closed_at || "—"],
              [T("dx.case.judge"), d.judge || "—"], [T("dx.case.hearing"), d.hearing_date || "—"],
              [T("dx.case.appeal"), d.appeal_status || "—"], [T("dx.case.amount"), c.amount_usd ? fmt(c.amount_usd) : "—"],
            ].map(([k, v]) => `<tr><td style="padding:5px 0;color:#6B7C8C;width:120px">${esc(k)}</td><td>${esc(String(v || "—"))}</td></tr>`).join("")}</table>
          </div>`;
          drawer((c.cause || T("lc.title")) + " · " + (c.case_no || ""), body, { type: "case" });
        });
        return;
      }
      if (kind === "pen") {
        api("/penalties/" + encodeURIComponent(id)).then((r) => {
          const p = (r && r.penalty) || {}, d = (r && r.detail) || {};
          const body = `<div style="line-height:1.75">
            <p style="margin:0 0 10px"><b>${esc(T("dx.pen.basis"))}</b><br>${esc(d.legal_basis_zh || "—")}</p>
            <p style="margin:0 0 10px"><b>${esc(T("dx.pen.rect"))}</b><br>${esc(d.rectification_zh || "—")}</p>
            <table style="width:100%;border-collapse:collapse">${[
              [T("pen.authority"), p.authority], [T("pen.reason"), p.reason], [T("pen.type"), p.penalty_type],
              [T("pen.amount"), p.amount_usd ? fmt(p.amount_usd) : "—"], [T("pen.decided"), p.decided_at],
              [T("dx.pen.payment"), d.payment_status || "—"], [T("dx.pen.level"), d.authority_level || "—"],
            ].map(([k, v]) => `<tr><td style="padding:5px 0;color:#6B7C8C;width:120px">${esc(k)}</td><td>${esc(String(v || "—"))}</td></tr>`).join("")}</table>
          </div>`;
          drawer(p.reason || T("pen.title"), body, { type: "penalty" });
        });
        return;
      }
    });
  }

  window.__graphPane = graphPane;
  window.GTIProfile = { mount: mount, drawer: drawer, injectStyles: injectStyles, fmt: fmt, kv: kv };
})();
