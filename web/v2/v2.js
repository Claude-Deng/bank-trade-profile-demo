/* GTI V2 — Vietnam Business Intelligence (prototype)
 *
 * Single-file app, no build step: hash routes (#/ , #/entity/<uid> , #/coverage)
 * talk to the /v1 read model. Every figure on screen comes from the API; the
 * page never invents a number and always shows which tier and which data
 * status it came from.
 */
(function () {
  "use strict";

  const I18N = {
    vi: {
      "app.title": "Global Trade Intelligence",
      "app.sub": "Vietnam Business Intelligence",
      "app.demo": "Dữ liệu tổng hợp · chỉ để trình diễn",
      "foot.left": "GTI V2 · Phase 1.1 · dữ liệu tổng hợp, không phải số liệu thị trường thật",
      "foot.coverage": "Độ phủ dữ liệu",
      "home.title": "Tìm hiểu doanh nghiệp Việt Nam",
      "home.lead": "Tra cứu theo mã số thuế, tên tiếng Việt, tên không dấu, tên tiếng Anh hoặc tên viết tắt.",
      "search.placeholder": "MST, tên công ty, tên không dấu…",
      "search.btn": "Tra cứu",
      "search.hint": "Ví dụ: 0109998887 · Công ty TNHH Cà phê Phương Nam · cong ty ca phe phuong nam",
      "starter.one": "Kết quả cho biết mức khớp và trạng thái dữ liệu — không có nghĩa là đã xác thực danh tính.",
      "starter.two": "Mọi con số đều bấm được để xem nguồn và cách tính.",
      "starter.three": "Dữ liệu hiện là tổng hợp: dùng để trình diễn, không dùng để cấp tín dụng.",
      "country.label": "Quốc gia",
      "country.closed": "Quốc gia này chưa mở dữ liệu. Hiện chỉ Việt Nam và Trung Quốc có dữ liệu tổng hợp.",
      "results.count": "{n} kết quả",
      "results.tiers": "Mức khớp: {t}",
      "tbl.company": "Doanh nghiệp",
      "tbl.id": "MST / ID",
      "tbl.province": "Tỉnh / Thành",
      "tbl.industry": "Ngành",
      "tbl.match": "Mức khớp",
      "tbl.data": "Trạng thái dữ liệu",
      "tbl.buyer": "Người mua",
      "tbl.city": "Thành phố",
      "tbl.bl": "Vận đơn",
      "tbl.amount": "Giá trị (USD)",
      "tbl.first": "Lần đầu",
      "tbl.last": "Lần cuối",
      "tbl.blno": "Số vận đơn",
      "tbl.date": "Ngày",
      "tbl.hs": "HS",
      "tbl.product": "Mô tả",
      "tbl.weight": "Trọng lượng (kg)",
      "match.verified_exact": "Đã xác thực",
      "match.synthetic_exact_match": "Khớp số hiệu (tổng hợp)",
      "match.high_confidence": "Tin cậy cao",
      "match.possible_match": "Có thể khớp",
      "match.unverified": "Chưa xác thực",
      "data.synthetic": "Dữ liệu tổng hợp",
      "data.imported_unverified": "Nhập chưa xác thực",
      "data.source_verified": "Nguồn đã xác thực",
      "data.identity_verified": "Danh tính đã xác thực",
      "data.license_restricted": "Hạn chế sử dụng",
      "identity.verified": "Danh tính: đã xác thực",
      "identity.synthetic_match": "Danh tính: khớp số hiệu tổng hợp",
      "identity.unverified": "Danh tính: chưa xác thực",
      "identity.none": "Danh tính: không có mã",
      "empty.title": "Không tìm thấy doanh nghiệp",
      "empty.hint": "Thử mã số thuế hoặc tên không dấu.",
      "loading": "Đang tải…",
      "error": "Không tải được dữ liệu",
      "profile.overview": "Tổng quan doanh nghiệp",
      "profile.trade": "Hồ sơ thương mại",
      "profile.products": "Sản phẩm xuất khẩu",
      "profile.noTrade": "Chưa có dữ liệu thương mại",
      "ship.none": "Chưa có vận đơn cho doanh nghiệp này — không có nghĩa là không có hoạt động.",
      "profile.partners": "Đối tác thương mại",
      "profile.shipments": "Người mua & vận đơn",
      "profile.sources": "Nguồn dữ liệu",
      "profile.lanes": "Tuyến vận chuyển",
      "profile.docs": "Vận đơn gần đây",
      "kpi.export": "Xuất khẩu · 12 tháng",
      "kpi.import": "Nhập khẩu · 12 tháng",
      "kpi.total": "Tổng kim ngạch",
      "kpi.months": "Tháng có dữ liệu",
      "kpi.period": "Giai đoạn",
      "kpi.ids": "Mã định danh",
      "kpi.sources": "Nguồn",
      "detail.province": "Tỉnh/Thành",
      "detail.industry": "Ngành",
      "detail.est": "Thành lập",
      "detail.status": "Tình trạng",
      "detail.buyers": "Người mua",
      "detail.lanes_n": "Tuyến",
      "detail.bls": "Vận đơn",
      "detail.missing": "Thiếu giá trị",
      "cov.title": "Độ phủ dữ liệu",
      "cov.lead": "Quốc gia được cấu hình không có nghĩa là đã có dữ liệu thật.",
      "cov.entities": "Doanh nghiệp",
      "cov.with_trade": "Có hồ sơ thương mại",
      "cov.records": "Bản ghi thương mại",
      "cov.bls": "Vận đơn",
      "cov.period": "Giai đoạn",
      "cov.enabled": "Đã cấu hình",
      "cov.not_enabled": "Chưa cấu hình",
      "cov.no_data": "Chưa có dữ liệu",
      "cov.tiers": "Phân loại danh tính",
      "back": "← Quay lại tìm kiếm",
      "unit.records": "bản ghi",
      "source.used": "dùng cho"
    },
    en: {
      "app.title": "Global Trade Intelligence",
      "app.sub": "Vietnam Business Intelligence",
      "app.demo": "Synthetic demo data · not market data",
      "foot.left": "GTI V2 · Phase 1.1 · synthetic data, not real market figures",
      "foot.coverage": "Data coverage",
      "home.title": "Understand Vietnamese companies",
      "home.lead": "Search by tax ID, Vietnamese name, unaccented name, English name or short name.",
      "search.placeholder": "Tax ID, company name, unaccented name…",
      "search.btn": "Search",
      "search.hint": "Try: 0109998887 · Công ty TNHH Cà phê Phương Nam · cong ty ca phe phuong nam",
      "starter.one": "A result states its match tier and data status — never that identity was verified.",
      "starter.two": "Every figure can be opened down to its source and calculation.",
      "starter.three": "The data is synthetic: fit for a demo, not for a credit decision.",
      "country.label": "Country",
      "country.closed": "This country has no data connected yet. Only Vietnam and China carry demo data.",
      "results.count": "{n} results",
      "results.tiers": "Match tiers: {t}",
      "tbl.company": "Company",
      "tbl.id": "Tax ID / ID",
      "tbl.province": "Province",
      "tbl.industry": "Industry",
      "tbl.match": "Match status",
      "tbl.data": "Data status",
      "tbl.buyer": "Buyer",
      "tbl.city": "City",
      "tbl.bl": "B/L",
      "tbl.amount": "Amount (USD)",
      "tbl.first": "First",
      "tbl.last": "Latest",
      "tbl.blno": "B/L number",
      "tbl.date": "Date",
      "tbl.hs": "HS",
      "tbl.product": "Description",
      "tbl.weight": "Weight (kg)",
      "match.verified_exact": "Verified",
      "match.synthetic_exact_match": "ID match (synthetic)",
      "match.high_confidence": "High confidence",
      "match.possible_match": "Possible match",
      "match.unverified": "Unverified",
      "data.synthetic": "Synthetic",
      "data.imported_unverified": "Imported, unverified",
      "data.source_verified": "Source verified",
      "data.identity_verified": "Identity verified",
      "data.license_restricted": "Licence restricted",
      "identity.verified": "Identity: verified",
      "identity.synthetic_match": "Identity: synthetic ID match",
      "identity.unverified": "Identity: unverified",
      "identity.none": "Identity: no identifier",
      "empty.title": "No company found",
      "empty.hint": "Try a tax ID or an unaccented name.",
      "loading": "Loading…",
      "error": "Could not load data",
      "profile.overview": "Company overview",
      "profile.trade": "Trade profile",
      "profile.products": "Export products",
      "profile.noTrade": "No trade records yet",
      "ship.none": "No bills of lading for this entity — that is not the same as no activity.",
      "profile.partners": "Trade partners",
      "profile.shipments": "Buyers & bills of lading",
      "profile.sources": "Data sources",
      "profile.lanes": "Shipping lanes",
      "profile.docs": "Recent bills of lading",
      "kpi.export": "Exports · 12 months",
      "kpi.import": "Imports · 12 months",
      "kpi.total": "Total value",
      "kpi.months": "Months with data",
      "kpi.period": "Period",
      "kpi.ids": "Identifiers",
      "kpi.sources": "Sources",
      "detail.province": "Province",
      "detail.industry": "Industry",
      "detail.est": "Established",
      "detail.status": "Status",
      "detail.buyers": "Buyers",
      "detail.lanes_n": "Lanes",
      "detail.bls": "B/L records",
      "detail.missing": "Missing amount",
      "cov.title": "Data coverage",
      "cov.lead": "A configured country does not mean real data exists.",
      "cov.entities": "Entities",
      "cov.with_trade": "With trade records",
      "cov.records": "Trade records",
      "cov.bls": "B/L records",
      "cov.period": "Period",
      "cov.enabled": "Configured",
      "cov.not_enabled": "Not configured",
      "cov.no_data": "No data",
      "cov.tiers": "Identity tiers",
      "back": "← Back to search",
      "unit.records": "records",
      "source.used": "used for"
    },
    zh: {
      "app.title": "Global Trade Intelligence",
      "app.sub": "越南企业情报 · Vietnam Business Intelligence",
      "app.demo": "合成演示数据 · 非真实市场数据",
      "foot.left": "GTI V2 · Phase 1.1 · 全库为合成数据，不代表真实市场",
      "foot.coverage": "数据覆盖",
      "home.title": "查询越南企业",
      "home.lead": "支持税号（MST）、越南语名称、无声调名称、英文名与简称。",
      "search.placeholder": "税号、企业名称、无声调名称…",
      "search.btn": "查询",
      "search.hint": "示例：0109998887 · Công ty TNHH Cà phê Phương Nam · cong ty ca phe phuong nam",
      "starter.one": "结果会标明匹配档位与数据状态，不代表身份已核验。",
      "starter.two": "每个数字都能下钻到来源与算法。",
      "starter.three": "当前为合成数据：可演示，不可用于授信决策。",
      "country.label": "国家",
      "country.closed": "该国尚未接入数据。当前仅越南与中国有演示数据。",
      "results.count": "{n} 条结果",
      "results.tiers": "匹配分布：{t}",
      "tbl.company": "企业",
      "tbl.id": "税号 / ID",
      "tbl.province": "省/市",
      "tbl.industry": "行业",
      "tbl.match": "匹配状态",
      "tbl.data": "数据状态",
      "tbl.buyer": "买家",
      "tbl.city": "城市",
      "tbl.bl": "提单数",
      "tbl.amount": "金额（美元）",
      "tbl.first": "首次",
      "tbl.last": "最近",
      "tbl.blno": "提单号",
      "tbl.date": "日期",
      "tbl.hs": "HS",
      "tbl.product": "品名",
      "tbl.weight": "重量（kg）",
      "match.verified_exact": "已核验",
      "match.synthetic_exact_match": "号码命中（合成）",
      "match.high_confidence": "高置信",
      "match.possible_match": "可能匹配",
      "match.unverified": "未核验",
      "data.synthetic": "合成数据",
      "data.imported_unverified": "导入未核验",
      "data.source_verified": "来源已核验",
      "data.identity_verified": "身份已核验",
      "data.license_restricted": "使用受限",
      "identity.verified": "身份：已核验",
      "identity.synthetic_match": "身份：合成号码命中",
      "identity.unverified": "身份：未核验",
      "identity.none": "身份：无标识",
      "empty.title": "没有找到企业",
      "empty.hint": "试试税号或无声调名称。",
      "loading": "加载中…",
      "error": "数据加载失败",
      "profile.overview": "企业概览",
      "profile.trade": "贸易画像",
      "profile.products": "出口产品",
      "profile.noTrade": "暂无贸易记录",
      "ship.none": "该企业暂无提单，不等于没有业务。",
      "profile.partners": "贸易伙伴",
      "profile.shipments": "买家与提单",
      "profile.sources": "数据来源",
      "profile.lanes": "航线条数",
      "profile.docs": "近期提单",
      "kpi.export": "出口 · 近 12 个月",
      "kpi.import": "进口 · 近 12 个月",
      "kpi.total": "总贸易额",
      "kpi.months": "有数据月份",
      "kpi.period": "覆盖期",
      "kpi.ids": "标识",
      "kpi.sources": "来源",
      "detail.province": "省/市",
      "detail.industry": "行业",
      "detail.est": "成立",
      "detail.status": "经营状态",
      "detail.buyers": "买家",
      "detail.lanes_n": "航线",
      "detail.bls": "提单",
      "detail.missing": "金额缺失",
      "cov.title": "数据覆盖",
      "cov.lead": "国家已配置不等于已有真实数据。",
      "cov.entities": "企业数",
      "cov.with_trade": "有贸易记录",
      "cov.records": "贸易记录",
      "cov.bls": "提单",
      "cov.period": "覆盖期",
      "cov.enabled": "已配置",
      "cov.not_enabled": "未配置",
      "cov.no_data": "暂无数据",
      "cov.tiers": "身份分层",
      "back": "← 返回搜索",
      "unit.records": "条",
      "source.used": "用于"
    }
  };

  const COUNTRIES = {
    VN: { vi: "Việt Nam", en: "Vietnam", zh: "越南" },
    CN: { vi: "Trung Quốc", en: "China", zh: "中国" },
    MY: { vi: "Malaysia", en: "Malaysia", zh: "马来西亚" },
    TH: { vi: "Thái Lan", en: "Thailand", zh: "泰国" },
    ID: { vi: "Indonesia", en: "Indonesia", zh: "印度尼西亚" },
    PH: { vi: "Philippines", en: "Philippines", zh: "菲律宾" },
    SG: { vi: "Singapore", en: "Singapore", zh: "新加坡" }
  };

  const state = { lang: "vi", country: "VN", q: "", page: 0, size: 10, last: null };

  const T = (k, vars) => {
    let s = (I18N[state.lang] && I18N[state.lang][k]) || I18N.en[k] || k;
    if (vars) Object.keys(vars).forEach((v) => { s = s.replace("{" + v + "}", vars[v]); });
    return s;
  };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const money = (v) => {
    const n = Number(v || 0);
    if (n >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
    if (n >= 1e6) return "$" + (n / 1e6).toFixed(2) + "M";
    if (n >= 1e3) return "$" + (n / 1e3).toFixed(1) + "K";
    return "$" + n.toFixed(0);
  };
  const num = (v) => Number(v || 0).toLocaleString("en-US");
  const cName = (code) => (COUNTRIES[code] || {})[state.lang] || code;

  async function api(path) {
    const res = await fetch(path, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error(path + " → " + res.status);
    return res.json();
  }

  /* ---------- shared bits ---------- */
  function matchBadge(t) {
    const map = { verified_exact: "b-exact", synthetic_exact_match: "b-synth",
      high_confidence: "b-high", possible_match: "b-possible", unverified: "b-unverified" };
    return `<span class="badge ${map[t] || "b-unverified"}">${esc(T("match." + t))}</span>`;
  }
  function dataBadge(s) {
    const cls = s === "synthetic" ? "b-data synthetic" : "b-data";
    return `<span class="badge ${cls}">${esc(T("data." + (s || "imported_unverified")))}</span>`;
  }
  function identityBadge(s) {
    return `<span class="badge b-data">${esc(T("identity." + (s || "none")))}</span>`;
  }
  function countryOptions(apiCountries, selected) {
    return (apiCountries || []).map((c) => {
      const code = c.country_code;
      const label = cName(code) + (c.enabled ? "" : " ·");
      return `<option value="${code}" ${code === selected ? "selected" : ""}>${esc(label)}</option>`;
    }).join("");
  }
  function sparkline(monthly) {
    if (!monthly || !monthly.length) return "";
    const max = Math.max(...monthly.map((m) => (m.export_usd || 0) + (m.import_usd || 0)), 1);
    return `<div class="spark">${monthly.map((m) => {
      const h = Math.max(2, Math.round(60 * ((m.export_usd || 0) + (m.import_usd || 0)) / max));
      return `<i class="on" style="height:${h}px" title="${esc(m.month)}"></i>`;
    }).join("")}</div>`;
  }
  function barRows(rows, labelKey, valueKey) {
    const max = Math.max(...rows.map((r) => r[valueKey] || 0), 1);
    return `<div class="bars">${rows.map((r) => `
      <div class="bar-row">
        <span title="${esc(r[labelKey])}">${esc(String(r[labelKey] || "").slice(0, 22))}</span>
        <span class="bar"><i style="width:${Math.round(100 * (r[valueKey] || 0) / max)}%"></i></span>
        <span class="pct">${(r.share_pct != null ? Number(r.share_pct).toFixed(1) + "%" : money(r[valueKey]))}</span>
      </div>`).join("")}</div>`;
  }

  /* ---------- boot ---------- */
  let COUNTRIES_API = [];

  async function boot() {
    document.querySelectorAll(".lang-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.lang === state.lang);
      b.onclick = () => { state.lang = b.dataset.lang; document.documentElement.lang = state.lang;
        document.querySelectorAll(".lang-btn").forEach((x) => x.classList.toggle("active", x === b));
        applyStatic(); route(); };
    });
    try {
      const meta = await api("/v1/countries?enabled_only=false");
      COUNTRIES_API = meta.items;
    } catch (e) { /* the country list is a convenience, not a dependency */ }
    applyStatic();
    window.addEventListener("hashchange", route);
    route();
  }

  function applyStatic() {
    document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = T(n.dataset.i18n); });
    document.title = T("app.title") + " · " + T("app.sub");
  }

  function route() {
    const h = location.hash.replace(/^#\/?/, "");
    const view = document.getElementById("view");
    view.innerHTML = `<div class="loading">${esc(T("loading"))}</div>`;
    if (h.startsWith("entity/")) return renderEntity(h.slice(7));
    if (h === "coverage") return renderCoverage();
    return renderHome();
  }

  /* ---------- home / search ---------- */
  async function renderHome() {
    const view = document.getElementById("view");
    view.innerHTML = `
      <section class="hero">
        <h1>${esc(T("home.title"))}</h1>
        <p>${esc(T("home.lead"))}</p>
        <div class="searchbar">
          <input id="q" type="search" value="${esc(state.q)}" placeholder="${esc(T("search.placeholder"))}" autocomplete="off">
          <select id="country" aria-label="${esc(T("country.label"))}">
            ${countryOptions(COUNTRIES_API, state.country)}
          </select>
          <button class="btn" id="go">${esc(T("search.btn"))}</button>
        </div>
        <div class="hint">${esc(T("search.hint"))}</div>
        <div class="chips">
          ${["4455003715", "Cà phê Mekong", "cong ty may mac", "thủy sản"].map((x) =>
            `<button class="chip" data-q="${esc(x)}">${esc(x)}</button>`).join("")}
        </div>
        <div class="starter">
          <div><b>1</b><span>${esc(T("starter.one"))}</span></div>
          <div><b>2</b><span>${esc(T("starter.two"))}</span></div>
          <div><b>3</b><span>${esc(T("starter.three"))}</span></div>
        </div>
        <div class="country-note" id="cnote">${esc(T("country.closed"))}</div>
        <div class="results" id="results"></div>
      </section>`;

    const q = view.querySelector("#q");
    const sel = view.querySelector("#country");
    const go = () => {
      state.q = q.value.trim();
      state.page = 0;
      const closed = COUNTRIES_API.find((c) => c.country_code === sel.value && !c.enabled);
      view.querySelector("#cnote").classList.toggle("show", !!closed);
      if (state.q) doSearch(); else view.querySelector("#results").innerHTML = "";
    };
    view.querySelector("#go").onclick = go;
    sel.onchange = () => { state.country = sel.value; go(); };
    view.querySelectorAll(".chip").forEach((b) => {
      b.onclick = () => { document.getElementById("q").value = b.dataset.q; state.q = b.dataset.q; state.page = 0; doSearch(); };
    });
    q.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
    if (state.q) doSearch();
  }

  async function doSearch() {
    const box = document.getElementById("results");
    if (!box) return;
    box.innerHTML = `<div class="loading">${esc(T("loading"))}</div>`;
    try {
      const d = await api(`/v1/entities/search?q=${encodeURIComponent(state.q)}&country=${encodeURIComponent(state.country)}&limit=${state.size}&offset=${state.page * state.size}`);
      state.last = d;
      const tiers = Object.entries(d.tiers || {}).filter(([, n]) => n > 0)
        .map(([k, n]) => `<span><i class="tier-dot" style="background:${k === "verified_exact" ? "#1f7a4d" : k === "synthetic_exact_match" ? "#0e7c86" : k === "high_confidence" ? "#2c4b8f" : "#a8641a"}"></i>${esc(T("match." + k))} · ${n}</span>`).join("");
      if (!d.items.length) {
        box.innerHTML = `<div class="empty"><b>${esc(T("empty.title"))}</b><div class="sub">${esc(T("empty.hint"))}</div></div>`;
        return;
      }
      box.innerHTML = `
        <div class="results-head">
          <span class="n">${esc(T("results.count", { n: d.total }))}</span>
          <span class="n">${d.total > 0 ? esc(T("results.tiers", { t: "" })) : ""}${tiers}</span>
        </div>
        <table class="grid">
          <thead><tr>
            <th>${esc(T("tbl.company"))}</th><th>${esc(T("tbl.id"))}</th>
            <th>${esc(T("tbl.province"))}</th><th>${esc(T("tbl.industry"))}</th>
            <th>${esc(T("tbl.match"))}</th><th>${esc(T("tbl.data"))}</th>
          </tr></thead>
          <tbody>${d.items.map((it) => {
            const id = (it.evidence && it.evidence.identifier && it.evidence.identifier.value) || "—";
            return `<tr class="row" data-uid="${esc(it.uid)}">
              <td class="name">${esc(it.name)}<small>${esc(it.english_name || it.native_name || "")}</small></td>
              <td class="mono">${esc(id)}</td>
              <td>${esc(it.province || "—")}</td>
              <td>${esc(it.industry || "—")}</td>
              <td>${matchBadge(it.match_type)}</td>
              <td>${dataBadge(it.data_status)}</td>
            </tr>`;
          }).join("")}</tbody>
        </table>
        <div class="pager">
          <button id="prev" ${state.page === 0 ? "disabled" : ""}>‹</button>
          <span>${state.page + 1} / ${Math.max(1, Math.ceil(d.total / state.size))}</span>
          <button id="next" ${(state.page + 1) * state.size >= d.total ? "disabled" : ""}>›</button>
        </div>`;
      box.querySelectorAll("tr.row").forEach((tr) => { tr.onclick = () => { location.hash = "#/entity/" + tr.dataset.uid; }; });
      box.querySelector("#prev").onclick = () => { state.page = Math.max(0, state.page - 1); doSearch(); };
      box.querySelector("#next").onclick = () => { state.page += 1; doSearch(); };
    } catch (e) {
      box.innerHTML = `<div class="err">${esc(T("error"))}: ${esc(e.message)}</div>`;
    }
  }

  /* ---------- entity ---------- */
  async function renderEntity(uid) {
    const view = document.getElementById("view");
    try {
      const [e, sh] = await Promise.all([api("/v1/entities/" + encodeURIComponent(uid)),
        api("/v1/entities/" + encodeURIComponent(uid) + "/shipments").catch(() => null)]);
      const cov = e.coverage || {};
      const ids = (e.identifiers || []).map((i) =>
        `<span class="id-chip">${esc(i.identifier_type)} <b class="mono">${esc(i.identifier_value)}</b>${i.synthetic ? " · " + esc(T("data.synthetic")) : ""}</span>`).join("");
      view.innerHTML = `
        <div class="crumb"><a href="#/">${esc(T("back"))}</a></div>
        <section class="identity">
          <div>
            <h1>${esc(e.legal_name || e.native_name || uid)}</h1>
            <div class="native">${esc(e.native_name && e.native_name !== e.legal_name ? e.native_name : (e.english_name || ""))}</div>
            <div class="meta">
              ${esc(cName(e.country_code))} · ${esc(e.province || "—")}${e.city && e.city !== e.province ? " · " + esc(e.city) : ""} · ${esc(e.industry || "—")}${e.established_year ? " · " + esc(T("detail.est")) + " " + e.established_year : ""}
            </div>
            <div class="ids">${ids || "—"}</div>
          </div>
          <div class="status-stack">
            ${dataBadge(e.data_status)}
            ${identityBadge(e.identity_status)}
            <span class="sub mono">${esc(uid)}</span>
          </div>
        </section>

        <div class="cards">
          <div class="card">
            <h3>${esc(T("kpi.export"))}</h3>
            <div class="kpi">${cov.months_with_data ? money(cov.export_usd) : "—"}</div>
            <div class="sub">${cov.months_with_data ? esc(T("kpi.import")) + ": " + money(cov.import_usd) : esc(T("profile.noTrade"))}</div>
            ${sparkline(e.monthly)}
          </div>
          <div class="card">
            <h3>${esc(T("kpi.total"))}</h3>
            <div class="kpi">${cov.total_usd ? money(cov.total_usd) : "—"}</div>
            <div class="sub">${esc(T("kpi.period"))}: ${esc(cov.first_month || "—")} → ${esc(cov.last_month || "—")}</div>
            <div class="sub">${esc(T("kpi.months"))}: <b>${cov.months_with_data || 0}</b></div>
          </div>
          <div class="card">
            <h3>${esc(T("profile.products"))}</h3>
            ${(e.products || []).length ? barRows(e.products, "label", "share_pct") : `<div class="sub">—</div>`}
          </div>
        </div>

        <div class="two" style="margin-top:16px">
          <div class="card">
            <h3>${esc(T("profile.partners"))}</h3>
            ${(e.partners || []).length ? barRows(e.partners, "label", "share_pct") : `<div class="sub">—</div>`}
          </div>
          <div class="card">
            <h3>${esc(T("profile.sources"))}</h3>
            <div class="sources" style="border-top:0;padding-top:0">
              ${(e.sources || []).map((s) => `<div><span>${esc(s.source_name || s.source_id)}</span><span>${dataBadge(s.is_synthetic ? "synthetic" : "source_verified")}</span></div>`).join("") || `<div class="sub">—</div>`}
            </div>
            <div class="sub" style="margin-top:8px">${esc(T("kpi.period"))}: ${esc(cov.first_month || "—")} → ${esc(cov.last_month || "—")}</div>
          </div>
        </div>

        ${sh && !sh.count ? `<section class="section"><h2>${esc(T("profile.shipments"))}<span class="line"></span></h2><div class="note">${esc(T("ship.none"))}</div></section>` : ""}
        ${sh && sh.count ? `
        <section class="section">
          <h2>${esc(T("profile.shipments"))}<span class="line"></span>
            <span class="sub">${esc(T("detail.buyers"))} ${sh.buyers.length} · ${esc(T("detail.lanes_n"))} ${sh.lanes.length} · ${esc(T("detail.bls"))} ${sh.count}</span>
          </h2>
          <table class="grid">
            <thead><tr><th>${esc(T("tbl.buyer"))}</th><th>${esc(T("tbl.city"))}</th><th class="num">${esc(T("tbl.bl"))}</th><th class="num">${esc(T("tbl.amount"))}</th><th>${esc(T("tbl.first"))}</th><th>${esc(T("tbl.last"))}</th></tr></thead>
            <tbody>${sh.buyers.map((b) => `<tr>
              <td class="name">${esc(b.name)}</td><td>${esc(b.city || "—")}${b.state ? ", " + esc(b.state) : ""}</td>
              <td class="num">${b.bl_count}</td><td class="num">${money(b.amount_usd)}</td>
              <td class="mono">${esc(b.first_date || "—")}</td><td class="mono">${esc(b.last_date || "—")}</td></tr>`).join("")}</tbody>
          </table>
          <div class="two" style="margin-top:16px">
            <div class="card"><h3>${esc(T("profile.lanes"))}</h3>
              <table class="grid" style="box-shadow:none">
                <tbody>${sh.lanes.map((l) => `<tr><td>${esc(l.from_name)} → ${esc(l.to_name)}</td><td class="num">${l.bl_count}</td><td class="num">${money(l.amount_usd)}</td></tr>`).join("")}</tbody>
              </table>
            </div>
            <div class="card"><h3>${esc(T("profile.docs"))}</h3>
              <table class="grid" style="box-shadow:none">
                <thead><tr><th>${esc(T("tbl.blno"))}</th><th>${esc(T("tbl.date"))}</th><th class="num">${esc(T("tbl.amount"))}</th></tr></thead>
                <tbody>${sh.documents.slice(0, 8).map((d) => `<tr>
                  <td class="mono">${esc(d.bl_no)}</td><td class="mono">${esc(d.declaration_date)}</td>
                  <td class="num">${d.amount_usd ? money(d.amount_usd) : "—"}</td></tr>`).join("")}</tbody>
              </table>
              <div class="sub">${esc(T("detail.missing"))}: ${sh.missing_amount_pct}%</div>
            </div>
          </div>
        </section>` : ""}
      `;
    } catch (err) {
      view.innerHTML = `<div class="err">${esc(T("error"))}: ${esc(err.message)}</div>`;
    }
  }

  /* ---------- coverage ---------- */
  async function renderCoverage() {
    const view = document.getElementById("view");
    try {
      const d = await api("/v1/coverage");
      view.innerHTML = `
        <section class="hero">
          <h1>${esc(T("cov.title"))}</h1>
          <p>${esc(T("cov.lead"))}</p>
        </section>
        <div class="cov-grid">
          ${d.items.map((c) => {
            const statuses = Object.entries(c.data_status || {}).map(([k, n]) => `${T("data." + k)} ${n}`).join(" · ") || T("cov.no_data");
            return `<div class="cov-card">
              <h3>${esc(cName(c.country_code))}</h3>
              <div class="status">${esc(c.enabled ? T("cov.enabled") : T("cov.not_enabled"))} · ${esc(statuses)}</div>
              <div class="cov-stats">
                <div><span>${esc(T("cov.entities"))}</span><b>${num(c.entities)}</b></div>
                <div><span>${esc(T("cov.with_trade"))}</span><b>${num(c.with_trade)}</b></div>
                <div><span>${esc(T("cov.records"))}</span><b>${num(c.trade_records)}</b></div>
                <div><span>${esc(T("cov.bls"))}</span><b>${num(c.bl_records)}</b></div>
                <div style="grid-column:1/-1"><span>${esc(T("cov.period"))}</span><b class="mono" style="font-size:13.5px">${esc(c.first_month || "—")} → ${esc(c.last_month || "—")}</b></div>
              </div>
              <div class="sources">
                ${(c.sources || []).map((s) => `<div><span>${esc(s.source_name || s.source_id)}</span><span>${dataBadge(s.is_synthetic ? "synthetic" : "source_verified")}</span></div>`).join("")}
              </div>
            </div>`;
          }).join("")}
        </div>
        <div class="card" style="margin-top:16px">
          <h3>${esc(T("cov.tiers"))}</h3>
          <div class="cov-stats">
            <div><span>${esc(T("identity.verified"))}</span><b>${num(d.tiers.verified)}</b></div>
            <div><span>${esc(T("identity.synthetic_match"))}</span><b>${num(d.tiers.synthetic_match)}</b></div>
            <div><span>${esc(T("identity.unverified"))}</span><b>${num(d.tiers.unverified)}</b></div>
            <div><span>${esc(T("identity.none"))}</span><b>${num(d.tiers.none)}</b></div>
          </div>
        </div>`;
    } catch (err) {
      view.innerHTML = `<div class="err">${esc(T("error"))}: ${esc(err.message)}</div>`;
    }
  }

  boot();
})();
