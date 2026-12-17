/* GEI 6.1 — shell, router and page renderers. */
(function () {
  "use strict";

  const API = "/v1";
  const state = {
    lang: localStorage.getItem("gti.lang") || "en",
    uid: localStorage.getItem("gti.uid") || "",
    countries: [],
    lastSearch: "",
  };

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.prototype.slice.call((root || document).querySelectorAll(sel));
  window.STATE = state;
  const T = (key, vars) => window.L(state.lang, key, vars);
  const N = window.GEI_NEUTRAL;
  const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
  const money = (v) => (v == null ? "—" : "$" + Number(v).toLocaleString("en-US", { maximumFractionDigits: 0 }));
  const money2 = (v) => (v == null ? "—" : "$" + Number(v).toLocaleString("en-US", { maximumFractionDigits: 2 }));
  const num = (v) => (v == null ? "—" : Number(v).toLocaleString("en-US"));
  const pct = (v) => (v == null ? "—" : Number(v).toFixed(1) + "%");
  const label = (o) => {
    const t = state.lang === "zh" ? (o.label || o.label_en) : state.lang === "vi" ? (o.label_vi || o.label_en || o.label) : (o.label_en || o.label);
    if (t) return t;
    const code = o.hs_chapter || o.code || o.country_code;
    return code ? (o.hs_chapter ? "HS " + code : code) : "—";
  };

  async function get(path) {
    const res = await fetch(API + path, { headers: { Accept: "application/json" } });
    if (!res.ok) {
      const text = await res.text().catch(() => "");
      throw new Error(res.status + " " + text.slice(0, 120));
    }
    return res.json();
  }

  /* ---------------- i18n / chrome ---------------- */

  function applyStatic() {
    document.documentElement.lang = state.lang;
    $$("[data-i18n]").forEach((n) => { n.textContent = T(n.getAttribute("data-i18n")); });
    $$("[data-i18n-ph]").forEach((n) => { n.setAttribute("placeholder", T(n.getAttribute("data-i18n-ph"))); });
  }

  const NAV = [
    { id: "overview", key: "nav.overview", hash: "#/", icon: "dashboard" },
    { id: "portal", key: "nav.portal", href: "/portal/", icon: "portal" },
    { id: "enterprise", key: "nav.enterprise", icon: "company", children: [
      { id: "enterprises", key: "nav.enterprises", hash: "#/enterprises" },
      { id: "people", key: "nav.people", hash: "#/people" },
      { id: "groups", key: "nav.groups", hash: "#/groups" },
      { id: "trade", key: "nav.trade", hash: "#/trade/overview", children: [
        { id: "t-overview", key: "trade.overview", hash: "#/trade/overview" },
        { id: "t-records", key: "trade.records", hash: "#/trade/records" },
        { id: "t-products", key: "trade.products", hash: "#/trade/products" },
        { id: "t-partners", key: "trade.partners", hash: "#/trade/partners" },
        { id: "t-buyers", key: "trade.buyers", hash: "#/trade/buyers" },
        { id: "t-markets", key: "trade.markets", hash: "#/trade/markets" },
        { id: "t-trends", key: "trade.trends", hash: "#/trade/trends" },
      ]},
    ]},
    { id: "network", key: "nav.network", hash: "#/network", icon: "network" },
    { id: "risk", key: "nav.risk", icon: "risk", children: [
      { id: "r-overview", key: "risk.overview", hash: "#/risk/overview" },
      { id: "r-legal", key: "risk.legal", hash: "#/risk/legal" },
      { id: "r-regulatory", key: "risk.regulatory", hash: "#/risk/regulatory" },
      { id: "r-business", key: "risk.business", hash: "#/risk/business" },
      { id: "r-relation", key: "risk.relation", hash: "#/risk/relation" },
    ]},
    { id: "advisor", key: "nav.advisor", hash: "#/advisor", icon: "report" },
    { id: "monitor", key: "nav.monitor", icon: "watchlist", children: [
      { id: "m-watch", key: "monitor.watchlist", hash: "#/monitor/watchlist" },
      { id: "m-updates", key: "monitor.updates", hash: "#/monitor/updates" },
      { id: "m-alerts", key: "monitor.alerts", hash: "#/monitor/alerts" },
      { id: "m-changes", key: "monitor.changes", hash: "#/monitor/changes" },
    ]},
    { id: "coverage", key: "nav.coverage", hash: "#/coverage", icon: "coverage" },
  ];
  const ICONS = {
    portal: '<path d="M4 4h7v7H4V4zm9 0h7v7h-7V4zM4 13h7v7H4v-7zm9 0h7v7h-7v-7z"/>',
    dashboard: '<path d="M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"/>',
    company: '<path d="M4 21V7l8-4 8 4v14h-6v-6H10v6H4zm4-10h2V9H8v2zm6 0h2V9h-2v2z"/>',
    network: '<path d="M12 3a3 3 0 1 1-2.6 4.5L6.8 9.2a3 3 0 1 1 0 5.6l2.6 1.7A3 3 0 1 1 12 18a3 3 0 0 1 2.6-1.5l2.6-1.7a3 3 0 1 1 0-5.6l-2.6-1.7A3 3 0 0 1 12 3z"/>',
    report: '<path d="M5 3h9l5 5v13H5V3zm8 1.5V9h4.5L13 4.5zM7 12h10v1.6H7V12zm0 3.4h10V17H7v-1.6z"/>',
    watchlist: '<path d="M12 2l2.9 6.1 6.6.9-4.8 4.7 1.2 6.6L12 17.8 6.1 20.3l1.2-6.6L2.5 9l6.6-.9L12 2z"/>',
    risk: '<path d="M12 2 2 20h20L12 2zm0 5 6.5 11h-13L12 7zm-1 4v4h2v-4h-2zm0 5v2h2v-2h-2z"/>',
    coverage: '<path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 2c1.9 0 3.6.7 4.9 1.8L9 13.7V7.1A7.9 7.9 0 0 1 12 4zm-8 8c0-1.6.5-3.1 1.3-4.4l7.4 7.4H6.4A7.9 7.9 0 0 1 4 12zm3.1 5.2 3.9-3.9v6.4a7.9 7.9 0 0 1-3.9-2.5z"/>',
    opportunities: '<path d="M11 3a8 8 0 1 0 4.9 14.3l4.4 4.4 1.4-1.4-4.4-4.4A8 8 0 0 0 11 3zm0 2a6 6 0 1 1 0 12 6 6 0 0 1 0-12zm0 2.6v4.8l3.4 2 1-1.6-2.6-1.5V7.6H11z"/>',
  };

  function navOpenState() {
    try { return JSON.parse(localStorage.getItem("gti.navopen") || "{}"); } catch (e) { return {}; }
  }
  function saveNavOpen(o) { localStorage.setItem("gti.navopen", JSON.stringify(o)); }

  function renderNav(active) {
    const host = $("#nav");
    const open = navOpenState();
    const sig = (state.lang || "zh") + "|" + active + "|" + Object.keys(open).filter((k) => open[k]).sort().join(",");
    if (host.dataset.sig === sig && host.children.length) {
      host.querySelectorAll(".nav-item").forEach((n) => n.classList.toggle("active", n.getAttribute("data-nav") === active));
      const on = host.querySelector(".nav-item.active");
      if (on && on.scrollIntoView) { try { on.scrollIntoView({ block: "nearest" }); } catch (e) { /* ignore */ } }
      return;
    }
    const activeParent = NAV.find((n) => n.id === active ||
      (n.children || []).some((c) => c.id === active || (c.children || []).some((g) => g.id === active)));
    if (activeParent && activeParent.children) open[activeParent.id] = true;

    const item = (n, depth) => {
      const isOpen = !!open[n.id];
      const hasKids = !!(n.children && n.children.length);
      const on = n.id === active;
      const tag = (n.href && !hasKids) ? "a" : "div";
      const hrefAttr = tag === "a" ? ` href="${esc(n.href)}"` : "";
      return `<${tag} class="nav-item${on ? " active" : ""}${hasKids ? " has-kids" : ""}" data-nav="${n.id}" data-depth="${depth}"${hrefAttr}>
          ${depth === 0 ? `<svg class="ic" viewBox="0 0 24 24" fill="currentColor">${ICONS[n.icon] || ICONS.company}</svg>` : ""}
          <span class="nav-t">${esc(T(n.key))}</span>
          ${hasKids ? `<span class="caret${isOpen ? " open" : ""}">&#9656;</span>` : ""}
        </${tag}>
        ${hasKids && isOpen ? n.children.map((c) => item(c, depth + 1)).join("") : ""}`;
    };
    host.innerHTML = NAV.map((n) => item(n, 0)).join("");
    host.dataset.sig = sig;
    const actNode = host.querySelector(".nav-item.active");
    if (actNode && actNode.scrollIntoView) {
      try { actNode.scrollIntoView({ block: "nearest" }); } catch (e) { /* ignore */ }
    }

    host.querySelectorAll(".nav-item").forEach((node) => {
      node.addEventListener("click", () => {
        const id = node.getAttribute("data-nav");
        const find = (nodes) => {
          for (const n of nodes) {
            if (n.id === id) return n;
            if (n.children) { const r = find(n.children); if (r) return r; }
          }
          return null;
        };
        const n = find(NAV);
        if (!n) return;
        if (n.children && n.children.length) {
          const st = navOpenState();
          st[n.id] = !st[n.id];
          saveNavOpen(st);
          renderNav(active);
          return;
        }
        if (n.href) location.href = n.href;
        else if (n.hash) location.hash = n.hash;
      });
    });
  }

  function renderLang() {
    const host = $("#lang");
    host.innerHTML = ["en", "vi", "zh"].map((code) =>
      `<button data-lang="${code}" class="${state.lang === code ? "active" : ""}">${code.toUpperCase()}</button>`).join("");
    $$("button", host).forEach((b) => b.addEventListener("click", () => {
      state.lang = b.getAttribute("data-lang");
      localStorage.setItem("gti.lang", state.lang);
      document.documentElement.lang = state.lang;
      location.reload();
    }));
  }

  let toastTimer = null;
  function toast(msg) {
    let el = $("#toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "toast";
      el.style.cssText = "position:fixed;left:50%;bottom:26px;transform:translateX(-50%);background:#0b2138;" +
        "color:#e8f1f8;padding:10px 16px;border-radius:9px;font-size:12.5px;z-index:99;box-shadow:0 8px 24px rgba(4,20,35,.3)";
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.style.opacity = "1";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.style.opacity = "0"; }, 2200);
  }

  /* ---------------- global search ---------------- */

  let searchTimer = null;
  function wireSearch() {
    const input = $("#q");
    const box = $("#results");
    input.addEventListener("input", () => {
      const q = input.value.trim();
      clearTimeout(searchTimer);
      if (q.length < 2) { box.classList.remove("open"); return; }
      searchTimer = setTimeout(async () => {
        try {
          const data = await get("/search?q=" + encodeURIComponent(q) + "&limit=8");
          renderSearch(data, box);
        } catch (err) { console.error(err); }
      }, 220);
    });
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        const first = box.querySelector(".res");
        if (first) first.click();
      }
      if (ev.key === "Escape") box.classList.remove("open");
    });
    document.addEventListener("click", (ev) => {
      if (!ev.target.closest(".gsearch")) box.classList.remove("open");
    });
  }

  function tierBadge(tier) {
    const map = {
      verified_exact: "ok", synthetic_exact_match: "warn", high_confidence: "info",
      possible_match: "mut", unverified: "mut",
    };
    return `<span class="badge ${map[tier] || "mut"} dot">${esc(T("tier." + tier))}</span>`;
  }

  const TYPE_LABEL = { entity: "company", person: "person", group: "group" };
  function renderSearch(data, box) {
    if (!data.items.length) {
      box.innerHTML = `<div class="res"><div><div class="nm">${esc(T("search.empty"))}</div></div></div>`;
      box.classList.add("open");
      return;
    }
    box.innerHTML = data.items.map((it) => `
      <div class="res" data-href="${esc(it.href || ("#/entity/" + it.uid))}">
        <div style="flex:1;min-width:0">
          <div class="nm">${esc(it.name || it.entity_name || it.legal_name)}</div>
          <div class="sb">${esc(TYPE_LABEL[it.type] || it.type || "")}${it.subtitle ? " · " + esc(it.subtitle) : ""}</div>
        </div>
        ${it.match_type ? tierBadge(it.match_type) : ""}
      </div>`).join("");
    $$(".res", box).forEach((r) => r.addEventListener("click", () => {
      const href = r.getAttribute("data-href");
      if (!href) return;
      $("#results").classList.remove("open");
      $("#q").value = "";
      location.hash = href.replace(/^#/, "");
    }));
    box.classList.add("open");
  }

  function goEntity(uid) {
    state.uid = uid;
    localStorage.setItem("gti.uid", uid);
    $("#results").classList.remove("open");
    $("#q").value = "";
    location.hash = "#/entity/" + uid;
  }

  /* ---------------- router ---------------- */

  function parseHash(h) {
    const raw = String(h == null ? location.hash : h).replace(/^#\/?/, "");
    const qi = raw.indexOf("?");
    const path = qi >= 0 ? raw.slice(0, qi) : raw;
    const qs = new URLSearchParams(qi >= 0 ? raw.slice(qi + 1) : "");
    return { path: path, parts: path.split("/").filter(Boolean), qs: qs };
  }

  function currentPage() {
    const parts = parseHash().parts;
    if (!parts.length) return "dashboard";
    if (parts[0] === "entity") return "entity";
    if (parts[0] === "person" || parts[0] === "group") {
      if (parts[1]) state["_" + parts[0]] = parts[1];
      return parts[0];
    }
    if (parts[0] === "trade") { state._trade = parts[1] || "overview"; return "trade"; }
    if (parts[0] === "risk") { state._risk = parts[1] || "overview"; return "risk"; }
    if (parts[0] === "monitor") { state._mon = parts[1] || "watchlist"; return "monitor"; }
    if (parts[0] === "advisor") return "advisor";
    if (parts[0] === "enterprises") return "companies";
    if (parts[0] === "search") return "search";
    if (parts[0] === "people" || parts[0] === "groups") return parts[0];
    if (parts[0] === "network" || parts[0] === "report" || parts[0] === "opportunities") {
      if (parts[1]) { state.uid = parts[1]; localStorage.setItem("gti.uid", parts[1]); }
      return parts[0];
    }
    return parts[0];
  }

  let ROUTE_SEQ = 0;
  let LAST_HASH = location.hash;
  const SCROLL_KEY = "gti.scroll";
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  function scrollMap() {
    try { return JSON.parse(sessionStorage.getItem(SCROLL_KEY) || "{}") || {}; } catch (e) { return {}; }
  }
  function saveScroll() {
    try {
      const m = scrollMap();
      m[LAST_HASH] = window.scrollY;
      const keys = Object.keys(m);
      if (keys.length > 30) delete m[keys[0]];
      sessionStorage.setItem(SCROLL_KEY, JSON.stringify(m));
    } catch (e) { /* ignore */ }
  }
  function restoreScroll() {
    try {
      const y = scrollMap()[location.hash];
      if (typeof y === "number" && Math.abs(window.scrollY - y) > 4) window.scrollTo(0, y);
    } catch (e) { /* ignore */ }
  }
  function afterRender(p) {
    const done = () => {
      const settle = () => { restoreScroll(); LAST_HASH = location.hash; };
      requestAnimationFrame(settle);
      setTimeout(settle, 120);
      setTimeout(settle, 320);
    };
    if (p && typeof p.then === "function") p.then(done, done); else done();
    return p;
  }

function route(force) {
  const __seq = ++ROUTE_SEQ;
  const __dr = document.querySelector(".drawer");
  if (__dr) __dr.setAttribute("hidden", "");
  const __mk = document.querySelector(".drawer-mask");
  if (__mk) __mk.setAttribute("hidden", "");
    const __h = parseHash();
    const qs = __h.qs;
    const page = currentPage();
    const NAVMAP = { entity: "enterprises", companies: "enterprises", watchlist: "m-watch",
                     report: "advisor", opportunities: "advisor" };
    const sub = page === "trade" ? (state._trade || "overview") : page === "risk" ? (state._risk || "overview")
              : page === "monitor" ? (state._mon || "watchlist") : null;
    const activeId = page === "trade" ? (sub === "overview" ? "t-overview" : "t-" + sub)
                   : page === "risk" ? (sub === "overview" ? "r-overview" : "r-" + sub)
                   : page === "monitor" ? (sub === "watchlist" ? "m-watch" : "m-" + sub)
                   : (NAVMAP[page] || page);
    renderNav(activeId);
    const view = $("#view");
    const crumb = $("#crumb");
    saveScroll();
    crumb.innerHTML = `<b>${esc(T("app.title"))}</b>`;
    if (page === "dashboard") return afterRender(renderDashboard(view, qs));
    if (page === "companies") return afterRender(renderCompanies(view, qs));
    if (page === "search") return afterRender(renderSearchCenter(view, qs));
    if (page === "entity") {
      const uid = __h.parts[1] || state.uid;
      if (!uid) { location.hash = "#/estab"; location.hash = "#/enterprises"; return; }
      const tab = (__h.parts[2] || "overview").toLowerCase();
      if (window.__applyEntityTab && state.uid === uid && document.getElementById("ent-tabs")) {
        window.__applyEntityTab(tab, false);
        afterRender(null);
        return;
      }
      return afterRender(renderCompany(view, uid, __seq));
    }
    if (page === "network") {
      const nUid = __h.parts[1] || "";
      return afterRender(renderNetwork(view, nUid, qs.get("from"), qs.get("returnTo")));
    }
    if (page === "report") {
      if (!state.uid) { toast(T("nav.need")); location.hash = "#/companies"; return; }
      return renderReport(view, state.uid);
    }
    if (page === "opportunities") {
      const uid = __h.parts[1] || state.uid;
      if (!uid) { location.hash = "#/companies"; return; }
      return renderOpportunities(view, uid);
    }
    if (page === "person") {
      const pid = __h.parts[1] || state._person;
      if (!pid) { location.hash = "#/companies"; return; }
      return afterRender(renderPerson(view, pid));
    }
    if (page === "group") {
      const gid = __h.parts[1] || state._group;
      if (!gid) { location.hash = "#/companies"; return; }
      return afterRender(renderGroup(view, gid));
    }
    if (page === "trade") return afterRender(renderTrade(view, sub));
    if (page === "risk") return afterRender(renderRisk(view, sub));
    if (page === "monitor") return afterRender(renderMonitor(view, sub));
    if (page === "advisor") return afterRender(renderAdvisor(view));
    if (page === "people") return afterRender(renderPeople(view));
    if (page === "groups") return afterRender(renderGroups(view));
    if (page === "watchlist") { state._mon = "watchlist"; return afterRender(renderMonitor(view, "watchlist")); }
    if (page === "coverage") return renderCoverage(view);
    return afterRender(renderDashboard(view));
  }

  /* ---------------- dashboard ---------------- */

const OV_POS = {
    US: [-98, 39], CN: [105, 35], JP: [138, 36], KR: [127.5, 36], TW: [121, 23.7], HK: [114, 22],
    SG: [103.8, 1.4], MY: [102, 4], TH: [101, 15], ID: [113, -2], PH: [122, 12], VN: [106, 16],
    IN: [78, 22], AU: [134, -25], NZ: [174, -41], GB: [-2, 54], DE: [10, 51], FR: [2, 46],
    IT: [12.5, 42.5], NL: [5.5, 52], BE: [4.5, 50.5], ES: [-4, 40], PL: [19, 52], SE: [15, 62],
    RU: [100, 60], TR: [35, 39], AE: [54, 24], SA: [45, 24], EG: [30, 27], ZA: [25, -29],
    BR: [-51, -10], MX: [-102, 23], CA: [-106, 56], AR: [-64, -34], CL: [-71, -33], PE: [-75, -10],
    CO: [-73, 4], NG: [8, 10], KE: [38, 0], PK: [69, 30], BD: [90, 24], LK: [81, 7], MM: [96, 21],
    KH: [105, 12], LA: [102, 18], BN: [114.7, 4.5], CH: [8, 47], AT: [14, 47], PT: [-8, 39],
    GR: [22, 39], CZ: [15, 50], RO: [25, 46], HU: [19, 47], IL: [35, 31], QA: [51, 25], KW: [48, 29],
  };

  const AI_KEY_TEXT = {
    risk: { zh: "风险信号", en: "Risk signal", vi: "Tín hiệu rủi ro" },
    network: { zh: "关系信号", en: "Network signal", vi: "Tín hiệu quan hệ" },
    ip: { zh: "知识产权信号", en: "IP signal", vi: "Tín hiệu sở hữu trí tuệ" },
    coverage: { zh: "情报覆盖", en: "Coverage signal", vi: "Tín hiệu bao phủ" },
  };

  function ovLabel(o, lang) {
    if (!o) return "—";
    if (typeof o === "string") return o;
    return o[lang] || o.en || o.zh || "—";
  }

  async function renderDashboard(view, qs) {
    qs = qs || new URLSearchParams();
    const country = String(qs.get("country") || "").toUpperCase();
    const lang = state.lang || "zh";
    let ov = null, cts = null;
    try {
      ov = await get("/intelligence/overview" + (country ? "?country=" + encodeURIComponent(country) : ""));
    } catch (e) { ov = null; }
    try { cts = await get("/intelligence/countries"); } catch (e) { cts = null; }

    if (!ov) {
      const msg = country ? T("ov3.empty.country", { c: country }) : T("ov3.error");
      view.innerHTML = `<div class="card"><div class="empty">${esc(msg)}</div>` +
        (country ? `<div style="text-align:center;padding:0 0 20px"><a class="btn" href="#/">${esc(T("ov3.clear"))}</a></div>` : "") + `</div>`;
      return;
    }

    const cov = ov.coverage || {}, gc = ov.global_coverage || cov, intel = ov.intelligence || {};
    const scopeName = country ? ovLabel((ov.country || {}).label, lang) : T("ov3.scope.global");
    const empty = `<div class="empty">—</div>`;
    const geo = ov.geography || [], inds = ov.industries || [];
    const featured = ov.featured_enterprises || [], groups = ov.featured_groups || [];
    const rels = ov.relationship_highlights || [], risks = ov.risk_highlights || [];
    const events = ov.recent_enterprise_events || [], ais = ov.ai_highlights || [];

    const kpi = (label, value, note, href) => `
      <a class="kpi ovk" href="${href || "#"}" style="text-decoration:none">
        <div class="lab">${esc(label)}</div>
        <div class="val">${esc(value)}</div>
        <div class="note">${esc(note)}</div>
      </a>`;

    const indHost = inds.map((it, i) => {
      const lab = ovLabel(it.label, lang);
      return `<div class="rowline" data-ind="${esc(it.industry)}" data-key="${esc(it.industry_key || "")}" role="button" tabindex="0">
        <span>${esc(lab)}</span><b>${esc(num(it.entities))}</b><span class="sub">${esc(it.countries)} ${esc(T("common.country"))}</span></div>`;
    }).join("") || empty;

    const feat = featured.map((f) => `
      <a class="entcard" href="#/entity/${esc(f.uid)}">
        <div class="ech"><b>${esc(f.name)}</b><span class="badge">${esc(f.country)}</span></div>
        <div class="ecs">${esc(ovLabel(f.industry_label, lang))} · ${esc(T("ov3.score"))} <b>${f.score}</b>/100</div>
        <div class="ecr">${(f.reasons || []).slice(0, 3).map((x) => esc(x.detail)).join(" · ")}</div>
      </a>`).join("") || empty;

    const grp = groups.map((g) => `
      <a class="rowline" href="#/group/${esc(g.group_id)}"><span>${esc(g.name)}</span>
        <span class="sub">${esc(g.local_members)} ${esc(T("ov3.local"))} · ${esc(g.foreign_members)} ${esc(T("ov3.foreign"))}</span></a>`).join("") || empty;

    const rel = rels.map((r) => `
      <div class="rowline"><span>${esc(r.src.name)} → ${esc(r.dst.name)}</span>
        <span class="badge">${esc(r.relation_type)}</span>
        <span class="sub">${esc(r.direction)} · ${r.share_pct == null ? esc(T("evd.missing")) : esc(pct(r.share_pct))}${r.cross_border ? " · " + esc(T("ov3.cross")) : ""}</span></div>`).join("") || empty;

    const riskRows = risks.map((r) => `
      <button class="rowline evrow" data-event="${esc(r.event_id)}">
        <span>${esc(lang === "zh" ? r.title_zh : r.title_en)}</span>
        <span class="sub">${esc(r.entity)}</span>
        <span class="badge ${r.severity >= 3 ? "exp" : ""}">${esc(T("ov3.sev" + Math.min(5, r.severity)))}</span>
      </button>`).join("") || empty;

    const evRows = events.map((r) => `
      <button class="rowline evrow" data-event="${esc(r.event_id)}">
        <span>${esc(r.event_date)} · ${esc(lang === "zh" ? r.title_zh : r.title_en)}</span>
        <span class="sub">${esc(r.entity)}</span>
      </button>`).join("") || empty;

    const aiRows = ais.map((a) => `
      <a class="aicard" href="#/report/${esc(a.uid)}">
        <div class="ech"><b>${esc(a.name)}</b><span class="badge">${esc((AI_KEY_TEXT[a.key] || AI_KEY_TEXT.coverage)[lang] || a.key)}</span></div>
        <div class="ecs">${esc(T("ov3.ai.rule"))} · ${esc(T("ov3.score"))} ${a.score}/100</div>
        <div class="ecr">${esc(a.basis || "")}</div>
        <div class="ecg">${esc(a.pending || "")}</div>
      </a>`).join("") || empty;

    view.innerHTML = `
      <section class="intel-band ov-band">
        <div class="band-glow"></div>
        <div class="ov-inner">
          <div class="eyebrow">${esc(T("band.eyebrow"))}</div>
          <h1 class="h1">${esc(T("dash.title"))}</h1>
          <p class="lede">${esc(T("dash.sub"))}</p>
          <form class="scope-form" id="ov-form" role="search">
            <select id="ov-type" aria-label="${esc(T("sr.all"))}">
              <option value="all">${esc(T("sr.all"))}</option>
              <option value="company">${esc(T("sr.company"))}</option>
              <option value="person">${esc(T("sr.person"))}</option>
              <option value="group">${esc(T("sr.group"))}</option>
            </select>
            <input id="ov-q" placeholder="${esc(T("search.placeholder"))}" aria-label="${esc(T("search.placeholder"))}">
            <button class="btn primary" type="submit">${esc(T("nav.search"))}</button>
          </form>
          <div class="scope-line">
            ${country
              ? `<span class="scope-chip">${esc(T("ov3.kpi.country", { c: scopeName }))}</span>
                 <a class="scope-clear" href="#/">${esc(T("ov3.clear"))}</a>`
              : `<span class="sub">${esc(T("ov3.scope.global"))}</span>`}
          </div>
          <div class="ov-kpis">
            ${kpi(T("ov3.kpi.enterprises"), num(cov.enterprise_count), country ? scopeName : T("ov3.kpi.global"), "#/enterprises" + (country ? "?country=" + country : ""))}
            ${kpi(T("ov3.kpi.countries"), num(country ? cov.country_count : (gc.country_count || cov.country_count)), country ? scopeName : T("ov3.kpi.global"), "#/coverage")}
            ${kpi(T("ov3.kpi.people"), num(cov.people_count), country ? scopeName : T("ov3.kpi.global"), "#/people" + (country ? "?country=" + country : ""))}
            ${kpi(T("ov3.kpi.relations"), num(cov.relationship_count), country ? scopeName : T("ov3.kpi.global"), "#/network")}
            ${kpi(T("ov3.kpi.risk"), num(intel.risk_signals_total), T("ov3.risk.note"), "#/risk/overview" + (country ? "?country=" + country : ""))}
            ${kpi(T("ov3.kpi.ip"), num(intel.ip_records), T("ov3.ip.note", { n: num(intel.licence_records) }), "#/risk/overview" + (country ? "?country=" + country : ""))}
          </div>
        </div>
      </section>

      <section class="card ov-card">
        <div class="card-head"><div><h3>${esc(T("ov3.map.title"))}</h3><p>${esc(T("ov3.map.sub"))}</p></div>
          <a class="link" href="#/coverage">${esc(T("nav.coverage"))} →</a></div>
        <div id="ov-map" style="height:360px"></div>
        <div class="sub" style="padding:6px 2px 0">${esc(T("ov3.map.hint"))}</div>
      </section>

      <div class="grid-2">
        <section class="card ov-card">
          <div class="card-head"><div><h3>${esc(T("ov3.ind.title"))}</h3><p>${esc(T("ov3.ind.sub"))}</p></div></div>
          <div class="rowlist" id="ov-inds">${indHost}</div>
          <div class="sub" style="padding-top:8px">${esc(T("ov3.ind.hint"))}</div>
        </section>
        <section class="card ov-card">
          <div class="card-head"><div><h3>${esc(T("ov3.feat.title"))}</h3><p>${esc(T("ov3.feat.sub"))}</p></div>
            <a class="link" href="#/enterprises">${esc(T("common.all"))} →</a></div>
          <div class="entgrid">${feat}</div>
        </section>
      </div>

      <div class="grid-2">
        <section class="card ov-card">
          <div class="card-head"><div><h3>${esc(T("ov3.group.title"))}</h3></div></div>
          <div class="rowlist">${grp}</div>
        </section>
        <section class="card ov-card">
          <div class="card-head"><div><h3>${esc(T("ov3.rel.title"))}</h3><p>${esc(T("ov3.rel.sub"))}</p></div>
            <a class="link" href="#/network">${esc(T("nav.network"))} →</a></div>
          <div class="rowlist">${rel}</div>
        </section>
      </div>

      <div class="grid-2">
        <section class="card ov-card">
          <div class="card-head"><div><h3>${esc(T("ov3.risk.title"))}</h3></div>
            <a class="link" href="#/risk/overview">${esc(T("nav.risk"))} →</a></div>
          <div class="rowlist">${riskRows}</div>
        </section>
        <section class="card ov-card">
          <div class="card-head"><div><h3>${esc(T("ov3.recent.title"))}</h3></div></div>
          <div class="rowlist">${evRows}</div>
        </section>
      </div>

      <section class="card ov-card">
        <div class="card-head"><div><h3>${esc(T("ov3.ai.title"))}</h3><p>${esc(T("ov3.ai.sub"))}</p></div>
          <a class="link" href="#/advisor">${esc(T("nav.advisor"))} →</a></div>
        <div class="entgrid">${aiRows}</div>
        <div class="sub" style="padding-top:8px">${esc(T("ov3.ai.note"))}</div>
      </section>

      <p class="sub" style="padding:12px 2px 24px">${esc(ov3_notes(ov))}</p>`;

    const form = $("#ov-form");
    if (form) form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const q = $("#ov-q").value.trim();
      if (!q) return;
      const t = $("#ov-type").value || "all";
      location.hash = "#/search?q=" + encodeURIComponent(q) + "&type=" + encodeURIComponent(t);
    });

    const mapRows = (geo.length ? geo : (cts ? cts.items : [])).map((g) => ({
      code: g.code, value: g.entities, label: ovLabel(g.label, lang),
    }));
    const mapHost = $("#ov-map");
    if (mapHost && mapRows.length) {
      Charts.map(mapHost, mapRows, {
        height: 360, positions: OV_POS, selected: country || null, labelTop: 12,
        onSelect: (code) => { location.hash = code ? "#/?country=" + code : "#/"; },
      });
    }

    const bindInd = (row) => {
      const key = row.getAttribute("data-key") || "";
      const raw = row.getAttribute("data-ind") || "";
      const go = () => {
        const p = new URLSearchParams();
        if (country) p.set("country", country);
        if (key) p.set("industry_key", key); else if (raw) p.set("industry", raw);
        location.hash = "#/enterprises" + (p.toString() ? "?" + p.toString() : "");
      };
      row.addEventListener("click", go);
      row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
    };
    $$("#ov-inds .rowline").forEach(bindInd);

    $$(".evrow").forEach((b) => b.addEventListener("click", () => openEvent(b.getAttribute("data-event"))));
  }

  function ov3_notes(ov) {
    const q = (ov && ov.data_quality) || {};
    const notes = q.coverage_notes || [];
    return notes.map((n) => N.text(n)).filter(Boolean).join(" ");
  }

  async function renderSearchCenter(view, qs) {
    qs = qs || new URLSearchParams();
    const q = (qs.get("q") || "").trim();
    const type = qs.get("type") || "all";
    const tabs = [
      ["all", T("sr.all")], ["company", T("sr.company")], ["person", T("sr.person")], ["group", T("sr.group")],
    ];
    view.innerHTML = `
      <div class="page-head"><div><h1>${esc(T("sr.title"))}</h1><p>${esc(T("sr.sub"))}</p></div></div>
      <div class="card">
        <form id="sr-form" role="search" style="display:flex;gap:10px;flex-wrap:wrap">
          <input id="sr-q" value="${esc(q)}" placeholder="${esc(T("sr.ph"))}" aria-label="${esc(T("sr.ph"))}"
                 style="flex:1 1 320px;padding:10px 12px;border:1px solid var(--line);border-radius:9px">
          <button class="btn primary" type="submit">${esc(T("sr.go"))}</button>
        </form>
        <div class="subtabs" style="margin-top:12px">
          ${tabs.map(([k, lab]) => `<a class="subtab ${k === type ? "on" : ""}" href="#/search?q=${encodeURIComponent(q)}&type=${k}">${esc(lab)}</a>`).join("")}
        </div>
        <div class="sub" style="padding-top:6px">${esc(T("sr.hint"))}</div>
      </div>
      <div id="sr-body"><div class="card"><div class="empty">${esc(T("common.loading"))}</div></div></div>`;

    $("#sr-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      const v = $("#sr-q").value.trim();
      const t = type || "all";
      location.hash = "#/search?q=" + encodeURIComponent(v) + "&type=" + encodeURIComponent(t);
    });
    if (!q) { $("#sr-body").innerHTML = `<div class="card"><div class="empty">${esc(T("sr.hint"))}</div></div>`; return; }

    try {
      const d = await get("/search/all?q=" + encodeURIComponent(q) + "&limit=10");
      const sec = (title, rows, render, total) => (type !== "all" && type !== title) ? "" : `
        <section class="card" style="margin-bottom:14px">
          <div class="card-head"><div><h3>${esc(T("sr." + title))}</h3><p>${esc(num(total))} ${esc(T("common.results"))}</p></div></div>
          <div class="rowlist">${rows.length ? rows.map(render).join("") : `<div class="empty">${esc(T("sr.empty", { q: q }))}</div>`}</div>
        </section>`;
      const comp = sec("company", d.companies.items, (r) => `
        <a class="rowline" href="#/entity/${esc(r.uid)}"><span>${esc(r.entity_name)}</span>
          <span class="sub">${esc(r.country_code)} · ${esc(ovLabel(r.industry_label, state.lang || "zh"))}</span></a>`, d.companies.total);
      const ppl = sec("person", d.people.items, (r) => `
        <a class="rowline" href="#/person/${esc(r.person_uid)}"><span>${esc(r.name)}${r.name_en ? " · " + esc(r.name_en) : ""}</span>
          <span class="sub">${esc(r.country || "")} · ${esc(r.companies || 0)} ${esc(T("common.company"))}</span></a>`, d.people.total);
      const grp = sec("group", d.groups.items, (r) => `
        <a class="rowline" href="#/group/${esc(r.group_id)}"><span>${esc(r.name)}</span>
          <span class="sub">${esc(r.members)} ${esc(T("ov3.local"))} · ${esc(r.countries)} ${esc(T("common.country"))}</span></a>`, d.groups.total);
      $("#sr-body").innerHTML = comp + ppl + grp ||
        `<div class="card"><div class="empty">${esc(T("sr.empty", { q: q }))}</div></div>`;
    } catch (e) {
      $("#sr-body").innerHTML = `<div class="card"><div class="empty">${esc(T("sr.error"))}</div></div>`;
    }
  }

  async function openEvent(eventId) {
    if (!eventId) return;
    if (!window.GTIProfile || !window.GTIProfile.drawer) return;
    try {
      const d = await get("/intelligence/events/" + encodeURIComponent(eventId));
      const lang = state.lang || "zh";
      const lab = (k) => T("evd." + k);
      const rows = [
        [lab("entity"), d.entity.name + " (" + d.entity.country + ")"],
        [lab("date"), d.event_date || T("evd.missing")],
        [lab("category"), d.category],
        [lab("severity"), String(d.severity)],
        [lab("amount"), d.amount_usd == null ? T("evd.missing") : money(d.amount_usd)],
        [lab("status"), d.status || T("evd.missing")],
        [lab("evidence"), (d.evidence && (d.evidence.evidence_no || "") + " · " + (d.evidence.authority || "")) || T("evd.missing")],
        [lab("provenance"), (d.provenance && (N.label(d.provenance.source_type) + " · " + N.label(d.provenance.verification_status))) || T("evd.missing")],
      ];
      window.GTIProfile.drawer((d.title && (lang === "zh" ? d.title.zh : d.title.en)) || lab("title"),
        window.GTIProfile.kv(rows), {
          type: d.category, href: "#/entity/" + d.entity.uid, hrefLabel: T("evd.open"),
        });
    } catch (e) { toast(T("evd.missing")); }
  }

  async function renderCompanies(view, qs) {
    qs = qs || new URLSearchParams();
    const st = {
      q: qs.get("q") || "",
      country: String(qs.get("country") || "").toUpperCase(),
      industry: qs.get("industry") || "",
      industryKey: qs.get("industry_key") || "",
      sort: qs.get("sort") || "trade",
      page: Math.max(1, parseInt(qs.get("page") || "1", 10) || 1),
    };
    const LIMIT = 25;
    view.innerHTML = `
      <div class="page-head"><div><h1>${esc(T("nav.enterprises"))}</h1><p>${esc(T("company.browse.sub"))}</p></div></div>
      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <input id="cq" placeholder="${esc(T("search.placeholder"))}" value="${esc(st.q)}"
                 style="flex:1 1 280px;padding:9px 12px;border:1px solid var(--line);border-radius:8px;font-size:13px">
          <select id="ccountry" style="padding:9px 10px;border:1px solid var(--line);border-radius:8px"></select>
          <select id="cindustry" style="padding:9px 10px;border:1px solid var(--line);border-radius:8px;max-width:240px"></select>
          <select id="csort" style="padding:9px 10px;border:1px solid var(--line);border-radius:8px">
            <option value="trade">${esc(T("common.value"))}</option>
            <option value="months">${esc(T("company.kpi.months"))}</option>
            <option value="name">${esc(T("common.company"))}</option>
          </select>
          <button class="btn" id="creset">${esc(T("list.reset"))}</button>
        </div>
      </div>
      <div class="card"><div id="clist"><div class="empty">${esc(T("common.loading"))}</div></div></div>`;

    const sync = () => {
      const p = new URLSearchParams();
      if (st.q) p.set("q", st.q);
      if (st.country) p.set("country", st.country);
      if (st.industryKey) p.set("industry_key", st.industryKey);
      else if (st.industry) p.set("industry", st.industry);
      if (st.sort && st.sort !== "trade") p.set("sort", st.sort);
      if (st.page > 1) p.set("page", String(st.page));
      const target = "#/enterprises" + (p.toString() ? "?" + p.toString() : "");
      if (location.hash !== target) history.replaceState(null, "", target);
    };

    let cseq = 0;
    const load = async () => {
      const my = ++cseq;
      const host = $("#clist");
      const first = !host.querySelector("table");
      host.classList.add("is-loading");
      if (first) host.innerHTML = `<div class="empty">${esc(T("common.loading"))}</div>`;
      const q = new URLSearchParams({ limit: LIMIT, offset: (st.page - 1) * LIMIT, sort: st.sort });
      if (st.q) q.set("q", st.q);
      if (st.country) q.set("country", st.country);
      if (st.industryKey) q.set("industry_key", st.industryKey);
      else if (st.industry) q.set("industry", st.industry);
      let d;
      try { d = await get("/entities?" + q.toString()); }
      catch (e) {
        if (my !== cseq) return;
        host.classList.remove("is-loading");
        if (first) host.innerHTML = `<div class="empty">${esc(String(e.message || e))}</div>`;
        return;
      }
      if (my !== cseq) return;
      host.classList.remove("is-loading");
      sync();
      fillFacets(d);
      if (!d.items.length) { host.innerHTML = `<div class="empty">${esc(T("sr.empty", { q: st.q || "—" }))}</div>`; return; }
      const pages = Math.max(1, Math.ceil(d.total / d.limit));
      host.innerHTML = `
        <table><thead><tr>
          <th>${esc(T("common.company"))}</th><th>${esc(T("common.country"))}</th>
          <th>${esc(T("common.industry"))}</th><th class="num">${esc(T("common.value"))}</th>
          <th class="num">${esc(T("company.kpi.months"))}</th><th>${esc(T("search.status"))}</th>
        </tr></thead><tbody>
          ${d.items.map((r) => `<tr data-uid="${esc(r.uid)}">
            <td><div class="name">${esc(r.entity_name)}</div>
              <div class="sub">${esc(r.english_name || r.entity_id || "")}</div></td>
            <td>${esc(r.country_code)} · ${esc(r.province || "")}</td>
            <td>${esc(ovLabel(r.industry_label, state.lang || "zh"))}</td>
            <td class="num">${esc(money(r.trade_usd))}</td>
            <td class="num">${esc(r.months)}</td>
            <td><span class="badge warn dot">${esc(N.label(r.data_status))}</span></td>
          </tr>`).join("")}
        </tbody></table>
        <div style="display:flex;align-items:center;gap:10px;padding:12px 2px 0">
          <span class="sub">${esc(num(d.total))} ${esc(T("common.company"))} · ${esc(T("list.page"))} ${st.page}/${pages}</span>
          <span style="margin-left:auto;display:flex;gap:8px">
            <button class="btn ghost" id="cprev" ${st.page > 1 ? "" : "disabled"}>←</button>
            <button class="btn ghost" id="cnext" ${st.page < pages ? "" : "disabled"}>→</button>
          </span>
        </div>`;
      $$("#clist tbody tr").forEach((tr) => tr.addEventListener("click", () => goEntity(tr.getAttribute("data-uid"))));
      host.classList.remove("is-loading");
      $("#cprev").addEventListener("click", () => { st.page = Math.max(1, st.page - 1); load(); });
      $("#cnext").addEventListener("click", () => { st.page = st.page + 1; load(); });
    };

    let CANON = null;
    async function fillFacets(d) {
      const cs = $("#ccountry"), is = $("#cindustry");
      cs.innerHTML = `<option value="">${esc(T("common.all_countries"))}</option>` +
        d.facets.countries.map((c) => `<option value="${esc(c.code)}">${esc(c.code)} (${c.entities})</option>`).join("");
      cs.value = st.country;
      if (!CANON) {
        try {
          const ov = await get("/intelligence/overview");
          CANON = (ov.industries || []).map((it) => ({ key: it.industry_key, label: it.label, n: it.entities }));
        } catch (e) { CANON = []; }
      }
      const opts = CANON.map((it) => {
        const lab = ovLabel(it.label, state.lang || "zh");
        return `<option value="k:${esc(it.key)}">${esc(lab)} (${it.n})</option>`;
      }).join("");
      is.innerHTML = `<option value="">${esc(T("common.industry"))}: ${esc(T("common.all"))}</option>` + opts;
      is.value = st.industryKey ? "k:" + st.industryKey : (st.industry ? "" : "");
    }

    let tmr = null;
    $("#cq").addEventListener("input", (ev) => {
      clearTimeout(tmr);
      tmr = setTimeout(() => { st.q = ev.target.value.trim(); st.page = 1; load(); }, 260);
    });
    $("#ccountry").addEventListener("change", (ev) => { st.country = ev.target.value; st.page = 1; load(); });
    $("#cindustry").addEventListener("change", (ev) => {
      const v = ev.target.value || "";
      if (v.startsWith("k:")) { st.industryKey = v.slice(2); st.industry = ""; }
      else { st.industry = v; st.industryKey = ""; }
      st.page = 1; load();
    });
    $("#csort").addEventListener("change", (ev) => { st.sort = ev.target.value; st.page = 1; load(); });
    $("#creset").addEventListener("click", () => {
      st.q = ""; st.country = ""; st.industry = ""; st.industryKey = ""; st.sort = "trade"; st.page = 1;
      $("#cq").value = "";
      load();
    });
    await load();
  }

  /* ---------------- company ---------------- */

  const WL_KEY = "gti.watchlist";
function wlLoad() { try { return JSON.parse(localStorage.getItem(WL_KEY) || "[]"); } catch (e) { return []; } }
function wlSave(list) { localStorage.setItem(WL_KEY, JSON.stringify(list.slice(0, 200))); }
function wlHas(uid) { return wlLoad().some((x) => x.uid === uid); }
function wlRemove(uid) { wlSave(wlLoad().filter((x) => x.uid !== uid)); }
function wlAdd(ent) {
  const list = wlLoad().filter((x) => x.uid !== ent.uid);
  list.unshift({ uid: ent.uid, name: ent.legal_name || ent.entity_name, country: ent.country_code, industry: ent.industry, added: new Date().toISOString().slice(0, 10) });
  wlSave(list);
}

async function renderWatchlist(view) {
  const dropEntityTabs = () => document.querySelectorAll(".etabs, .tab-pane, #tab-overview").forEach((n) => n.remove());
  dropEntityTabs();
  const list = wlLoad();
  if (!list.length) {
    view.innerHTML = `<div class="page-head"><div><h1>${esc(T("wl.title"))}</h1><p class="sub">${esc(T("wl.sub", { n: 0 }))}</p></div></div>` +
      `<div class="card"><div class="empty">${esc(T("wl.empty"))}</div></div>`;
    return;
  }
  const rows = await Promise.all(list.map(async (x) => {
    let risk = 0, months = 0;
    try { const ev = await get("/entities/" + encodeURIComponent(x.uid) + "/events?limit=120"); risk = (ev.counts && ((ev.counts.judicial || 0) + (ev.counts.admin || 0))) || 0; } catch (e) {}
    try { const r = await get("/entities/" + encodeURIComponent(x.uid) + "/relations"); months = (r.coverage && r.coverage.months) || 0; } catch (e) {}
    return Object.assign({}, x, { risk: risk, months: months });
  }));
  view.innerHTML = `
    <div class="page-head"><div><h1>${esc(T("wl.title"))}</h1><p class="sub">${esc(T("wl.sub", { n: rows.length }))}</p></div></div>
    <div class="card"><div class="card-head"><div><h3>${esc(T("wl.count", { n: rows.length }))}</h3></div></div>
      <table class="tbl"><thead><tr>
        <th>${esc(T("wl.col.company"))}</th><th>${esc(T("wl.col.country"))}</th><th>${esc(T("wl.col.industry"))}</th>
        <th>${esc(T("wl.col.months"))}</th><th>${esc(T("wl.col.risk"))}</th><th>${esc(T("wl.col.added"))}</th><th></th>
      </tr></thead><tbody>
      ${rows.map((r) => `<tr data-uid="${esc(r.uid)}">
        <td>${esc(r.name || r.uid)}</td><td>${esc(r.country || "")}</td><td>${esc(r.industry || "")}</td>
        <td>${esc(String(r.months))}</td><td>${r.risk > 0 ? `<span class="badge warn">${esc(String(r.risk))}</span>` : "—"}</td>
        <td>${esc(r.added || "")}</td>
        <td><button class="btn ghost" data-wl-remove="${esc(r.uid)}">${esc(T("wl.remove"))}</button></td>
      </tr>`).join("")}
      </tbody></table></div>`;
  view.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", (ev) => {
    if (ev.target.closest("[data-wl-remove]")) return;
    location.hash = "#/entity/" + tr.getAttribute("data-uid");
  }));
  view.querySelectorAll("[data-wl-remove]").forEach((b) => b.addEventListener("click", (ev) => {
    ev.stopPropagation(); wlRemove(b.getAttribute("data-wl-remove")); renderWatchlist(view);
  }));
  dropEntityTabs();
}

function companySkeleton() {
    const tabs = Array.from({ length: 10 }).map(() => `<span class="skel skel-tab"></span>`).join("");
    return `<div id="ent-identity"><div class="card" style="margin-bottom:14px"><div class="identity">
        <div style="min-width:0;flex:1">
          <div class="skel skel-line" style="width:42%;height:26px"></div>
          <div class="skel skel-line" style="width:26%"></div>
          <div class="skel skel-line" style="width:62%;margin-top:12px"></div>
          <div class="skel skel-line" style="width:38%"></div>
        </div></div></div></div>
      <div id="ent-panes">
        <div class="etabs">${tabs}</div>
        <div class="card"><div class="skel skel-line" style="width:28%"></div>
          <div class="skel skel-block"></div><div class="skel skel-block" style="height:120px"></div></div>
      </div>`;
  }

async function renderCompany(view, uid, __seqGuard) {
    view.innerHTML = companySkeleton();
    const eP = get("/entities/" + encodeURIComponent(uid));
    const relP = get("/entities/" + encodeURIComponent(uid) + "/relations")
      .catch(() => ({ markets: [], coverage: { markets: 0, buyer_evidence: {} } }));
    const evP = get("/entities/" + encodeURIComponent(uid) + "/events?limit=120")
      .catch(() => ({ total: 0, counts: {}, items: [] }));
    let e;
    try { e = await eP; } catch (err) {
      view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.notfound"))}</div></div>`;
      return;
    }
    if (__seqGuard !== ROUTE_SEQ) return;
    const [rel, ev] = await Promise.all([relP, evP]);
    if (__seqGuard !== ROUTE_SEQ || !location.hash.startsWith("#/entity/")) return;

    state.uid = e.uid; localStorage.setItem("gti.uid", e.uid);
    // every trade figure on this page comes from the relations layer
    const hasRel = !!(rel && rel.coverage && Number(rel.coverage.months || 0) > 0);
    const cRaw = (rel && rel.coverage) || {};
    const c = Object.assign({}, cRaw, { months_with_data: cRaw.months_with_data != null ? cRaw.months_with_data : cRaw.months });
    const monthlyRows = (rel && rel.monthly) || [];
    const exportTotal = Number(c.export_usd || 0);
    const importTotal = Number(c.import_usd || 0);
    const chapterRows = exportTotal >= importTotal
      ? (rel.chapters || [])
      : (rel.sourcing_chapters || []);
    const products = chapterRows.length
      ? chapterRows.map((p) => ({ label: label(p), value: p.usd, synthetic: p.synthetic_hs_rows, rows: p.hs_rows }))
      : [];
    const partnerRows = (rel.markets || []).map((m) => ({
      label: label(m), value: (m.export_usd || 0) + (m.import_usd || 0),
    }));
    const idn = (e.identifiers || [])[0] || {};
    const title = e.legal_name || e.entity_name || e.native_name || uid;
    const subtitle = e.english_name || "";

    const pageHtml = `
      <div class="card" style="margin-bottom:14px">
        <div class="identity">
          <div style="min-width:0">
            <h1>${esc(title)}</h1>
            ${subtitle ? `<div class="en">${esc(subtitle)}</div>` : ""}
            <div class="meta">
              <span>${esc(e.country_code)}${e.province || e.city ? " · " + esc(e.province && e.city && e.province !== e.city ? `${e.province} · ${e.city}` : (e.city || e.province)) : ""}</span>
              ${e.industry ? `<span>${esc(e.industry)}</span>` : ""}
              ${e.established_year ? `<span>${esc(T("company.established"))} ${esc(e.established_year)}</span>` : ""}
              ${idn.identifier_value ? `<span class="mono">${esc(idn.identifier_type)} ${esc(idn.identifier_value)}</span>` : ""}
              ${e.entity_id ? `<span class="mono">${esc(e.entity_id)}</span>` : ""}
            </div>
            <div class="meta" style="margin-top:8px">
              <span class="badge warn dot">${esc(N.label(e.data_status))}</span>
              <span class="badge mut">${esc(N.label(e.identity_status || "unverified"))}</span>
              <span class="badge mut mono">${esc(e.uid || "")}</span>
            </div>
          </div>
          <div class="right">
            <div style="display:flex;gap:8px">
              <button class="btn ghost" id="wl-toggle" title="${esc(T("wl.toggle"))}">${wlHas(e.uid) ? "★" : "☆"} ${esc(T("wl.short"))}</button>
              <button class="btn ghost" id="go-opp">${esc(T("nav.opp"))}</button>
              <button class="btn ghost" id="go-net">${esc(T("nav.network"))}</button>
              <button class="btn dark" id="go-report">${esc(T("nav.report"))}</button>
            </div>
          </div>
        </div>
      </div>

      <div class="grid g4" style="margin-bottom:14px">
        <div class="card kpi"><div class="accent"></div>
          <div class="lab">${esc(T("company.kpi.exports"))}</div>
          <div class="val">${hasRel ? esc(money(c.export_usd)) : "—"}</div>
          <div class="note">${hasRel ? esc(T("company.kpi.total")) + " " + esc(money(c.total_usd)) : esc(T("company.kpi.no_rel"))}</div></div>
        <div class="card kpi"><div class="accent"></div>
          <div class="lab">${esc(T("company.kpi.imports"))}</div>
          <div class="val">${hasRel ? esc(money(c.import_usd)) : "—"}</div>
          <div class="note">${esc(T("common.export"))} / ${esc(T("common.import"))}</div></div>
        <div class="card kpi"><div class="accent"></div>
          <div class="lab">${esc(T("company.kpi.months"))}</div>
          <div class="val">${hasRel ? esc(c.months_with_data || 0) : "—"}</div>
          <div class="note">${esc((c.first_month || "—") + " → " + (c.last_month || "—"))}</div></div>
        <div class="card kpi"><div class="accent"></div>
          <div class="lab">${esc(T("company.kpi.partners"))}</div>
          <div class="val">${hasRel ? esc(c.markets || c.market || 0) : "—"}</div>
          <div class="note">${(rel.markets || []).length ? esc(T("company.kpi.top_note", { label: label(rel.markets[0]), share: pct(rel.markets[0].share_pct) })) : esc(T("common.none"))}</div></div>
      </div>

      <div class="grid g-2-1" style="margin-bottom:14px">
        <div class="card">
          <div class="card-head"><div><h3>${esc(T("company.trend"))}</h3>
            <div class="sub">${esc(T("company.trend.sub"))}</div></div></div>
          <div id="eflow" style="position:relative"></div>
        </div>
        <div class="card">
          <div class="card-head"><div><h3>${esc(T("company.products"))}</h3>
            <div class="sub">${esc(T("company.products.sub"))}</div></div></div>
          <div class="bars" id="eprods"></div>
          <div class="note" id="eprod-note"></div>
        </div>
      </div>

      <div class="grid g2" style="margin-bottom:14px">
        <div class="card">
          <div class="card-head"><div><h3>${esc(T("company.markets"))}</h3>
            <div class="sub">${esc(T("company.markets.sub"))}</div></div></div>
          <div class="bars" id="emarkets"></div>
        </div>
        <div class="card">
          <div class="card-head"><div><h3>${esc(T("company.provenance"))}</h3>
            <div class="sub">${esc(T("company.provenance.sub"))}</div></div></div>
          <table><tbody>
            ${(e.sources || []).map((s) => `<tr>
              <td><div class="name">${esc(N.sourceName(s.source_name))}</div>
                <div class="sub">${esc(N.label(s.source_type))} · ${esc(N.text(s.used_for || ""))}</div></td>
              <td class="num"><span class="badge ${s.is_synthetic ? "warn" : "ok"} dot">${esc(N.label(s.trust_level))}</span></td>
            </tr>`).join("") || `<tr><td class="sub">—</td></tr>`}
          </tbody></table>
          <div class="note">${esc(T("company.datastatus"))}: ${esc(N.label(e.data_status))}</div>
        </div>
      </div>`;
    const cut = pageHtml.indexOf('<div class="grid g4"');
    const identityHtml = cut > 0 ? pageHtml.slice(0, cut) : pageHtml;
    const tradeMarkup = cut > 0 ? pageHtml.slice(cut) : "";
    const tradeHtml = `<div class="stack">${tradeMarkup}<div id="market-intel" class="stack"></div></div>`;
    const ident = document.getElementById("ent-identity");
    if (ident) ident.innerHTML = identityHtml;
    else view.innerHTML = identityHtml + '<div id="ent-panes"></div>';

    const wlBtn = $("#wl-toggle");
    if (wlBtn) wlBtn.addEventListener("click", () => {
      if (wlHas(uid)) wlRemove(uid); else wlAdd(e);
      wlBtn.textContent = (wlHas(uid) ? "★ " : "☆ ") + T("wl.short");
    });
    $("#go-opp").addEventListener("click", () => { location.hash = "#/opportunities/" + uid; });
    $("#go-net").addEventListener("click", () => { location.hash = "#/network"; });
    $("#go-report").addEventListener("click", () => { location.hash = "#/report"; });

    const monthly = monthlyRows.map((m) => ({
      month: m.month, export: m.export_usd, import: m.import_usd,
    }));
    let chartsDone = false;
    window.__companyCharts = () => {
      if (chartsDone || !document.getElementById("eflow")) return;
      chartsDone = true;
      if (monthly.length) {
        Charts.flow($("#eflow"), monthly, { height: 230, legendExport: T("common.export"), legendImport: T("common.import") });
      } else {
        $("#eflow").innerHTML = `<div class="gap-note">${esc(T("company.nodata"))}</div>`;
      }
      Charts.bars($("#eprods"), products.slice(0, 6), { percent: false });
      Charts.bars($("#emarkets"), partnerRows.slice(0, 7), { percent: false });
      const note = $("#eprod-note");
      if (note && hasRel) {
        note.textContent = (synthShare >= 100 ? T("company.products.simulated")
          : T("company.products.partial", { pct: pct(synthShare) })) + " · " + provText;
        note.style.color = synthShare >= 100 ? "var(--amber-2)" : "";
      }
    };
    let intelDone = false;
    window.__companyAfter = () => {
      if (!intelDone) { intelDone = true; renderMarketIntel(uid); }
    };

    const prov = (e.provenance || rel.provenance || {});
    const synthShare = Number(prov.hs_synthetic_share_pct || 0);
    const gkey = prov.hs_granularity_key || "unverified";
    const nameStatus = (e.name_translation_status || "legacy_unverified");
    const provText = [
      T("prov.hs." + gkey, { value: prov.hs_granularity || "—" }),
      T("prov.hs_rows", { n: num(prov.hs_synthetic_rows || 0) }),
      T("prov.fx", { n: num(prov.fx_implied_rows || 0) }),
      T("prov.name", { value: T("prov.name." + nameStatus) }),
    ].join(" · ");

    if (window.GTIProfile) {
      window.GTIProfile.mount(view, { e: e, rel: rel, ev: ev, uid: uid, t: T, tradeHtml: tradeHtml });
    }
  }

  /* ---------------- network ---------------- */

  const ENTITY_TABS = ["overview", "profile", "ownership", "people", "group", "graph", "legal", "ip", "licences", "trade"];

  function networkBackTarget(uid, from, returnTo) {
    const fallback = "#/entity/" + uid + "/graph";
    if (returnTo) {
      try {
        const r = decodeURIComponent(returnTo);
        if (r.indexOf("#/entity/" + uid + "/") === 0) {
          const tab = r.split("/")[3];
          if (ENTITY_TABS.indexOf(tab) >= 0) return "#/entity/" + uid + "/" + tab;
        }
      } catch (e) { /* malformed returnTo falls through */ }
    }
    return from === "trade" ? "#/entity/" + uid + "/trade" : fallback;
  }

  async function renderNetwork(view, uid, from, returnTo) {
    if (!uid) {
      view.innerHTML = `
        <div class="page-head"><div><h1>${esc(T("nav.network"))}</h1><p>${esc(T("net.pick.sub"))}</p></div></div>
        <div class="card">
          <div class="toolbar"><input id="netq" placeholder="${esc(T("search.placeholder"))}">
            <button class="btn" id="netgo">${esc(T("common.search"))}</button></div>
          <div id="netpick"></div>
        </div>`;
      const run = async () => {
        const q = ($("#netq").value || "").trim();
        if (!q) return;
        const host = $("#netpick");
        host.innerHTML = `<div class="empty">${esc(T("common.loading"))}</div>`;
        try {
          const d = await get("/entities?limit=8&q=" + encodeURIComponent(q));
          host.innerHTML = (d.items || []).map((r) => `<div class="rowline" data-uid="${esc(r.uid)}">
            <div><b>${esc(r.entity_name)}</b><div class="sub">${esc(r.country_code)} · ${esc(r.industry_label || "")}</div></div>
            <span class="badge mut">→</span></div>`).join("") || `<div class="empty">${esc(T("sr.empty", { q: q }))}</div>`;
          $$("#netpick .rowline").forEach((el) => el.addEventListener("click", () => { location.hash = "#/network/" + el.dataset.uid; }));
        } catch (e) { host.innerHTML = `<div class="empty">${esc(String(e.message || e))}</div>`; }
      };
      $("#netgo").addEventListener("click", run);
      $("#netq").addEventListener("keydown", (e) => { if (e.key === "Enter") run(); });
      return;
    }
    view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    let data;
    try { data = await get("/entities/" + encodeURIComponent(uid) + "/network"); } catch (err) {
      view.innerHTML = `<div class="card"><div class="empty">${esc(String(err.message || err))}</div></div>`;
      return;
    }
    view.innerHTML = `
      <div class="page-head">
        <div><h1>${esc(T("net.title"))}</h1><p>${esc(T("net.sub"))}</p></div>
        <div class="actions">
          <button class="btn ghost" id="net-back">${esc(T("common.back"))}</button>
          <button class="btn ghost" id="net-report">${esc(T("nav.report"))}</button>
        </div>
      </div>
      <div class="grid g-2-1">
        <div class="net-wrap">
          <div class="net-tools">
            <button id="net-in" title="${esc(T("net.zoom.in"))}">+</button>
            <button id="net-out" title="${esc(T("net.zoom.out"))}">−</button>
            <button id="net-reset" title="${esc(T("net.reset"))}">⟲</button>
          </div>
          <div id="graph"></div>
          <div class="net-legend">
            <span class="lg"><i style="background:#08182a"></i>${esc(T("net.legend.center"))}</span>
            <span class="lg"><i style="background:#2c6f94"></i>${esc(T("net.legend.country"))}</span>
            <span class="lg"><i style="background:#0aa3b8"></i>${esc(T("net.legend.buyer"))}</span>
            <span class="lg"><i class="sq" style="background:#c07b1b"></i>${esc(T("net.legend.supplier"))}</span>
            <span class="lg"><i class="line"></i>${esc(T("net.legend.edge"))}</span>
          </div>
        </div>
        <div class="card net-side" id="net-side"></div>
      </div>`;

    $("#net-back").addEventListener("click", () => {
      location.hash = networkBackTarget(uid, from, returnTo);
    });
    $("#net-report").addEventListener("click", () => { location.hash = "#/report"; });
    Graph.render($("#graph"), data, {
      label: label, money: money, T: T,
      onSelect: (sel) => renderNetSide(sel, data),
    });
    renderNetSide({ type: "center" }, data);
  }

  function renderNetSide(sel, data) {
    const host = $("#net-side");
    if (!host) return;
    const center = data.center || {};
    const head = `<h3 style="margin-bottom:2px">${esc(T("net.panel"))}</h3>
      <div class="sub" style="margin-bottom:10px">${esc(T("net.panel.pick"))}</div>`;

    if (sel.type === "edge") {
      const e = sel.edge, d = e.data || {};
      const name = e.kind === "country" ? label(d) : (d.name || "");
      const sub = e.kind === "country"
        ? T("net.edge.aggregate")
        : (d.country_name || d.code || "") + " · " + T("net.edge." + (e.kind === "buyer" ? "export" : "import"));
      host.innerHTML = `<h3>${esc(name)}</h3><div class="sub">${esc(sub)}</div>
        <div class="side-block"><h4>${esc(T("net.evidence"))}</h4>
          <div class="kv">
            <dt>${esc(T("common.value"))}</dt><dd>${esc(money(e.value))}</dd>
            ${d.records != null ? `<dt>${esc(T("net.records"))}</dt><dd>${esc(d.records)}</dd>` : ""}
            ${d.bl_count != null ? `<dt>${esc(T("net.bls"))}</dt><dd>${esc(d.bl_count)}</dd>` : ""}
            <dt>${esc(T("net.first"))}</dt><dd>${esc(d.first || "—")}</dd>
            <dt>${esc(T("net.last"))}</dt><dd>${esc(d.last || "—")}</dd>
            <dt>${esc(T("net.evidence.source"))}</dt><dd>${esc(T("net.ev." + (e.evidence || "customs_aggregate")))}</dd>
          </div></div>
        <div class="agg-note">${esc(T("net.edge.note"))}</div>`;
      return;
    }

    if (sel.type === "supplier") {
      const sp = sel.node.data;
      host.innerHTML = `<h3>${esc(sp.name || "")}</h3>
        <div class="sub">${esc(sp.country_name || sp.code || "")} · ${esc(T("net.supplier.role"))}</div>
        <div class="side-block"><div class="kv">
          <dt>${esc(T("common.value"))}</dt><dd>${esc(money(sp.usd))}</dd>
          <dt>${esc(T("net.records"))}</dt><dd>${esc(sp.records || 0)}</dd>
          <dt>${esc(T("net.first"))}</dt><dd>${esc(sp.first || "—")}</dd>
          <dt>${esc(T("net.last"))}</dt><dd>${esc(sp.last || "—")}</dd>
          <dt>${esc(T("net.evidence.source"))}</dt><dd>${esc(T("net.ev.customs_import"))}</dd>
        </div></div>`;
      return;
    }

    if (sel.type === "buyer") {
      const b = sel.node.data;
      host.innerHTML = `<h3>${esc(b.name || "")}</h3>
        <div class="sub">${esc(b.country_name || b.country_code || "")} · ${esc(T("net.buyer.role"))}</div>
        <div class="side-block"><div class="kv">
          <dt>${esc(T("common.value"))}</dt><dd>${esc(money(b.usd))}</dd>
          <dt>${esc(T("net.bls"))}</dt><dd>${esc(b.bls != null ? b.bls : (b.bl_count || 0))}</dd>
          <dt>${esc(T("net.first"))}</dt><dd>${esc(b.first || "—")}</dd>
          <dt>${esc(T("net.last"))}</dt><dd>${esc(b.last || "—")}</dd>
          <dt>${esc(T("net.evidence.source"))}</dt><dd>${esc(T("net.ev.bill_of_lading"))}</dd>
        </div></div>`;
      return;
    }

    if (sel.type === "country") {
      const p = sel.node.data;
      host.innerHTML = head + `<div class="side-block"><h4>${esc(label(p))}</h4>
        <div class="kv">
          <dt>${esc(T("common.value"))}</dt><dd>${esc(money(p.usd))}</dd>
          <dt>${esc(T("common.export"))}</dt><dd>${esc(money(p.export_usd))}</dd>
          <dt>${esc(T("common.import"))}</dt><dd>${esc(money(p.import_usd))}</dd>
          <dt>${esc(T("net.records"))}</dt><dd>${esc(p.records || 0)}</dd>
          <dt>${esc(T("net.first"))}</dt><dd>${esc(p.first || "—")}</dd>
          <dt>${esc(T("net.last"))}</dt><dd>${esc(p.last || "—")}</dd>
        </div></div>
        <div class="agg-note">${esc(T("net.edge.aggregate"))}</div>`;
      return;
    }

    const list = (rows, fmt) => rows.length
      ? rows.map((r) => `<div class="rowline"><span>${fmt.html ? fmt.html(r) : esc(fmt.name(r))}</span><b>${esc(money(r.usd))}</b></div>`).join("")
      : `<div class="mut">—</div>`;

    host.innerHTML = head + `
      <div class="side-block"><h4>${esc(T("net.kpi"))}</h4>
        <div class="kv">
          <dt>${esc(T("common.export"))}</dt><dd>${esc((center.export_usd || 0) > 0 ? money(center.export_usd) : "—")}</dd>
          <dt>${esc(T("common.import"))}</dt><dd>${esc((center.import_usd || 0) > 0 ? money(center.import_usd) : "—")}</dd>
          <dt>${esc(T("net.months"))}</dt><dd>${esc(center.months || 0)}</dd>
          <dt>${esc(T("common.total"))}</dt><dd>${esc(((center.export_usd || 0) + (center.import_usd || 0)) > 0 ? money((center.export_usd || 0) + (center.import_usd || 0)) : "—")}</dd>
        </div></div>
      <div class="side-block"><h4>${esc(T("net.suppliers"))}</h4>
        ${list((data.suppliers || []).slice(0, 6), { html: (r) => esc(r.name || "") + ` <i class="mut">${esc(r.code || "")}</i>` })}</div>
      <div class="side-block"><h4>${esc(T("net.buyers"))}</h4>
        ${list((data.buyers || []).slice(0, 6), { name: (r) => r.name || "" })}</div>
      <div class="side-block"><h4>${esc(T("common.country"))}</h4>
        ${(data.partners || []).slice(0, 6).map((p) => `<div class="rowline"><span>${esc(label(p))}</span><b>${esc(money(p.usd))}</b></div>`).join("")}</div>`;
  }

  /* ---------------- report ---------------- */

  function factLine(f, r) {
    if (f.k === "identity") return T("report.f.identity", { value: N.label(f.value) });
    if (f.k === "data") return T("report.f.data", { value: N.label(f.value) });
    if (f.k === "months" || f.k === "period") return null;
    if (f.k === "total_usd") return T("report.f.total", { value: money(f.value) });
    return f.k + ": " + f.value;
  }

  function findingLine(f) {
    if (f.k === "avg_month") return T("report.fd.avg", { value: money(f.value) });
    if (f.k === "peak_month") return T("report.fd.peak", { month: f.value, value: money(f.usd) });
    if (f.k === "yoy") return T("report.fd.yoy", { value: (f.value > 0 ? "+" : "") + f.value });
    if (f.k === "top_partner") return T("report.fd.partner", { label: f.value, share: f.share });
    if (f.k === "partner_count") return T("report.fd.partners", { n: f.value });
    if (f.k === "top_product") return T("report.fd.product", { label: f.value, share: f.share });
    return f.k + ": " + f.value;
  }

  function hypothesisLine(h) {
    if (h.k === "trend") return T("report.h.trend", { value: h.value });
    if (h.k === "concentration") return T("report.h.concentration", { value: h.value, country: h.country || "" });
    if (h.k === "buyer") return T("report.h.buyer", { value: h.value });
    if (h.k === "buyer_share") return T("report.h.buyer_share", { value: h.value });
    if (h.k === "window") return T("report.h.window", { value: h.value });
    return h.value != null ? String(h.value) : "";
  }

  function recLine(x) {
    if (x.k === "expand") return T("report.r.expand", { country: x.country || "" });
    if (x.k === "diversify") return T("report.r.diversify");
    if (x.k === "evidence") return T("report.r.evidence");
    if (x.k === "verify") return T("report.r.verify");
    return x.k;
  }

  function gapLine(g) {
    const map = { no_bl: "report.g.nobl", synthetic: "report.g.synthetic",
      identity_unverified: "report.g.identity", identity: "report.g.identity",
      none: "report.g.none", short: "report.g.short" };
    const key = map[g.k];
    if (!key) return g.k + (g.value ? " · " + g.value : "");
    return T(key, { value: g.value });
  }

  function bullet(list, fn) {
    if (!list || !list.length) return `<div class="sub">—</div>`;
    const items = list.map(fn).filter(Boolean);
    if (!items.length) return `<div class="sub">—</div>`;
    return `<ul>${items.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
  }


  /* ---------------- opportunities ---------------- */

  async function renderOpportunities(view, uid) {
    view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    if (!state._lastDash) { try { state._lastDash = await get("/dashboard"); } catch (e) { /* picker falls back */ } }
    let d;
    try { d = await get("/entities/" + encodeURIComponent(uid) + "/opportunities"); } catch (err) {
      view.innerHTML = `<div class="card"><div class="empty">${esc(String(err.message || err))}</div></div>`;
      return;
    }
    try {
    const e = d.entity || {};
    const cov = d.coverage || {};
    const opts = d.opportunities || [];
    const MONEY = new Set(["value", "total", "prev", "last", "usd"]);
    function fmtVars(ps) {
      const out = {};
      Object.keys(ps || {}).forEach((k) => {
        const v = ps[k];
        out[k] = (MONEY.has(k) && typeof v === "number") ? money(v)
          : (k === "pct" && typeof v === "number") ? String(v)
          : k === "share" && typeof v === "number" ? String(v) : v;
      });
      return out;
    }
    function tr(pair) { return T(pair[0], fmtVars(pair[1])); }

    const card = (o) => `
      <div class="opp-item" data-id="${esc(o.id)}">
        <div class="top"><span class="tag ${o.type === "market_expansion" ? "findings" : o.type === "buyer_opportunity" ? "facts" : "hypo"}">${esc(T("opp.type." + o.type))}</span>
          ${o.market ? `<b>${esc(o.market)}</b>` : ""}
          ${o.confidence ? `<span class="conf ${esc(o.confidence.level)}">${esc(T("conf." + o.confidence.level))}</span>` : ""}</div>
        <div class="nm">${esc(tr(o.finding))}</div>
      </div>`;

    view.innerHTML = `
      <div class="page-head">
        <div><h1>${esc(T("opp.title"))}</h1><p class="sub">${esc(T("opp.sub"))}</p></div>
        <div class="actions">
          <select id="opp-pick" class="btn ghost"></select>
          <button class="btn ghost" id="opp-back">${esc(T("common.back"))}</button>
        </div>
      </div>
      <div class="card opp-head">
        <div style="flex:1">
          <div class="nm">${esc(e.name || uid)}</div>
          <div class="meta">${esc(e.country_code || "")} · ${esc(e.industry || "")} · ${esc(e.province || "")}
            · ${esc(T("opp.coverage", { m: cov.months_with_data || cov.months || 0, a: cov.first_month || "—", b: cov.last_month || "—" }))}</div>
        </div>
        <div class="meta" style="text-align:right">
          <span class="badge warn dot">${esc(N.label(e.data_status))}</span>
          <div style="margin-top:6px">${esc(T("opp.as_of", { m: d.as_of || "—" }))}</div>
        </div>
      </div>
      ${d.insufficient ? `<div class="card"><div class="empty" style="text-align:left">
        <b>${esc(T("opp.insufficient"))}</b><div class="note" style="margin-top:8px">${esc(T("opp.insufficient.sub"))}</div></div></div>`
      : `<div class="opp-wrap">
          <div class="opp-list">${opts.map(card).join("") || `<div class="empty">${esc(T("opp.none"))}</div>`}</div>
          <div class="card opp-detail" id="opp-detail"><div class="empty">${esc(T("opp.select"))}</div></div>
        </div>`}`;

    $("#opp-back").addEventListener("click", () => { location.hash = "#/entity/" + uid; });

    const pick = $("#opp-pick");
    if (pick) {
      const core = ((state._lastDash || {}).featured || []).filter((f) => /^CORE/.test(f.entity_id || ""));
      const rows = core.length ? core.map((f) => [f.uid, (f.entity_id || "") + " · " + (f.english_name || f.name || "")])
        : ["01", "02", "03", "04", "05", "06", "07", "08"].map((n) => ["vn-core-" + n, "CORE" + n]);
      pick.innerHTML = rows.map(([id, nm]) => `<option value="${esc(id)}" ${id === uid ? "selected" : ""}>${esc(nm)}</option>`).join("");
      pick.addEventListener("change", () => { location.hash = "#/opportunities/" + pick.value; });
    }


    const show = (o) => {
      const ev = o.evidence.map((p) => N.text(tr(p))).filter(Boolean).map((t) => `<li>${esc(t)}</li>`).join("");
      const gaps = o.gaps.map((p) => N.text(tr(p))).filter(Boolean).map((t) => `<li>${esc(t)}</li>`).join("");
      $("#opp-detail").innerHTML = `
        <div class="opp-dhead">
          <span class="tag ${o.type === "market_expansion" ? "findings" : o.type === "buyer_opportunity" ? "facts" : "hypo"}">${esc(T("opp.type." + o.type))}</span>
          ${o.market ? `<b>${esc(o.market)}</b>` : ""}
          <span class="badge mut">${esc(T("opp.scope"))}</span>
          ${o.confidence ? `<span class="conf ${esc(o.confidence.level)}">${esc(T("opp.confidence"))} · ${esc(T("conf." + o.confidence.level))}</span>` : ""}
        </div>
        <div class="layers">
          <section><h4><span class="tag facts">${esc(T("opp.layer.evidence"))}</span></h4><ul>${ev}</ul></section>
          <section><h4><span class="tag findings">${esc(T("opp.layer.finding"))}</span></h4>
            <p>${esc(tr(o.finding))}</p></section>
          <section><h4><span class="tag hypo">${esc(T("opp.layer.hypothesis"))}</span></h4>
            <p>${esc(tr(o.hypothesis))}</p></section>
          <section><h4><span class="tag action">${esc(T("opp.layer.action"))}</span></h4>
            <p>${esc(tr(o.action))}</p></section>
          <section><h4><span class="tag gaps">${esc(T("opp.layer.gaps"))}</span></h4><ul>${gaps}</ul></section>
        </div>`;
    };
    $$(".opp-item", view).forEach((node) => node.addEventListener("click", () => {
      $$(".opp-item", view).forEach((n) => n.classList.remove("on"));
      node.classList.add("on");
      const o = opts.find((x) => x.id === node.getAttribute("data-id"));
      if (o) show(o);
    }));
    if (opts.length) { $$(".opp-item", view)[0].classList.add("on"); show(opts[0]); }
    } catch (err) {
      view.innerHTML = `<div class="card"><div class="empty">${esc(String(err && err.message || err))}</div></div>`;
    }
  }

  async function renderReport(view, uid) {
    view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    let r;
    try { r = await get("/entities/" + encodeURIComponent(uid) + "/report"); } catch (err) {
      view.innerHTML = `<div class="card"><div class="empty">${esc(String(err.message || err))}</div></div>`;
      return;
    }
    let adv = null;
    try { adv = await get("/entities/" + encodeURIComponent(uid) + "/advisor?task=executive_brief"); }
    catch (err) { adv = null; }
    const name = r.name || uid;
    view.innerHTML = `
      <div class="page-head">
        <div><h1>${esc(T("report.title"))}</h1></div>
        <div class="actions">
          <button class="btn ghost" id="rep-back">${esc(T("common.back"))}</button>
          <button class="btn ghost" id="rep-print">${esc(T("common.print"))}</button>
        </div>
      </div>
      <div class="report">
        <div class="card report-head">
          <div style="flex:1">
            <h2 style="font-size:18px">${esc(name)}</h2>
            <div class="meta">${esc(r.country_code || "")} · ${esc(r.industry || "")} · ${esc(r.province || "")} ·
              ${esc(T("report.generated"))} ${new Date().toISOString().slice(0, 10)}</div>
            <div class="meta"><span class="badge warn dot">${esc(N.label(r.data_status))}</span>
              &nbsp;<span class="badge mut">${esc(T("report.f.identity", { value: N.label(r.identity_status) }))}</span></div>
          </div>
          </div>

        <section class="card">
          <h2><span class="tag facts">${esc(T("report.facts"))}</span></h2>
          ${bullet((r.facts || []).filter((f) => ["identity", "data", "total_usd"].includes(f.k)),
            (f) => factLine(f, r))}
          <div class="note">${esc(T("report.f.period", {
            a: (r.period || [])[0] || "—", b: (r.period || [])[1] || "—",
            m: ((r.facts || []).find((f) => f.k === "months") || {}).value || 0 }))}</div>
        </section>

        <section class="card">
          <h2><span class="tag findings">${esc(T("report.findings"))}</span></h2>
          ${bullet(r.findings, findingLine)}
          <div class="evidence">
            ${(r.products || []).slice(0, 3).map((p) => `<span class="chip">${esc(label(p))} <b>${esc(pct(p.share_pct))}</b></span>`).join("")}
            ${(r.partners || []).slice(0, 3).map((p) => {
              const share = p.share_pct != null ? p.share_pct : (p.share != null ? p.share : null);
              return `<span class="chip">${esc(label(p))}${share != null ? ` <b>${esc(pct(share))}</b>` : ` <b>${esc(money(p.usd))}</b>`}</span>`;
            }).join("")}
          </div>
        </section>

        <section class="card">
          <h2><span class="tag hypo">${esc(T("report.hypotheses"))}</span></h2>
          ${bullet(Array.isArray(r.hypotheses) ? r.hypotheses : [r.hypotheses].filter(Boolean), hypothesisLine)}
        </section>

        <section class="card">
          <h2><span class="tag recs">${esc(T("report.recommendations"))}</span></h2>
          ${bullet(r.recommendations, recLine)}
        </section>

        <section class="card">
          <h2><span class="tag gaps">${esc(T("report.gaps"))}</span></h2>
          ${bullet(r.gaps, gapLine)}
          <div class="note">${esc(T("report.method"))} — ${esc(T("report.method.body"))}</div>
        </section>
        ${adv && Array.isArray(adv.sections) ? adv.sections.filter((x) => x.key === "risk").map((sec) => `
        <section class="card">
          <h2><span class="tag risk">${esc(T("adv.sec.risk"))}</span></h2>
          ${bullet(sec.lines.map((x) => N.text(x)).filter(Boolean), (x) => x)}
        </section>`).join("") : ""}
        ${adv && Array.isArray(adv.disclosures) ? `
        <section class="card">
          <h2><span class="tag">${esc(T("adv.disclosures"))}</span></h2>
          ${bullet(adv.disclosures.map((x) => N.text(x)).filter(Boolean), (x) => x)}
        </section>` : ""}
      </div>`;
    $("#rep-back").addEventListener("click", () => { location.hash = "#/entity/" + state.uid; });
    $("#rep-print").addEventListener("click", () => window.print());
  }

  /* ---------------- coverage ---------------- */

  async function roleLabel(role) {
    const map = { legal_rep: "off.role.legal", chair: "off.role.chair", gm: "off.role.gm", director: "off.role.director", supervisor: "off.role.supervisor", cfo: "off.role.cfo" };
    return map[role] ? T(map[role]) : role;
  }

  async function renderPerson(view, pid) {
    view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    let d;
    try { d = await get("/persons/" + encodeURIComponent(pid)); } catch (e) {
      view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.not_found"))}</div></div>`;
      return;
    }
    const p = d.person || {};
    const rows = (d.positions || []).map((x) => `<tr data-uid="${esc(x.uid)}"><td>${esc(x.entity_name)}</td><td><span class="badge">${esc(T("off.role." + x.role, {}) || x.role || "—")}</span></td><td>${esc(x.since || "")}</td><td>${x.until ? esc(x.until) : `<span class="badge">${esc(T("off.current"))}</span>`}</td></tr>`).join("");
    const holds = (d.holdings || []).map((x) => `<tr data-uid="${esc(x.uid)}"><td>${esc(x.entity_name)}</td><td class="r">${pct(x.share_pct)}</td><td>${esc(x.since || "")}</td></tr>`).join("");
    view.innerHTML = `
      <div class="card"><div class="card-head"><div><h3>${esc(p.name_zh || p.name_en)}</h3><div class="sub">${esc(p.name_en || "")} · ${esc(p.country_code || "")} · ${esc(p.birth_year || "")}</div></div>
        <a class="link" href="#/companies">${esc(T("common.back"))}</a></div>
        <div style="padding:10px 18px 16px"><dl class="kv"><dt>${esc(T("person.bio"))}</dt><dd>${esc((d.extension && (d.extension.summary_zh || d.extension.summary_en)) || p.bio || "—")}</dd>
          ${d.extension && d.extension.education ? `<dt>${esc(T("person.education"))}</dt><dd>${esc(d.extension.education)}</dd>` : ""}
          ${d.extension && d.extension.birth_place ? `<dt>${esc(T("person.birth_place"))}</dt><dd>${esc(d.extension.birth_place)}</dd>` : ""}
          ${d.extension && d.extension.nationality ? `<dt>${esc(T("person.nationality"))}</dt><dd>${esc(d.extension.nationality)}</dd>` : ""}
          ${d.extension && d.extension.id_masked ? `<dt>${esc(T("person.id"))}</dt><dd>${esc(d.extension.id_masked)}</dd>` : ""}
          ${d.extension && d.extension.risk_note ? `<dt>${esc(T("person.risk"))}</dt><dd><span class="badge warn">${esc(d.extension.risk_note)}</span></dd>` : ""}
          <dt>ID</dt><dd>${esc(p.person_uid)}</dd></dl>
          ${(d.extension && d.extension.career && d.extension.career.length) ? `<div style="margin-top:12px"><div class="sub" style="margin-bottom:6px">${esc(T("person.career"))}</div><ul style="margin:0;padding-left:16px">${d.extension.career.map((c) => `<li>${esc((c.from || "") + "–" + (c.to || ""))} · ${esc(c.org || "")} · ${esc(c.role || "")}</li>`).join("")}</ul></div>` : ""}
        </div></div>
      <div class="card" style="margin-top:14px"><div class="card-head"><div><h3>${esc(T("person.positions"))} · ${(d.positions || []).length}</h3></div></div>
        <table class="tbl"><thead><tr><th>${esc(T("companies.company"))}</th><th>${esc(T("off.role"))}</th><th>${esc(T("off.since"))}</th><th>${esc(T("off.until"))}</th></tr></thead><tbody>${rows || `<tr><td colspan="4"><div class="empty">—</div></td></tr>`}</tbody></table></div>
      <div class="card" style="margin-top:14px"><div class="card-head"><div><h3>${esc(T("person.holdings"))} · ${(d.holdings || []).length}</h3></div></div>
        <table class="tbl"><thead><tr><th>${esc(T("companies.company"))}</th><th class="r">${esc(T("sh.pct"))}</th><th>${esc(T("sh.since"))}</th></tr></thead><tbody>${holds || `<tr><td colspan="3"><div class="empty">—</div></td></tr>`}</tbody></table></div>`;
    view.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
  }

function relLabel(r) {
    const map = { parent: "grp.parent", subsidiary: "grp.subsidiary", affiliate: "grp.affiliate" };
    return map[r] ? T(map[r]) : r;
  }

  async function renderGroup(view, gid) {
    view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    let d;
    try { d = await get("/groups/" + encodeURIComponent(gid)); } catch (e) {
      view.innerHTML = `<div class="card"><div class="empty">${esc(T("common.not_found"))}</div></div>`;
      return;
    }
    const g = d.group || {};
    const rows = (d.members || []).map((m) => `<tr data-uid="${esc(m.member_uid)}"><td class="name">${esc(m.entity_name)}<span class="sub">${esc(m.display_name_en || "")}</span></td><td>${esc(m.country_code || "")}</td><td>${esc(state.lang === "en" ? (m.industry_en || m.industry || "") : (m.industry || ""))}</td><td>${esc(relLabel(m.relation))}</td><td class="r">${pct(m.share_pct)}</td><td class="r">${money(m.trade_usd)}</td><td class="r">${m.risk_events ? `<span class="badge warn">${m.risk_events}</span>` : "—"}</td></tr>`).join("");
    view.innerHTML = `
      <div class="card"><div class="card-head"><div><h3>${esc(g.group_name)}</h3><div class="sub">${esc(T("grp.sub", { n: g.member_count || 0, cap: money(g.total_capital_usd) }))}</div></div>
        <a class="link" href="#/companies">${esc(T("common.back"))}</a></div>
        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:12px">
          ${[[T("grp.kpi.members"), g.member_count || 0], [T("grp.kpi.trade"), money(g.total_trade_usd)], [T("grp.kpi.risk"), g.risk_events || 0], [T("grp.kpi.countries"), (g.countries || []).length]]
            .map(([k, v]) => `<div style="background:#fff;border:1px solid #E3EAF0;border-radius:10px;padding:12px 14px"><div style="font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:#6B7C8C">${esc(k)}</div><div style="font-size:22px;font-weight:700;color:#102A43;margin-top:4px">${esc(String(v))}</div></div>`).join("")}
        </div></div>
      <div class="card" style="margin-top:14px"><div class="card-head"><div><h3>${esc(T("grp.members"))} · ${(d.members || []).length}</h3></div></div>
        <table class="tbl"><thead><tr><th>${esc(T("companies.company"))}</th><th>${esc(T("companies.country"))}</th><th>${esc(T("companies.industry"))}</th><th>${esc(T("grp.relation"))}</th><th class="r">${esc(T("sh.pct"))}</th><th class="r">${esc(T("grp.trade_col"))}</th><th class="r">${esc(T("grp.risk_col"))}</th></tr></thead><tbody>${rows || `<tr><td colspan="7"><div class="empty">—</div></td></tr>`}</tbody></table></div>`;
    view.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
  }

  async function renderCoverage(view) {
    let d = null;
    try { d = await get("/intelligence/countries"); } catch (e) { d = null; }
    if (!d) { view.innerHTML = `<div class="card"><div class="empty">${esc(T("ov3.error"))}</div></div>`; return; }
    const lang = state.lang || "zh";
    const total = d.items.reduce((a, r) => a + r.entities, 0);
    view.innerHTML = `
      <div class="page-head"><div><h1>${esc(T("cov.title"))}</h1><p>${esc(T("cov.sub"))}</p></div>
        <a class="btn" href="#/">${esc(T("nav.dashboard"))}</a></div>
      <div class="card">
        <div class="card-head"><div><h3>${esc(T("cov.title"))}</h3><p>${esc(T("cov.hint"))}</p></div></div>
        <table><thead><tr>
          <th>${esc(T("cov.col.country"))}</th><th class="num">${esc(T("cov.col.entities"))}</th>
          <th class="num">${esc(T("cov.col.people"))}</th><th class="num">${esc(T("cov.col.relations"))}</th>
          <th class="num">${esc(T("cov.col.events"))}</th><th class="num">${esc(T("cov.col.ip"))}</th>
          <th class="num">${esc(T("cov.col.licences"))}</th><th class="num">${esc(T("cov.col.trade"))}</th>
          <th>${esc(T("cov.status"))}</th>
        </tr></thead><tbody>
          ${d.items.map((r) => `<tr class="covrow" data-code="${esc(r.code)}">
            <td><div class="name">${esc(ovLabel(r.label, lang))}</div><div class="sub">${esc(r.code)}</div></td>
            <td class="num">${esc(num(r.entities))}</td><td class="num">${esc(num(r.people))}</td>
            <td class="num">${esc(num(r.relations))}</td><td class="num">${esc(num(r.events))}</td>
            <td class="num">${esc(num(r.ip))}</td><td class="num">${esc(num(r.licences))}</td>
            <td class="num">${esc(num(r.trade_records))}</td>
            <td><span class="badge warn dot">${esc(T("cov.synthetic"))}</span></td>
          </tr>`).join("")}
        </tbody></table>
        <div class="sub" style="padding-top:10px">${esc(num(total))} ${esc(T("common.company"))}</div>
      </div>`;
    $$(".covrow").forEach((tr) => tr.addEventListener("click", () => {
      location.hash = "#/enterprises?country=" + encodeURIComponent(tr.getAttribute("data-code"));
    }));
  }

  /* ---------------- GTI 6.1 cross-enterprise pages ---------------- */

  function statusLabel(v) {
  if (!v) return "—";
  const key = "ev.status." + v;
  const t = T(key);
  return t && t !== key ? t : v;
}

function usd(v) { return v == null ? "—" : "$" + Math.round(v).toLocaleString("en-US"); }
  function miniBars(series, key, color) {
    const vals = series.map((r) => Number(r[key] || 0));
    const max = Math.max(1, ...vals);
    const w = 100 / Math.max(1, series.length);
    return `<svg viewBox="0 0 100 34" preserveAspectRatio="none" style="width:100%;height:120px">
      ${series.map((r, i) => {
        const h = (Number(r[key] || 0) / max) * 30;
        return `<rect x="${(i * w).toFixed(2)}" y="${(31 - h).toFixed(2)}" width="${(w * 0.66).toFixed(2)}" height="${h.toFixed(2)}" fill="${color}"></rect>`;
      }).join("")}
    </svg>`;
  }
  function simpleTable(head, rows, emptyText) {
    return `<table class="tbl"><thead><tr>${head.map((h, i) => `<th class="${i > 0 ? "r" : ""}">${esc(h)}</th>`).join("")}</tr></thead>
      <tbody>${rows.length ? rows.join("") : `<tr><td colspan="${head.length}"><div class="empty">${esc(emptyText || "—")}</div></td></tr>`}</tbody></table>`;
  }

  async function renderPeople(view) {
    const PAGE = 25;
    let offset = 0, q = "", total = 0;
    view.innerHTML = `<div class="page-head"><div><h1>${esc(T("people.title"))}</h1><p>${esc(T("people.sub"))}</p></div></div>
      <div class="card"><div class="toolbar"><input id="pq" placeholder="${esc(T("people.ph"))}"><button id="pgo" class="btn">${esc(T("common.search"))}</button>
      <span class="mut" id="pcount"></span></div><div id="ptbl"></div></div>`;
    async function load() {
      const d = await get("/persons?q=" + encodeURIComponent(q) + "&limit=" + PAGE + "&offset=" + offset);
      total = d.total;
      $("#pcount").textContent = T("common.n_results", { n: total });
      const rows = d.items.map((r) => `<tr data-uid="${esc(r.person_uid)}" class="rowlink">
        <td><b>${esc(r.name)}</b><div class="sub">${esc(r.name_en || "")}</div></td>
        <td class="r">${r.companies || 0}</td><td>${esc(r.top_company || "—")}</td>
        <td>${esc(r.country || "")}${r.province ? " · " + esc(r.province) : ""}</td>
        <td class="r">${r.birth_year || "—"}</td></tr>`).join("");
      $("#ptbl").innerHTML = simpleTable([T("people.name"), T("people.companies"), T("people.top"), T("people.country"), T("people.born")], [rows], T("common.empty"));
      $("#ptbl").querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/person/" + tr.dataset.uid; }));
    }
    $("#pgo").addEventListener("click", () => { q = $("#pq").value.trim(); offset = 0; load(); });
    $("#pq").addEventListener("keydown", (e) => { if (e.key === "Enter") { q = $("#pq").value.trim(); offset = 0; load(); } });
    await load();
  }

  async function renderGroups(view) {
    view.innerHTML = `<div class="page-head"><div><h1>${esc(T("groups.title"))}</h1><p>${esc(T("groups.sub"))}</p></div></div>
      <div class="card"><div class="toolbar"><input id="gq" placeholder="${esc(T("groups.ph"))}"><button id="ggo" class="btn">${esc(T("common.search"))}</button></div><div id="gtbl"></div></div>`;
    async function load() {
      const q = ($("#gq") && $("#gq").value.trim()) || "";
      const d = await get("/groups?q=" + encodeURIComponent(q) + "&limit=50");
      const rows = d.items.map((g) => `<tr data-gid="${esc(g.group_id)}" class="rowlink">
        <td><b>${esc(g.name)}</b><div class="sub">${esc(g.core_company || "")}</div></td>
        <td class="r">${g.members}</td><td class="r">${g.subsidiaries || 0}</td>
        <td class="r">${g.countries}</td><td class="r">${g.industries}</td></tr>`).join("");
      $("#gtbl").innerHTML = simpleTable([T("groups.name"), T("groups.members"), T("groups.subs"), T("groups.countries"), T("groups.industries")], [rows], T("common.empty"));
      $("#gtbl").querySelectorAll("tr[data-gid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/group/" + tr.dataset.gid; }));
    }
    $("#ggo").addEventListener("click", load);
    $("#gq").addEventListener("keydown", (e) => { if (e.key === "Enter") load(); });
    await load();
  }

  async function renderTrade(view, sub) {
    sub = sub || "overview";
    const head = `<div class="page-head"><div><h1>${esc(T("trade.title"))}</h1><p>${esc(T("trade.sub"))}</p></div></div>`;
    const tabs = ["overview", "records", "products", "partners", "buyers", "markets", "trends"];
    view.innerHTML = head + nav + `<div id="trade-body"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    const body = $("#trade-body");

    if (sub === "overview") {
      const d = await get("/trade/overview");
      body.innerHTML = `<div class="kpis">
        ${[["trade.kpi.value", usd(d.totals.value)], ["trade.kpi.records", num(d.totals.records)], ["trade.kpi.companies", num(d.totals.companies)], ["trade.kpi.products", num(d.totals.products)]]
          .map(([k, v]) => `<div class="card kpi"><div class="k">${esc(T(k))}</div><div class="v">${esc(v)}</div></div>`).join("")}
        </div>
        <div class="grid-2" style="margin-top:14px">
          <div class="card"><div class="card-head"><div><h3>${esc(T("trade.trends"))}</h3><div class="sub">${esc(T("trade.monthly"))}</div></div></div><div style="padding:12px 16px">${miniBars(d.monthly, "export_usd", "#0f7f8a")}</div></div>
          <div class="card"><div class="card-head"><div><h3>${esc(T("trade.partners"))}</h3></div></div>
            ${simpleTable([T("trade.market"), T("trade.value")], d.countries.map((c) => `<tr><td>${esc(c.code)}</td><td class="r">${usd(c.usd)}</td></tr>`), "—")}</div>
        </div>`;
      return;
    }
    if (sub === "records") {
      const d = await get("/trade/records?limit=60");
      body.innerHTML = `<div class="card">${simpleTable([T("trade.date"), T("trade.company"), T("trade.direction"), T("trade.partner"), T("trade.hs"), T("trade.value")],
        d.items.map((r) => `<tr data-uid="${esc(r.entity_uid)}" class="rowlink"><td>${esc(r.month)}</td><td>${esc(r.entity_name)}</td>
          <td>${esc(T("trade.dir." + (String(r.direction).toLowerCase().startsWith("e") ? "export" : "import")))}</td>
          <td>${esc(r.partner_country || "")}</td><td>${esc(r.hs_code || "")}</td><td class="r">${usd(r.amount_usd)}</td></tr>`), "—")}
        <div class="note">${esc(T("trade.showing", { n: d.items.length, total: d.total }))}</div></div>`;
      body.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
      return;
    }
    if (sub === "products") {
      const d = await get("/trade/products?limit=30");
      body.innerHTML = `<div class="card">${simpleTable([T("trade.hs"), T("trade.chapter"), T("trade.companies"), T("trade.records"), T("trade.value")],
        d.items.map((r) => `<tr><td>${esc(r.hs_code)}</td><td>${esc(r.chapter)}</td><td class="r">${r.companies}</td><td class="r">${r.records}</td><td class="r">${usd(r.usd)}</td></tr>`), "—")}</div>`;
      return;
    }
    if (sub === "partners") {
      const d = await get("/trade/partners?limit=30");
      body.innerHTML = `<div class="card">${simpleTable([T("trade.partner"), T("trade.records"), T("trade.companies"), T("trade.export"), T("trade.import")],
        d.items.map((r) => `<tr><td>${esc(r.code)}</td><td class="r">${r.records}</td><td class="r">${r.companies}</td><td class="r">${usd(r.export_usd)}</td><td class="r">${usd(r.import_usd)}</td></tr>`), "—")}</div>`;
      return;
    }
    if (sub === "buyers") {
      const [b, s] = await Promise.all([get("/trade/buyers?limit=25"), get("/trade/suppliers?limit=25")]);
      body.innerHTML = `<div class="grid-2">
        <div class="card"><div class="card-head"><div><h3>${esc(T("trade.top_buyers"))}</h3></div></div>
          ${simpleTable([T("trade.name"), T("trade.country"), T("trade.value")], b.items.map((r) => `<tr><td>${esc(r.name)}</td><td>${esc(r.country_code || "")}</td><td class="r">${usd(r.usd)}</td></tr>`), "—")}</div>
        <div class="card"><div class="card-head"><div><h3>${esc(T("trade.top_suppliers"))}</h3></div></div>
          ${simpleTable([T("trade.supplier"), T("trade.country"), T("trade.value")], s.items.map((r) => `<tr><td>${esc(r.supplier_uid || "—")}</td><td>${esc(r.supplier_country || "")}</td><td class="r">${usd(r.usd)}</td></tr>`), "—")}</div>
      </div>`;
      return;
    }
    if (sub === "markets") {
      const d = await get("/trade/markets?limit=30");
      body.innerHTML = `<div class="card">${simpleTable([T("trade.market"), T("trade.exporters"), T("trade.records"), T("trade.value")],
        d.items.map((r) => `<tr><td>${esc(r.code)}</td><td class="r">${r.exporters}</td><td class="r">${r.records}</td><td class="r">${usd(r.usd)}</td></tr>`), "—")}</div>`;
      return;
    }
    const d = await get("/trade/trends");
    body.innerHTML = `<div class="card"><div class="card-head"><div><h3>${esc(T("trade.trends"))}</h3><div class="sub">${esc(T("trade.monthly"))}</div></div></div>
      <div style="padding:14px 18px">${miniBars(d.items, "export_usd", "#0f7f8a")}</div>
      ${simpleTable([T("trade.date"), T("trade.export"), T("trade.import"), T("trade.records")],
        d.items.slice(-12).reverse().map((r) => `<tr><td>${esc(r.month)}</td><td class="r">${usd(r.export_usd)}</td><td class="r">${usd(r.import_usd)}</td><td class="r">${r.records}</td></tr>`), "—")}</div>`;
  }

  async function renderRisk(view, sub) {
    sub = sub || "overview";
    const tabs = ["overview", "legal", "regulatory", "business", "relation"];
    const head = `<div class="page-head"><div><h1>${esc(T("risk.title"))}</h1><p>${esc(T("risk.sub"))}</p></div></div>`;
    view.innerHTML = head + `<div id="risk-body"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    const body = $("#risk-body");

    if (sub === "overview") {
      const d = await get("/risk/overview");
      body.innerHTML = `<div class="kpis">
        ${[["risk.kpi.events", d.totals.events], ["risk.kpi.legal", d.totals.legal], ["risk.kpi.penalties", d.totals.penalties], ["risk.kpi.ip", d.totals.ip]]
          .map(([k, v]) => `<div class="card kpi"><div class="k">${esc(T(k))}</div><div class="v">${num(v)}</div></div>`).join("")}</div>
        <div class="grid-2" style="margin-top:14px">
          <div class="card"><div class="card-head"><div><h3>${esc(T("risk.top"))}</h3></div></div>
            ${simpleTable([T("risk.company"), T("risk.events")], d.top_companies.map((r) => `<tr data-uid="${esc(r.uid)}" class="rowlink"><td>${esc(r.entity_name)}</td><td class="r">${r.events}</td></tr>`), "—")}</div>
          <div class="card"><div class="card-head"><div><h3>${esc(T("risk.recent"))}</h3></div></div>
            ${simpleTable([T("risk.date"), T("risk.type"), T("risk.company")], d.recent.map((r) => `<tr data-uid="${esc(r.entity_uid)}" class="rowlink"><td>${esc(r.event_date)}</td><td>${esc(T("ev.type." + r.event_type) || r.event_type)}</td><td>${esc(r.entity_name || "")}</td></tr>`), "—")}</div>
        </div><div class="note">${esc(N.text(d.disclaimer))}</div>`;
      body.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
      return;
    }
    if (sub === "relation") {
      const d = await get("/risk/relationships?limit=20");
      body.innerHTML = `<div class="card">${simpleTable([T("groups.name"), T("groups.members"), T("risk.events")],
        d.items.map((r) => `<tr data-gid="${esc(r.group_id)}" class="rowlink"><td>${esc(r.group_name)}</td><td class="r">${r.members}</td><td class="r">${r.events}</td></tr>`), "—")}<div class="note">${esc(N.text(d.note))}</div></div>`;
      body.querySelectorAll("tr[data-gid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/group/" + tr.dataset.gid; }));
      return;
    }
    if (sub === "regulatory") {
      const [ev, pen] = await Promise.all([get("/risk/events?category=regulatory&limit=30"), get("/risk/penalties?limit=20")]);
      body.innerHTML = `<div class="card"><div class="card-head"><div><h3>${esc(T("risk.penalties"))}</h3></div></div>
        ${simpleTable([T("risk.date"), T("risk.company"), T("risk.reason"), T("risk.amount")], pen.items.map((r) => `<tr data-uid="${esc(r.entity_uid)}" class="rowlink"><td>${esc(r.decided_at)}</td><td>${esc(r.entity_name || "")}</td><td>${esc(r.reason || "")}</td><td class="r">${usd(r.amount_usd)}</td></tr>`), "—")}</div>
        <div class="card" style="margin-top:14px"><div class="card-head"><div><h3>${esc(T("risk.reg_events"))}</h3></div></div>
        ${simpleTable([T("risk.date"), T("risk.type"), T("risk.company")], ev.items.map((r) => `<tr data-uid="${esc(r.entity_uid)}" class="rowlink"><td>${esc(r.event_date)}</td><td>${esc(T("ev.type." + r.event_type) || r.event_type)}</td><td>${esc(r.entity_name || "")}</td></tr>`), "—")}</div>`;
      body.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
      return;
    }
    if (sub === "legal") {
      const [c, ev] = await Promise.all([get("/risk/legal-cases?limit=25"), get("/risk/events?category=legal&limit=25")]);
      body.innerHTML = `<div class="card"><div class="card-head"><div><h3>${esc(T("risk.cases"))}</h3></div></div>
        ${simpleTable([T("risk.date"), T("risk.company"), T("risk.cause"), T("risk.amount"), T("risk.status")], c.items.map((r) => `<tr data-uid="${esc(r.entity_uid)}" class="rowlink"><td>${esc(r.filed_at)}</td><td>${esc(r.entity_name || "")}</td><td>${esc(r.cause || "")}</td><td class="r">${usd(r.amount_usd)}</td><td>${esc(statusLabel(r.status))}</td></tr>`), "—")}</div>
        <div class="card" style="margin-top:14px"><div class="card-head"><div><h3>${esc(T("risk.legal_events"))}</h3></div></div>
        ${simpleTable([T("risk.date"), T("risk.type"), T("risk.company")], ev.items.map((r) => `<tr data-uid="${esc(r.entity_uid)}" class="rowlink"><td>${esc(r.event_date)}</td><td>${esc(T("ev.type." + r.event_type) || r.event_type)}</td><td>${esc(r.entity_name || "")}</td></tr>`), "—")}</div>`;
      body.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
      return;
    }
    const d = await get("/risk/events?category=business&limit=40");
    body.innerHTML = `<div class="card">${simpleTable([T("risk.date"), T("risk.type"), T("risk.company"), T("risk.severity")],
      d.items.map((r) => `<tr data-uid="${esc(r.entity_uid)}" class="rowlink"><td>${esc(r.event_date)}</td><td>${esc(T("ev.type." + r.event_type) || r.event_type)}</td><td>${esc(r.entity_name || "")}</td><td class="r">${esc(String(r.severity || ""))}</td></tr>`), "—")}</div>`;
    body.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
  }

  async function renderMonitor(view, sub) {
    sub = sub || "watchlist";
    if (sub === "watchlist") return renderWatchlist(view);
    const tabs = ["watchlist", "updates", "alerts", "changes"];
    const head = `<div class="page-head"><div><h1>${esc(T("monitor.title"))}</h1><p>${esc(T("monitor.sub"))}</p></div></div>`;
    view.innerHTML = head + `<div id="mon-body"><div class="empty">${esc(T("common.loading"))}</div></div>`;
    const body = $("#mon-body");
    const list = wlLoad();
    if (!list.length) { body.innerHTML = `<div class="card"><div class="empty">${esc(T("wl.empty"))}</div></div>`; return; }

    let rows = [];
    try {
      const uids = list.slice(0, 12).map((x) => x.uid).join(",");
      const d = await get("/risk/monitor/events?sub=" + encodeURIComponent(sub) + "&uids=" + encodeURIComponent(uids) + "&limit=60");
      rows = (d.items || []).map((e) => Object.assign({ company: e.entity_name, uid: e.entity_uid }, e));
    } catch (err) { rows = []; }
    body.innerHTML = `<div class="card"><div class="card-head"><div><h3>${esc(T("monitor." + sub))}</h3><div class="sub">${esc(T("monitor.demo_note"))}</div></div></div>
      ${simpleTable([T("risk.date"), T("risk.company"), T("risk.type"), T("risk.severity")],
        rows.slice(0, 60).map((r) => `<tr data-uid="${esc(r.uid)}" class="rowlink"><td>${esc(r.event_date)}</td><td>${esc(r.company)}</td><td>${esc(T("ev.type." + r.event_type) || r.event_type)}</td><td class="r">${esc(String(r.severity || ""))}</td></tr>`), T("common.empty"))}</div>`;
    body.querySelectorAll("tr[data-uid]").forEach((tr) => tr.addEventListener("click", () => { location.hash = "#/entity/" + tr.dataset.uid; }));
  }

  async function renderAdvisor(view) {
    view.innerHTML = `<div class="page-head"><div><h1>${esc(T("advisor.title"))}</h1><p>${esc(T("advisor.sub"))}</p></div></div>
      <div class="card"><div class="toolbar"><input id="aq" placeholder="${esc(T("advisor.ph"))}"><button id="ago" class="btn">${esc(T("common.search"))}</button></div>
      <div class="note">${esc(T("advisor.note"))}</div><div id="acards" class="grid-3" style="margin-top:10px"></div></div>`;
    const d = await get("/entities?limit=8&sort=trade");
    $("#acards").innerHTML = (d.items || []).map((e) => `<button class="card entity-card" data-uid="${esc(e.uid)}">
        <div class="k">${esc(e.country_code || "")} · ${esc(e.industry || "")}</div>
        <div class="nm">${esc(e.entity_name)}</div>
        <div class="sub">${esc(e.english_name || "")}</div>
        <div class="vals"><span>${esc(T("adv.out.export"))} <b>${usd(e.export_usd)}</b></span></div>
      </button>`).join("");
    $("#acards").querySelectorAll("[data-uid]").forEach((b) => b.addEventListener("click", () => { location.hash = "#/report/" + b.dataset.uid; }));
    $("#ago").addEventListener("click", async () => {
      const q = $("#aq").value.trim();
      if (!q) return;
      const r = await get("/search?q=" + encodeURIComponent(q) + "&limit=5");
      const hit = (r.items || []).find((x) => x.type === "entity");
      if (hit) location.hash = "#/report/" + (hit.uid || hit.entity_uid);
      else toast(T("common.empty"));
    });
  }

  /* ---------------- boot ---------------- */

  function boot() {
    applyStatic();
    renderLang();
    wireSearch();
    route();
    window.addEventListener("hashchange", () => route());
    window.addEventListener("popstate", () => {
      // Tab entries are pushed with {tab, entity}; restore them in place so a
      // back/forward inside one company never re-renders the whole profile.
      if (location.hash.indexOf("#/entity/") === 0 && window.__applyEntityTab && state.uid) {
        const parts = location.hash.split("/");
        const uid = parts[2] || "";
        const tab = (parts[3] || "overview").toLowerCase();
        if (uid === state.uid && ENTITY_TABS.indexOf(tab) >= 0) {
          window.__applyEntityTab(tab, false);
          return;
        }
      }
      route();
    });
  }

  boot();

  async function renderMarketIntel(uid) {
    const host = $("#market-intel");
    if (!host) return;
    if (!window.GTIViewer) {
      host.innerHTML = `<div class="card"><div class="empty">${esc(T("common.loading"))}</div></div>`;
      return;
    }
    await window.GTIViewer.render(host, uid, { T, esc, money, pct, num, get, label, state, Charts });
  }

})();
