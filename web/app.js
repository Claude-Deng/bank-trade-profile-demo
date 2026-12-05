/* Trade Profile demo UI. No frameworks, no CDN: works offline. */
const $ = (s) => document.querySelector(s);
const I18N = window.I18N;
const state = { lang: "zh", entity: null, data: null, ship: null, peers: null, hyp: [], tab: "buyers" };

const T = (k) => (I18N[state.lang] && I18N[state.lang][k]) || k;
const tri = (zh, en, vi) => (state.lang === "zh" ? zh : state.lang === "vi" ? vi : en);
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const fmt = {
  usd(v) {
    const n = Number(v || 0);
    if (Math.abs(n) >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
    if (Math.abs(n) >= 1e6) return "$" + (n / 1e6).toFixed(2) + "M";
    if (Math.abs(n) >= 1e3) return "$" + (n / 1e3).toFixed(1) + "K";
    return "$" + n.toFixed(0);
  },
  usdFull(v) { return "$" + Number(v || 0).toLocaleString("en-US", { maximumFractionDigits: 2 }); },
  pct(v, withSign) {
    if (v == null) return "—";
    const s = Number(v).toFixed(1) + "%";
    return withSign && Number(v) > 0 ? "+" + s : s;
  },
  int(v) { return Number(v || 0).toLocaleString("en-US"); },
};

const INDUSTRY_EN = { "家具": "Furniture", "机械": "Machinery", "电子": "Electronics", "服饰": "Apparel", "五金": "Hardware", "塑料": "Plastics", "综合贸易": "General trading" };
const PROV_EN = { "上海":"Shanghai","北京":"Beijing","四川":"Sichuan","天津":"Tianjin","安徽":"Anhui","山东":"Shandong","广东":"Guangdong","江苏":"Jiangsu","江西":"Jiangxi","河北":"Hebei","河南":"Henan","浙江":"Zhejiang","湖北":"Hubei","湖南":"Hunan","福建":"Fujian","辽宁":"Liaoning","重庆":"Chongqing","陕西":"Shaanxi" };
const CITY_EN = { "上海":"Shanghai","东莞":"Dongguan","中山":"Zhongshan","义乌":"Yiwu","佛山":"Foshan","北京":"Beijing","南昌":"Nanchang","南通":"Nantong","厦门":"Xiamen","合肥":"Hefei","大连":"Dalian","天津":"Tianjin","宁波":"Ningbo","常州":"Changzhou","广州":"Guangzhou","成都":"Chengdu","无锡":"Wuxi","杭州":"Hangzhou","武汉":"Wuhan","沈阳":"Shenyang","泉州":"Quanzhou","深圳":"Shenzhen","温州":"Wenzhou","潍坊":"Weifang","烟台":"Yantai","石家庄":"Shijiazhuang","福州":"Fuzhou","绍兴":"Shaoxing","苏州":"Suzhou","西安":"Xi'an","郑州":"Zhengzhou","重庆":"Chongqing","长沙":"Changsha","青岛":"Qingdao" };
const place = (e) => (state.lang === "zh"
  ? (e.province || "") + (e.city || "")
  : state.lang === "vi"
    ? [(CITY_VI[e.city] || CITY_EN[e.city] || e.city), (PROV_VI[e.province] || PROV_EN[e.province] || e.province)].join(", ")
    : [(CITY_EN[e.city] || e.city), (PROV_EN[e.province] || e.province)].join(", "));
const PROV_VI = { "上海":"Thượng Hải","北京":"Bắc Kinh","四川":"Tứ Xuyên","天津":"Thiên Tân","安徽":"An Huy","山东":"Sơn Đông","广东":"Quảng Đông","江苏":"Giang Tô","江西":"Giang Tây","河北":"Hà Bắc","河南":"Hà Nam","浙江":"Chiết Giang","湖北":"Hồ Bắc","湖南":"Hồ Nam","福建":"Phúc Kiến","辽宁":"Liêu Ninh","重庆":"Trùng Khánh","陕西":"Thiểm Tây" };
const CITY_VI = { "上海":"Thượng Hải","东莞":"Đông Hoàn","中山":"Trung Sơn","义乌":"Nghĩa Ô","佛山":"Phật Sơn","北京":"Bắc Kinh","南昌":"Nam Xương","南通":"Nam Thông","厦门":"Hạ Môn","合肥":"Hợp Phì","大连":"Đại Liên","天津":"Thiên Tân","宁波":"Ninh Ba","常州":"Thường Châu","广州":"Quảng Châu","成都":"Thành Đô","无锡":"Vô Tích","杭州":"Hàng Châu","武汉":"Vũ Hán","沈阳":"Thẩm Dương","泉州":"Tuyền Châu","深圳":"Thâm Quyến","温州":"Ôn Châu","潍坊":"Duy Phường","烟台":"Yên Đài","石家庄":"Thạch Gia Trang","福州":"Phúc Châu","绍兴":"Thiệu Hưng","苏州":"Tô Châu","西安":"Tây An","郑州":"Trịnh Châu","重庆":"Trùng Khánh","长沙":"Trường Sa","青岛":"Thanh Đảo" };
const INDUSTRY_VI = { "家具": "Nội thất", "机械": "Cơ khí", "电子": "Điện tử", "服饰": "May mặc", "五金": "Kim khí", "塑料": "Nhựa", "综合贸易": "Thương mại tổng hợp" };
const HS_VI = { "塑料及其制品": "Nhựa và sản phẩm nhựa", "纸及纸板": "Giấy và bìa", "针织服装": "Hàng dệt kim", "非针织服装": "Hàng dệt thoi", "钢铁制品": "Sản phẩm sắt thép", "铝及其制品": "Nhôm và sản phẩm nhôm", "机械器具": "Máy móc, thiết bị", "电机电气": "Điện máy, thiết bị điện", "车辆及零件": "Xe cộ và phụ tùng", "家具寝具": "Nội thất, chăn đệm", "玩具运动用品": "Đồ chơi, dụng cụ thể thao" };
const CTRY_VI = { "俄罗斯": "Nga", "加拿大": "Canada", "南非": "Nam Phi", "印度": "Ấn Độ", "印度尼西亚": "Indonesia", "土耳其": "Thổ Nhĩ Kỳ", "埃及": "Ai Cập", "墨西哥": "Mexico", "巴西": "Brazil", "德国": "Đức", "新加坡": "Singapore", "日本": "Nhật Bản", "沙特阿拉伯": "Ả Rập Xê Út", "法国": "Pháp", "波兰": "Ba Lan", "泰国": "Thái Lan", "澳大利亚": "Úc", "美国": "Hoa Kỳ", "英国": "Anh", "荷兰": "Hà Lan", "菲律宾": "Philippines", "西班牙": "Tây Ban Nha", "越南": "Việt Nam", "阿联酋": "UAE", "韩国": "Hàn Quốc", "马来西亚": "Malaysia" };
const l3 = (map, zh, en) => (state.lang === "zh" ? (zh || en) : state.lang === "vi" ? (map[zh] || en || zh) : (en || zh));
const industryLabel = (v) => l3(INDUSTRY_VI, v, INDUSTRY_EN[v]);

const SCENARIOS = [
  { id: "E0004", zh: "断崖式下滑 · 长江精密", en: "Sharp drop · Changjiang Precision",
    zs: "2026-08 单月 −48%，主力品类归零", es: "Aug 2026 down 48%, top chapter gone",
    vi: "Sụt giảm mạnh · Trường Giang Tinh Mật", vs: "Tháng 8/2026 giảm 48%, ngành hàng chủ lực về 0" },
  { id: "E0031", zh: "高增长 · 海纳电子", en: "Growth · Haina Electronics",
    zs: "同比约 +79%，品类与买家同步扩张", es: "About +79% YoY, chapters and buyers expanding",
    vi: "Tăng trưởng cao · Hải Nạp Điện Tử", vs: "Tăng khoảng 79% so với cùng kỳ, ngành hàng và nhà nhập khẩu mở rộng" },
  { id: "E0041", zh: "持续下滑 · 嘉禾进出口", en: "Decline · Jiahe Trading",
    zs: "连续六个月环比走弱", es: "Six consecutive months of decline",
    vi: "Suy giảm kéo dài · Gia Hòa Xuất Nhập Khẩu", vs: "Sáu tháng liên tiếp giảm so với tháng trước" },
  { id: "E0051", zh: "新主体 · 广源供应链", en: "New entity · Guangyuan",
    zs: "首条记录 2026-03，此前无历史", es: "First record Mar 2026, no history before",
    vi: "Chủ thể mới · Quảng Nguyên Chuỗi Cung Ứng", vs: "Bản ghi đầu tiên 03/2026, trước đó không có lịch sử" },
  { id: "E0061", zh: "数据缺口 · 立本机械", en: "Coverage gap · Liben Machinery",
    zs: "2025-07 至 09 无申报，业务中断还是漏报", es: "No filings Jul–Sep 2025: gap or missing data",
    vi: "Thiếu dữ liệu · Lập Bản Cơ Khí", vs: "Không khai báo từ 07–09/2025: ngừng kinh doanh hay thiếu khai báo" },
  { id: "E0071", zh: "无记录 · 海纳服饰", en: "No records · Haina Apparel",
    zs: "库中无任何报关记录，不能当作零", es: "No records at all: not the same as zero",
    vi: "Không có dữ liệu · Hải Nạp May Mặc", vs: "Không có bản ghi hải quan nào: không thể coi là 0" },
  { id: "E0011", zh: "同名 A · 三和塑料", en: "Same name A · Sanhe Plastics",
    zs: "同名不同信用代码，需按代码区分", es: "Same name, different USCC: must disambiguate",
    vi: "Trùng tên A · Tam Hòa Nhựa", vs: "Trùng tên, khác mã số thuế: phải phân biệt theo mã" },
  { id: "E0012", zh: "同名 B · 三和塑料", en: "Same name B · Sanhe Plastics",
    zs: "另一家同名的三和塑料", es: "The other Sanhe Plastics",
    vi: "Trùng tên B · Tam Hòa Nhựa", vs: "Doanh nghiệp Tam Hòa Nhựa còn lại" },
  { id: "E0021", zh: "别名 · 迅驰机械", en: "Aliases · Xunchi Machinery",
    zs: "含简称与曾用名，需要归一", es: "Short name and former name need resolving",
    vi: "Bí danh · Tấn Trì Cơ Khí", vs: "Có tên viết tắt và tên cũ, cần chuẩn hóa" },
];

async function api(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(path + " " + r.status);
  return r.json();
}

/* ---------- i18n ---------- */
function applyStatic() {
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = T(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = T(el.dataset.i18nPh); });
  document.querySelectorAll(".lang").forEach((b) => b.classList.toggle("on", b.dataset.lang === state.lang));
  document.documentElement.lang = state.lang;
  document.title = T("app.title") + " · Trade Profile";
  buildScenarioOptions();
}

function buildScenarioOptions() {
  const box = $("#scenario");
  const cur = state.entity;
  box.innerHTML = SCENARIOS.map((s) => `
    <button class="sc-item${s.id === cur ? " on" : ""}" data-id="${s.id}">
      <span class="t">${esc(s[state.lang] || s.en)}</span>
      <span class="s">${esc(tri(s.zs, s.es, s.vs))}</span>
    </button>`).join("");
}

/* ---------- search & selection ---------- */
async function doSearch() {
  const q = $("#q").value.trim();
  if (!q) return;
  const res = await api("/api/resolve?q=" + encodeURIComponent(q));
  const box = $("#results");
  if (!res.items.length) {
    box.innerHTML = `<div class="hit" style="cursor:default"><div class="n">${esc(q)}</div>
      <div class="m">${tri("未找到匹配企业", "No match", "Không tìm thấy doanh nghiệp phù hợp")}</div></div>`;
    return;
  }
  box.innerHTML = res.items.map((it) => `
    <div class="hit" data-id="${esc(it.entity_id)}">
      <div class="n">${esc(it.name)}${it.aliases.length ? `<span class="tag">${esc(it.aliases[0].type)}</span>` : ""}</div>
      <div class="m">${esc(it.uscc)} · ${esc(place(it))} · ${esc(industryLabel(it.industry))} · ${it.records} ${tri("条", "recs", "bản ghi")}</div>
    </div>`).join("");
  box.querySelectorAll(".hit").forEach((h) => h.addEventListener("click", () => selectEntity(h.dataset.id)));
}

async function selectEntity(id) {
  state.entity = id;
  state.ship = null;
  state.peers = null;
  state.hyp = [];
  $("#results").innerHTML = "";
  $("#empty").hidden = true;
  $("#workspace").hidden = false;
  const [d, peers, hyp] = await Promise.all([
    api("/api/entity/" + id),
    api("/api/peers/" + id).catch(() => null),
    api("/api/hypotheses/" + id).catch(() => null),
  ]);
  state.data = d;
  state.peers = peers;
  state.hyp = hyp ? hyp.items : [];
  renderEntityCard();
  const panel = document.querySelector(".panel");
  if (panel) panel.scrollTop = 0;
  renderCards();
  renderHyp();
  renderTab();
  buildScenarioOptions();
}

/* ---------- candidate causes ---------- */
const pick = (o, k) => (state.lang === "zh" ? o[k] : (o[k + "_" + state.lang] || o[k + "_en"] || o[k]));
function renderHyp() {
  const box = $("#hyp-list");
  const items = state.hyp || [];
  if (!items.length) {
    box.innerHTML = `<div class="empty-s" style="padding:10px">—</div>`;
    return;
  }
  const label = { supported: T("hyp.supported"), refuted: T("hyp.refuted"), insufficient: T("hyp.insufficient") };
  const cls = { supported: "ok", refuted: "no", insufficient: "mid" };
  box.innerHTML = items.map((h) => `
    <div class="hyp ${cls[h.status] || "mid"}">
      <span class="hyp-badge">${esc(label[h.status] || h.status)}</span>
      <div>
        <div class="hyp-t">${esc(pick(h, "title"))}</div>
        <div class="hyp-c">${esc(pick(h, "claim"))}</div>
        <div class="hyp-e">${(h.evidence || []).map((e) => `<span>${esc(state.lang === "zh" ? e.label : (e["label_" + state.lang] || e.label_en || e.label))} <b>${esc(e.value)}</b></span>`).join("")}</div>
      </div>
      ${h.drill && h.drill.kind === "month"
        ? `<button class="link hyp-go" data-month="${esc(h.drill.month)}">${esc(T("hyp.go"))}</button>`
        : `<span></span>`}
    </div>`).join("");
  box.querySelectorAll(".hyp-go").forEach((b) =>
    b.addEventListener("click", () => openMonth(b.dataset.month)));
}

function renderEntityCard() {
  const d = state.data, e = d.entity, p = d.profile;
  const flags = (d.flags || []).map((f) => `<span class="chip ${f === "no_data" ? "bad" : "warn"}">${esc(T("flag." + f))}</span>`).join("");
  $("#entity-card").innerHTML = `
    <div class="e-label">${esc(T("entity.current"))}</div>
    <div class="e-name">${esc(e.name)}</div>
    <div class="e-meta">${esc(e.uscc)} · ${esc(place(e))} · ${esc(industryLabel(e.industry))}</div>
    <div class="e-meta">${tri("成立", "Est.", "Thành lập")} <b>${e.established}</b> · ${
      p.months_present}/${d.coverage.total} ${esc(T("cov.months"))}</div>
    <div class="chips">${flags}${(e.aliases && e.aliases.length) ? `<span class="chip">${esc(e.aliases.map((a) => a.alias).join(" / "))}</span>` : ""}</div>`;
}

/* ---------- cards ---------- */
function renderCards() {
  const d = state.data, p = d.profile;
  const noData = (d.flags || []).includes("no_data");

  $("#scale-total").textContent = noData ? "—" : fmt.usd(p.total_12m);
  $("#scale-split").innerHTML = `
    <div><b>${noData ? "—" : fmt.usd(p.export_12m)}</b>${esc(T("card.export"))}</div>
    <div><b>${noData ? "—" : fmt.usd(p.import_12m)}</b>${esc(T("card.import"))}</div>`;

  const yoyEl = $("#trend-yoy");
  yoyEl.textContent = p.yoy_pct == null ? T("trend.nobase") : fmt.pct(p.yoy_pct, true);
  yoyEl.className = "metric big " + (p.yoy_pct > 0 ? "pos" : p.yoy_pct < 0 ? "neg" : "");
  if (p.yoy_pct == null) yoyEl.style.fontSize = "18px"; else yoyEl.style.fontSize = "";
  $("#trend-sub").textContent = noData ? "—" : `${T("trend.yoy")} · ${fmt.usd(p.ytd26)} vs ${fmt.usd(p.ytd25)}`;

  drawSpark(d.series);
  drawBars($("#hs-bars"), d.hs.map((h) => ({ label: l3(HS_VI, h.label_zh, h.label_en), val: h.usd, pct: h.share_pct })), d.hs_unclassified_records);
  drawBars($("#partner-bars"), d.partners.map((x) => ({ label: l3(CTRY_VI, x.label_zh || x.code, x.label_en || x.code), val: x.usd, pct: x.share_pct })));

  const cov = d.coverage;
  $("#cov-num").textContent = cov.total ? `${cov.present}/${cov.total}` : "0/0";
  const fill = $("#cov-fill");
  fill.style.width = cov.total ? Math.round((cov.present / cov.total) * 100) + "%" : "0%";
  fill.className = cov.present < cov.total ? "warn" : "";
  const miss = d.missing_months || [];
  $("#cov-missing").innerHTML = miss.length
    ? `<span class="chip warn">${esc(T("cov.missing"))}${esc(miss.slice(0, 6).join("、"))}${miss.length > 6 ? ` +${miss.length - 6}` : ""}</span>`
    : `<span class="chip">${esc(T("cov.ok"))}</span>`;

  const strip = $("#cov-strip");
  if (strip) {
    const have = new Set((d.series || []).map((s) => s.month));
    const [fy, fm] = (p.first_month || "").split("-").map(Number);
    const [ly, lm] = (p.last_month || "").split("-").map(Number);
    const cells = [];
    let y = fy, m = fm;
    if (fy && ly) {
      while (y < ly || (y === ly && m <= lm)) {
        const k = `${y}-${String(m).padStart(2, "0")}`;
        cells.push(`<i class="cov-cell ${have.has(k) ? "on" : "zero"}" title="${k}"></i>`);
        m += 1; if (m > 12) { m = 1; y += 1; }
        if (cells.length > 60) break;
      }
    }
    strip.innerHTML = cells.join("");
  }

  const ev = d.evidence || {};
  $("#ev-bl").textContent = ev.bl || 0;
  $("#ev-buyers").textContent = ev.buyers || 0;
  $("#ev-lanes").textContent = ev.lanes || 0;
  $("#ev-null").textContent = (ev.amount_missing_pct || 0).toFixed(1) + "%";

  document.querySelectorAll(".card").forEach((c) => { c.style.opacity = noData ? 0.55 : 1; });
}

function drawSpark(series) {
  const svg = $("#spark");
  const W = 360, H = 96, n = series.length || 1;
  const max = Math.max(1, ...series.map((s) => s.usd));
  const bw = W / n;
  const bars = series.map((s, i) => {
    const h = Math.max(1, (s.usd / max) * (H - 8));
    return `<rect x="${(i * bw + bw * 0.12).toFixed(2)}" y="${(H - h).toFixed(2)}"
      width="${(bw * 0.76).toFixed(2)}" height="${h.toFixed(2)}" fill="#1f3864" opacity="0.85"
      rx="1.5" data-month="${s.month}"><title>${s.month} · ${fmt.usdFull(s.usd)}</title></rect>`;
  }).join("");
  svg.innerHTML = bars || "";
  svg.querySelectorAll("rect").forEach((r) => r.addEventListener("click", () => openMonth(r.dataset.month)));
  $("#axis").innerHTML = series.length
    ? `<span>${series[0].month}</span><span>${series[series.length - 1].month}</span>`
    : `<span>—</span><span>—</span>`;
}

function drawBars(el, rows, unclassified) {
  const top = rows.slice(0, 5);
  let html = top.map((r) => `
    <div class="bar-row">
      <span class="bar-label" title="${esc(r.label)}">${esc(r.label)}</span>
      <span class="bar-val">${fmt.pct(r.pct)}</span>
      <div class="bar-track"><div class="bar-fill" style="width:${Math.max(1, r.pct)}%"></div></div>
    </div>`).join("");
  if (unclassified) {
    html += `<div class="bar-row more"><span class="bar-label">${tri("未分类 HS", "Unclassified HS", "HS chưa phân loại")} ${unclassified}</span><span class="bar-val">—</span></div>`;
  }
  el.innerHTML = html || `<div class="metric-sub">—</div>`;
}

/* ---------- tabs ---------- */
async function renderTab() {
  const d = state.data;
  if (!state.ship) state.ship = await api("/api/shipments/" + state.entity);
  const s = state.ship;
  const panel = $("#tabpanel");
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("on", b.dataset.tab === state.tab));

  if (state.tab === "buyers") {
    panel.innerHTML = s.buyers.length ? `<table><thead><tr>
      <th>${esc(T("th.buyer"))}</th><th>${esc(T("th.city"))}</th>
      <th class="num">${esc(T("th.bl"))}</th><th class="num">${esc(T("th.usd"))}</th>
      <th>${esc(T("th.first"))}</th><th>${esc(T("th.last"))}</th></tr></thead><tbody>
      ${s.buyers.map((b) => `<tr>
        <td><b>${esc(b.buyer_name)}</b></td><td>${esc(b.city)}, ${esc(b.state)}</td>
        <td class="num">${b.bl_count}</td><td class="num">${fmt.usdFull(b.usd)}</td>
        <td>${esc(b.first_date || "—")}</td><td>${esc(b.last_date || "—")}</td></tr>`).join("")}
      </tbody></table>` : `<div class="empty-s" style="padding:18px">${esc(T("noData.sub"))}</div>`;
  } else if (state.tab === "lanes") {
    panel.innerHTML = s.lanes.length ? `<table><thead><tr>
      <th>${esc(T("th.lane"))}</th><th class="num">${esc(T("th.bl"))}</th><th class="num">${esc(T("th.usd"))}</th>
      </tr></thead><tbody>
      ${s.lanes.map((l) => `<tr><td>${esc(state.lang === "zh" ? l.load_zh : (l.load_en || l.load_zh))} ${esc(l.port_loading)} →
        ${esc(state.lang === "zh" ? l.disch_zh : (l.disch_en || l.disch_zh))} ${esc(l.port_discharge)}</td>
        <td class="num">${l.bl_count}</td><td class="num">${fmt.usdFull(l.usd)}</td></tr>`).join("")}
      </tbody></table>` : `<div class="empty-s" style="padding:18px">${esc(T("noData.sub"))}</div>`;
  } else if (state.tab === "peers") {
    const p = state.peers;
    if (!p) {
      panel.innerHTML = `<div class="empty-s" style="padding:18px">${esc(T("noData.sub"))}</div>`;
      return;
    }
    const basis = p.group.basis === "province" ? T("peers.basis.province") : T("peers.basis.industry");
    const rank = p.pctile && p.pctile.total_12m;
    const head = `<div class="peers-head">
      <span>${esc(T("peers.title"))} <b>${esc(industryLabel(p.group.industry))}</b></span>
      <span>${esc(basis)} · <b>${p.group.n}</b> ${tri("家", "entities", "doanh nghiệp")}</span>
      <span>${tri("按规模显示", "top by size", "hiển thị theo quy mô")} <b>${p.table.length}</b></span>
      ${rank == null ? "" : `<span>${esc(T("peers.rank"))}
        <span class="pct-track"><i style="width:${Math.max(2, rank)}%"></i></span><b>P${Math.round(rank)}</b></span>`}
    </div>`;
    panel.innerHTML = head + `<table><thead><tr>
      <th>${esc(T("th.name"))}</th><th class="num">${esc(T("th.total12"))}</th>
      <th class="num">${esc(T("th.yoy"))}</th><th class="num">${esc(T("th.hhi"))}</th>
      <th class="num">${esc(T("th.buyers"))}</th><th class="num">${esc(T("th.months"))}</th>
      </tr></thead><tbody>
      ${p.table.map((r) => `<tr class="${r.self ? "me" : ""}">
        <td><b>${esc(r.name)}</b>${r.self ? ` <span class="chip">${esc(T("peers.mine"))}</span>` : ""}</td>
        <td class="num">${fmt.usd(r.total_12m)}</td>
        <td class="num ${r.yoy > 0 ? "pos" : r.yoy < 0 ? "neg" : ""}">${r.yoy == null ? "—" : fmt.pct(r.yoy, true)}</td>
        <td class="num">${fmt.int(r.hhi)}</td>
        <td class="num">${r.buyers ? r.buyers : "—"}</td>
        <td class="num">${r.months}/21</td></tr>`).join("")}
      </tbody></table>`;
  } else {
    panel.innerHTML = s.recent.length ? `<table><thead><tr>
      <th>${esc(T("th.date"))}</th><th>${esc(T("th.bl"))}</th><th>${esc(T("th.buyer"))}</th>
      <th>${esc(T("th.hs"))}</th><th class="num">${esc(T("th.weight"))}</th><th class="num">${esc(T("th.amount"))}</th>
      </tr></thead><tbody>
      ${s.recent.map((r) => `<tr class="clickable" data-bl="${esc(r.bl_no)}">
        <td>${esc(r.declaration_date)}</td><td><span class="bl">${esc(r.bl_no)}</span></td>
        <td>${esc(r.buyer_name)}</td><td>${esc(r.hs_code)}</td>
        <td class="num">${r.weight_kg ? fmt.int(r.weight_kg) : "—"}</td>
        <td class="num">${r.amount_usd == null ? `<span class="neg">${tri("缺失", "missing", "thiếu")}</span>` : fmt.usdFull(r.amount_usd)}</td>
      </tr>`).join("")}</tbody></table>` : `<div class="empty-s" style="padding:18px">${esc(T("noData.sub"))}</div>`;
    panel.querySelectorAll("tr[data-bl]").forEach((tr) => tr.addEventListener("click", () => openBL(tr.dataset.bl)));
  }
}

/* ---------- drawer ---------- */
function openDrawer(title, sub, html) {
  $("#drawer-title").textContent = title;
  $("#drawer-sub").textContent = sub || "";
  $("#drawer-body").innerHTML = html;
  $("#drawer").hidden = false;
  $("#mask").hidden = false;
}
function closeDrawer() { $("#drawer").hidden = true; $("#mask").hidden = true; }

function rulesNote() {
  return `<div class="note"><b>${esc(T("rule.title"))}</b><br>
    · ${esc(T("rule.transit"))}<br>· ${esc(T("rule.positive"))}<br>· ${esc(T("rule.yoy"))}<br>· ${esc(T("rule.missing"))}</div>`;
}

function monthTable(series) {
  const rows = series.map((s, i) => {
    const prev = i ? series[i - 1].usd : null;
    const mom = prev ? ((s.usd - prev) / prev * 100).toFixed(1) + "%" : "—";
    return `<tr><td>${s.month}</td><td class="num">${fmt.usdFull(s.usd)}</td>
      <td class="num">${s.records}</td><td class="num ${mom.startsWith("-") ? "neg" : ""}">${mom}</td>`;
  }).join("");
  return `<table><thead><tr><th>${esc(T("th.date"))}</th><th class="num">USD</th>
    <th class="num">${tri("记录", "Records", "Số bản ghi")}</th><th class="num">MoM</th></tr></thead>
    <tbody>${rows}</tbody></table>`;
}

function openBasis(kind) {
  const d = state.data;
  if (!d) return;
  if (kind === "scale" || kind === "trend") {
    openDrawer(T("drawer." + kind), d.entity.name, monthTable(d.series) + rulesNote());
  } else if (kind === "hs") {
    const rows = d.hs.map((h) => `<tr><td>${esc(h.chapter)}</td>
      <td>${esc(l3(HS_VI, h.label_zh, h.label_en))}</td>
      <td class="num">${fmt.usdFull(h.usd)}</td><td class="num">${fmt.pct(h.share_pct)}</td></tr>`).join("");
    openDrawer(T("drawer.hs"), d.entity.name, `<table><thead><tr><th>${esc(T("th.chapter"))}</th>
      <th>${tri("名称", "Label", "Tên")}</th><th class="num">${esc(T("th.value"))}</th>
      <th class="num">${esc(T("th.share"))}</th></tr></thead><tbody>${rows}</tbody></table>${rulesNote()}`);
  } else if (kind === "partners") {
    const rows = d.partners.map((p) => `<tr><td>${esc(l3(CTRY_VI, p.label_zh || p.code, p.label_en || p.code))}</td>
      <td>${esc(p.code)}</td><td class="num">${fmt.usdFull(p.usd)}</td><td class="num">${fmt.pct(p.share_pct)}</td></tr>`).join("");
    openDrawer(T("drawer.partners"), d.entity.name, `<table><thead><tr>
      <th>${tri("国家", "Country", "Quốc gia")}</th><th>ISO</th>
      <th class="num">${esc(T("th.value"))}</th><th class="num">${esc(T("th.share"))}</th></tr></thead>
      <tbody>${rows}</tbody></table>${rulesNote()}`);
  } else if (kind === "coverage") {
    const miss = d.missing_months || [];
    const list = miss.length ? miss.map((m) => `<span class="chip warn">${m}</span>`).join(" ")
      : `<span class="chip">${esc(T("cov.ok"))}</span>`;
    openDrawer(T("drawer.coverage"), `${d.profile.months_present}/${d.coverage.total} ${T("cov.months")}`,
      `<div class="chips">${list}</div>${rulesNote()}`);
  } else if (kind === "evidence") {
    const s = state.ship || { buyers: [] };
    if (!s.buyers.length) { openDrawer(T("drawer.evidence"), d.entity.name, `<div class="empty-s">${esc(T("noData.sub"))}</div>`); return; }
    const rows = s.buyers.map((b) => `<tr><td>${esc(b.buyer_name)}</td><td>${esc(b.city)}, ${esc(b.state)}</td>
      <td class="num">${b.bl_count}</td><td class="num">${fmt.usdFull(b.usd)}</td></tr>`).join("");
    openDrawer(T("drawer.evidence"), d.entity.name, `<table><thead><tr><th>${esc(T("th.buyer"))}</th>
      <th>${esc(T("th.city"))}</th><th class="num">${esc(T("th.bl"))}</th><th class="num">${esc(T("th.usd"))}</th>
      </tr></thead><tbody>${rows}</tbody></table>
      <div class="note">${esc(T("card.evidenceNote"))}</div>`);
  }
}

async function openMonth(month) {
  const d = state.data;
  if (!d) return;
  const r = await api(`/api/drilldown/${d.engine_id || d.entity.id}?month=${month}`);
  const split = r.split || {};
  const hs = (r.hs || []).map((h) => `<tr><td>${h.chapter}</td><td class="num">${fmt.usdFull(h.usd)}</td>
    <td class="num">${h.n}</td></tr>`).join("");
  const recs = (r.records || []).slice(0, 8).map((x) => `<tr><td>${esc(x.hs_code || "—")}</td>
    <td>${esc(state.lang === "zh" ? (x.label_zh || "") : (x.label_en || x.label_zh || ""))}</td>
    <td class="num">${fmt.usdFull(x.usd)}</td><td>${esc(x.partner_country)}</td></tr>`).join("");
  const html = `
    <dl class="kv">
      <dt>${tri("总额", "Total", "Tổng")}</dt><dd>${fmt.usdFull(split.total_usd)}</dd>
      <dt>${esc(T("card.export"))} / ${esc(T("card.import"))}</dt><dd>${fmt.usdFull(split.export_usd)} / ${fmt.usdFull(split.import_usd)}</dd>
      <dt>${tri("记录数", "Records", "Số bản ghi")}</dt><dd>${split.records || 0}</dd>
      <dt>B/L</dt><dd>${r.bl.n} · ${r.bl.buyers} ${esc(T("card.buyers"))}</dd>
    </dl>
    <div class="drawer-s" style="margin:6px 0 6px">${esc(T("th.chapter"))}</div>
    <table><thead><tr><th>HS</th><th class="num">USD</th><th class="num">${tri("记录", "Records", "Số bản ghi")}</th></tr></thead>
    <tbody>${hs || `<tr><td colspan="3">—</td></tr>`}</tbody></table>
    <div class="drawer-s" style="margin:16px 0 6px">${tri("金额最大的记录", "Largest records", "Bản ghi giá trị lớn nhất")}</div>
    <table><thead><tr><th>HS</th><th>${tri("名称", "Label", "Tên")}</th>
    <th class="num">USD</th><th>${tri("伙伴国", "Partner", "Đối tác")}</th></tr></thead>
    <tbody>${recs || `<tr><td colspan="4">—</td></tr>`}</tbody></table>${rulesNote()}`;
  openDrawer(T("drawer.month") + " · " + month, d.entity.name, html);
}

async function openBL(no) {
  const b = await api("/api/bl/" + encodeURIComponent(no));
  $("#bl-title").textContent = T("bl.title") + " · " + b.bl_no;
  $("#bl-sub").textContent = b.entity_name;
  const amount = b.amount_usd == null
    ? `<span class="neg">${tri("缺失", "missing", "thiếu")}</span>`
    : fmt.usdFull(b.amount_usd);
  $("#bl-body").innerHTML = `
    <dl class="kv">
      <dt>${esc(T("bl.buyer"))}</dt><dd>${esc(b.buyer_name)} · ${esc(b.city)}, ${esc(b.state)}</dd>
      <dt>${esc(T("bl.hs"))}</dt><dd>${esc(b.hs_code)}</dd>
      <dt>${esc(T("bl.desc"))}</dt><dd>${esc(b.product_desc)}</dd>
      <dt>${esc(T("bl.route"))}</dt><dd>${esc(state.lang === "zh" ? b.load_zh : (b.load_en || b.load_zh))} ${esc(b.port_loading)} →
        ${esc(state.lang === "zh" ? b.disch_zh : (b.disch_en || b.disch_zh))} ${esc(b.port_discharge)}</dd>
      <dt>${esc(T("bl.weight"))}</dt><dd>${b.weight_kg ? fmt.int(b.weight_kg) + " kg" : "—"}</dd>
      <dt>${esc(T("bl.qty"))}</dt><dd>${b.quantity ? fmt.int(b.quantity) : "—"}</dd>
      <dt>${esc(T("bl.amount"))}</dt><dd>${amount}</dd>
      <dt>${esc(T("bl.date"))}</dt><dd>${esc(b.declaration_date)}</dd>
      <dt>${esc(T("bl.type"))}</dt><dd>${esc(b.data_type)}</dd>
    </dl>
    ${b.amount_usd == null ? `<div class="note">${esc(T("bl.missing"))}</div>` : ""}`;
  $("#bl-mask").hidden = false;
}

/* ---------- entity browser ---------- */
const browse = { page: 1, size: 25, total: 0, q: "", industry: "", province: "", sort: "total_12m" };

async function openBrowse() {
  $("#browse-mask").hidden = false;
  if (!$("#bind").options.length) await loadBrowseFacets();
  browse.page = 1;
  await loadBrowse();
}

async function loadBrowseFacets() {
  const d = await api("/api/entities?size=1");
  $("#browse-count").textContent = d.total;
  $("#bind").innerHTML = `<option value="">${esc(T("browse.all"))}</option>` +
    d.industries.map((x) => `<option value="${esc(x)}">${esc(industryLabel(x))}</option>`).join("");
  $("#bprov").innerHTML = `<option value="">${esc(T("browse.all"))}</option>` +
    d.provinces.map((x) => `<option value="${esc(x)}">${esc(state.lang === "zh" ? x : state.lang === "vi" ? (PROV_VI[x] || PROV_EN[x] || x) : (PROV_EN[x] || x))}</option>`).join("");
}

async function loadBrowse() {
  const p = new URLSearchParams({
    q: browse.q, industry: browse.industry, province: browse.province,
    sort: browse.sort, page: String(browse.page), size: String(browse.size),
  });
  const d = await api("/api/entities?" + p.toString());
  browse.total = d.total;
  const pages = Math.max(1, Math.ceil(d.total / browse.size));
  $("#bpage").textContent = `${browse.page} / ${pages}`;
  $("#bprev").disabled = browse.page <= 1;
  $("#bnext").disabled = browse.page >= pages;
  $("#bhint").textContent = tri(
    `共 ${d.total} 家，点击任意一行查看画像`,
    `${d.total} entities, click a row to open its profile`,
    `Tổng ${d.total} doanh nghiệp — bấm vào một dòng để xem hồ sơ`);
  $("#browse-sub").textContent = tri(
    `全部 ${d.total} 家 · 可筛选、排序`,
    `All ${d.total} · filter and sort`,
    `Tất cả ${d.total} doanh nghiệp · lọc và sắp xếp`);
if (!d.items.length) {
    $("#browse-rows").innerHTML = `<tr><td colspan="7" class="mute" style="padding:26px 12px;text-align:center">${esc(T("browse.none"))}</td></tr>`;
    return;
  }
  $("#browse-rows").innerHTML = d.items.map((r) => `
    <tr data-id="${esc(r.id)}">
      <td><div class="nm">${esc(r.name)}</div><div class="sub">${esc(r.id)}</div></td>
      <td>${esc(industryLabel(r.industry))}</td>
      <td>${esc(state.lang === "zh" ? r.province : state.lang === "vi" ? (PROV_VI[r.province] || PROV_EN[r.province] || r.province) : (PROV_EN[r.province] || r.province))}</td>
      <td class="num">${fmt.usd(r.total_12m)}</td>
      <td class="num ${r.yoy == null ? "mute" : r.yoy >= 0 ? "pos" : "neg"}">${fmt.pct(r.yoy, true)}</td>
      <td class="num">${r.months || 0}/21</td>
      <td class="num">${r.bl ? r.bl : "—"}</td>
    </tr>`).join("");
}

function closeBrowse() { $("#browse-mask").hidden = true; }

/* ---------- wiring ---------- */
function bind() {
  $("#go").addEventListener("click", doSearch);
  $("#q").addEventListener("keydown", (e) => { if (e.key === "Enter") doSearch(); });
  $("#scenario").addEventListener("click", (e) => { const b = e.target.closest(".sc-item"); if (b) selectEntity(b.dataset.id); });
  document.querySelectorAll(".lang").forEach((b) => b.addEventListener("click", () => {
    state.lang = b.dataset.lang; applyStatic();
    if (state.data) { renderEntityCard(); renderCards(); renderHyp(); renderTab(); }
    $("#bind").innerHTML = ""; $("#bprov").innerHTML = "";
    if (!$("#browse-mask").hidden) loadBrowseFacets().then(loadBrowse);
  }));
  document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
    state.tab = b.dataset.tab; renderTab();
  }));
  document.querySelectorAll("[data-drill]").forEach((a) => a.addEventListener("click", () => openBasis(a.dataset.drill)));
  document.querySelectorAll("[data-evidence]").forEach((a) => a.addEventListener("click", () => openBasis("evidence")));
  $("#drawer-close").addEventListener("click", closeDrawer);
  $("#mask").addEventListener("click", closeDrawer);
  $("#bl-close").addEventListener("click", () => ($("#bl-mask").hidden = true));
  $("#bl-mask").addEventListener("click", (e) => { if (e.target.id === "bl-mask") $("#bl-mask").hidden = true; });

  $("#browse-open").addEventListener("click", openBrowse);
  $("#browse-close").addEventListener("click", closeBrowse);
  $("#browse-mask").addEventListener("click", (e) => { if (e.target.id === "browse-mask") closeBrowse(); });
  $("#browse-rows").addEventListener("click", (e) => {
    const tr = e.target.closest("tr[data-id]");
    if (tr) { closeBrowse(); selectEntity(tr.dataset.id); }
  });
  let t = null;
  $("#bq").addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(() => { browse.q = $("#bq").value.trim(); browse.page = 1; loadBrowse(); }, 220);
  });
  $("#bind").addEventListener("change", () => { browse.industry = $("#bind").value; browse.page = 1; loadBrowse(); });
  $("#bprov").addEventListener("change", () => { browse.province = $("#bprov").value; browse.page = 1; loadBrowse(); });
  $("#bsort").addEventListener("change", () => { browse.sort = $("#bsort").value; browse.page = 1; loadBrowse(); });
  $("#bprev").addEventListener("click", () => { if (browse.page > 1) { browse.page -= 1; loadBrowse(); } });
  $("#bnext").addEventListener("click", () => { browse.page += 1; loadBrowse(); });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { closeDrawer(); $("#bl-mask").hidden = true; closeBrowse(); }
  });
}

async function init() {
  applyStatic();
  bind();
  try {
    const m = await api("/api/meta");
    $("#asof").textContent = m.as_of;
  } catch (e) { /* keep placeholder */ }
}

init();
