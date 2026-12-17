/* GTI viewer: market intelligence renderer (extracted from app.js, D2) */
window.GTIViewer = {
  render: async function (host, uid, ctx) {
    const { T, esc, money, pct, num, get, label, state, Charts } = ctx;
  host.addEventListener("click", (e) => {
    const tr = e.target.closest(".opp-row");
    if (tr && tr.dataset.uid) location.hash = "#/opportunities/" + tr.dataset.uid;
  }, { once: false });
  host.innerHTML = `<div class="card"><div class="empty">${esc(T("common.loading"))}</div></div>`;
  let peers, ws, opp, adv;
  try {
    const out = await Promise.all([
      get(`/entities/${uid}/product-peers`),
      get(`/entities/${uid}/market-whitespace`),
      get(`/entities/${uid}/opportunities-v2`),
      get(`/entities/${uid}/advisor?task=executive_brief`),
      get(`/intelligence/${uid}?months=18`),
    ]);
    peers = out[0]; ws = out[1]; opp = out[2]; adv = out[3]; window.__intel = out[4];
  } catch (err) {
    host.addEventListener("click", (e) => {
    const tr = e.target.closest(".opp-row");
    if (tr && tr.dataset.uid) location.hash = "#/opportunities/" + tr.dataset.uid;
  }, { once: false });
  host.innerHTML = `<div class="card"><div class="empty">${esc(T("mi.error"))}</div></div>`;
    return;
  }
  if (!(peers.products || []).length) {
    host.addEventListener("click", (e) => {
    const tr = e.target.closest(".opp-row");
    if (tr && tr.dataset.uid) location.hash = "#/opportunities/" + tr.dataset.uid;
  }, { once: false });
  host.innerHTML = `<div class="card"><div class="card-head"><div><h3>${esc(T("mi.title"))}</h3></div></div>
      <div class="empty">${esc(T("mi.no_trade"))}</div></div>`;
    return;
  }
  const prods = (peers.products || []).map((p) => `<tr>
      <td class="mono">${esc(p.hs6)}</td>
      <td class="num">${esc(money(p.own_usd))}</td>
      <td class="num">${esc(num(p.levels.hs6))}</td>
      <td class="num">${esc(num(p.levels.hs4))}</td>
      <td class="num">${esc(num(p.levels.hs2))}</td>
      <td class="num">${esc(num(p.levels.industry))}</td>
    </tr>`).join("");
  const wsRows = (ws.markets || []).slice(0, 5).map((m) => `<tr>
      <td><b>${esc(m.market)}</b></td>
      <td><span class="tag">${esc(T("mi.ev." + m.evidence))}</span></td>
      <td class="num">${esc(num(m.peer_count))}</td>
      <td class="num">${esc(money(m.peer_usd))}</td>
      <td class="num">${m.demand_usd ? esc(money(m.demand_usd)) : "—"}</td>
    </tr>`).join("");
  const _seenOpp = new Set();
  const _uniqOpp = (opp.opportunities || []).filter((o) => {
    const k = (o.opportunity_type || "") + "|" + (o.target_market || "");
    if (_seenOpp.has(k)) return false;
    _seenOpp.add(k);
    return true;
  });
  const oppRows = _uniqOpp.slice(0, 5).map((o) => `<tr class="opp-row" data-uid="${esc(uid)}" title="${esc(T("opp.open"))}" style="cursor:pointer">
      <td>${esc(T("opp6.type." + o.opportunity_type))}</td>
      <td>${esc(o.target_market || "—")}</td>
      <td class="num">${esc(o.opportunity_score)}</td>
      <td><span class="conf ${esc(o.confidence_band)}">${esc(o.confidence_band)}</span></td>
      <td class="num">${o.estimated_value ? esc(money(o.estimated_value)) : "—"}</td>
    </tr>`).join("");
  const intel = window.__intel || {};
  const buyerRows = (intel.markets || []).filter((m) => m.buyer_evidence).slice(0, 6).map((m) => {
    const ev = m.buyer_evidence;
    return `<tr>
      <td><b>${esc(m.market)}</b></td>
      <td><span class="tag ${ev.evidence_type === "observed_customer" ? "ok" : ev.evidence_type === "market_sample" ? "warn" : ""}">${esc(T("mi.evtype." + ev.evidence_type))}</span></td>
      <td class="num">${esc(num(ev.observed_customers))}</td>
      <td class="num">${esc(num(ev.market_sample_buyers))}</td>
      <td class="num">${esc(num(ev.departed_customers))}</td>
    </tr>`;
  }).join("");
  const sections = (adv.sections || []).map((sec) => `<div class="layer">
      <div class="lay-h">${esc(sec.key ? T("adv.sec." + sec.key) : sec.title)}</div>
      <ul>${sec.lines.map((l) => (l.indexOf(".") > 0 && l.indexOf(" ") < 0 ? T(l) : l)).map((x) => window.GEI_NEUTRAL ? window.GEI_NEUTRAL.text(x) : x).filter(Boolean).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    </div>`).join("");
  host.addEventListener("click", (e) => {
    const tr = e.target.closest(".opp-row");
    if (tr && tr.dataset.uid) location.hash = "#/opportunities/" + tr.dataset.uid;
  }, { once: false });
  host.innerHTML = `
    ${buyerRows ? `<div class="card">
      <div class="card-head"><div><h3>${esc(T("mi.buyers.title"))}</h3>
        <div class="sub">${esc(T("mi.buyers.sub"))}</div></div></div>
      <div class="table-wrap"><table><thead><tr>
        <th>${esc(T("mi.col.market"))}</th><th>${esc(T("mi.col.evidence"))}</th>
        <th class="num">${esc(T("mi.col.observed"))}</th><th class="num">${esc(T("mi.col.sample"))}</th>
        <th class="num">${esc(T("mi.col.departed"))}</th>
      </tr></thead><tbody>${buyerRows}</tbody></table></div></div>` : ""}
    <div class="card">
      <div class="card-head"><div><h3>${esc(T("mi.title"))}</h3>
        <div class="sub">${esc(T("mi.sub"))}</div></div>
        <span class="mute">${esc(T("mi.window", { n: (peers.window && peers.window.months) || peers.window_months || 18 }))}</span></div>
      <div class="table-wrap"><table><thead><tr>
        <th>HS6</th><th>${esc(T("mi.own"))}</th><th>${esc(T("mi.peer_hs6"))}</th><th>HS4</th><th>HS2</th><th>${esc(T("mi.industry"))}</th>
      </tr></thead><tbody>${prods}</tbody></table></div>
    </div>
    <div class="card">
      <div class="card-head"><div><h3>${esc(T("mi.whitespace"))}</h3>
        <div class="sub">${esc(T("mi.ws.note"))}</div></div></div>
      <div class="table-wrap"><table><thead><tr>
        <th>${esc(T("mi.market"))}</th><th>${esc(T("mi.evidence"))}</th><th>${esc(T("mi.peers"))}</th>
        <th>${esc(T("mi.peer_usd"))}</th><th>${esc(T("mi.demand"))}</th>
      </tr></thead><tbody>${wsRows}</tbody></table></div>
    </div>
    <div class="card">
      <div class="card-head"><div><h3>${esc(T("mi.opps"))}</h3>
        <div class="sub">${esc(opp.rule_version || "")}</div></div></div>
      <div class="table-wrap"><table><thead><tr>
        <th>${esc(T("mi.type"))}</th><th>${esc(T("mi.market"))}</th><th>${esc(T("mi.score"))}</th>
        <th>${esc(T("mi.confidence"))}</th><th>${esc(T("mi.value"))}</th>
      </tr></thead><tbody>${oppRows}</tbody></table></div>
    </div>
    <div class="card">
      <div class="card-head"><div><h3>${esc(T("mi.advisor"))}</h3>
        <div class="sub">${esc(adv.llm_used ? "LLM" : T("mi.deterministic"))}</div></div></div>
      <div class="layers">${sections}</div>
    </div>`;
  },
};
