/* GTI Demo 1.3 — relationship network.
 *
 * Three rings: the company at the centre, partner countries on the middle ring,
 * named counterparties on the outer ring. Buyers (export) are cyan circles with
 * the arrow pointing outward; suppliers (import) are amber diamonds with the arrow
 * pointing back at the company. Country lines are statistical aggregates and are
 * drawn thinner and without an arrowhead.
 *
 * Keeps the 1.0 interactions: drag, wheel zoom, reset, fit, resize, selection.
 */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs) => {
    const n = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v));
    return n;
  };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const trim = (s, n) => (s && s.length > n ? s.slice(0, n - 1) + "…" : (s || ""));
  const RADIUS = { center: 34, country: 13, buyer: 9, supplier: 11 };

  function render(host, data, opts) {
    const T = opts.T, label = opts.label, money = opts.money;
    host.innerHTML = "";
    const hostBox = () => ({ w: host.clientWidth || 900, h: host.clientHeight || 620 });
    let { w, h } = hostBox();

    const svg = el("svg", { class: "net-svg", viewBox: `0 0 ${w} ${h}` });
    const defs = el("defs");
    [["arrow-export", "#0aa3b8"], ["arrow-import", "#c07b1b"], ["arrow-country", "#7f97ad"]]
      .forEach(([id, color]) => {
        const m = el("marker", {
          id, viewBox: "0 0 10 10", refX: "9", refY: "5",
          markerUnits: "userSpaceOnUse", markerWidth: "9", markerHeight: "9",
          orient: "auto-start-reverse",
        });
        m.appendChild(el("path", { d: "M 0 0 L 10 5 L 0 10 z", fill: color }));
        defs.appendChild(m);
      });
    svg.appendChild(defs);
    const view = el("g", { class: "viewport" });
    svg.appendChild(view);
    host.appendChild(svg);

    const state = { k: 1, x: w / 2, y: h / 2, sel: null, drag: null };
    const apply = () => view.setAttribute("transform", `translate(${state.x},${state.y}) scale(${state.k})`);

    const partners = (data.partners || []).slice(0, 12);
    const buyers = (data.buyers || []).slice(0, 24);
    const suppliers = (data.suppliers || []).slice(0, 24);
    const total = partners.reduce((s, p) => s + (p.usd || 0), 0) || 1;
    const maxNamed = Math.max(...buyers.concat(suppliers).map((n) => n.usd || 0), 1);

    /* ---- layout ---- */
    const nodes = [];
    const center = { id: "center", kind: "center", x: 0, y: 0, data: data.center || {} };
    nodes.push(center);

    const byCountry = {};
    let acc = 0;
    partners.forEach((p) => {
      const share = (p.usd || 0) / total;
      const mid = acc + share / 2;
      acc += share;
      const ang = -Math.PI / 2 + mid * Math.PI * 2;
      const node = { id: "c:" + p.code, kind: "country", data: p, ang,
        x: Math.cos(ang) * 200, y: Math.sin(ang) * 200 };
      byCountry[p.code] = node;
      nodes.push(node);
    });

    // named counterparties: buyers slightly clockwise of their country, suppliers
    // slightly counter-clockwise, so two parties in the same country never overlap
    const rings = { buyer: 0, supplier: 0 };
    buyers.forEach((b) => {
      const parent = byCountry[b.country_code];
      const base = parent ? parent.ang : -Math.PI / 2 + (rings.buyer * 0.5);
      const ang = base - 0.10 - (rings.buyer % 3) * 0.07;
      rings.buyer += 1;
      const r = 300 + (rings.buyer % 2) * 26;
      nodes.push({ id: "b:" + b.buyer_id, kind: "buyer", data: b,
        parent: parent ? parent.id : null, ang,
        x: Math.cos(ang) * r, y: Math.sin(ang) * r });
    });
    suppliers.forEach((s) => {
      const parent = byCountry[s.code];
      const base = parent ? parent.ang : -Math.PI / 2 + 0.4 + rings.supplier * 0.5;
      const ang = base + 0.16 + (rings.supplier % 3) * 0.07;
      rings.supplier += 1;
      const r = 292 + (rings.supplier % 2) * 26;
      nodes.push({ id: "s:" + s.uid, kind: "supplier", data: s,
        parent: parent ? parent.id : null, ang,
        x: Math.cos(ang) * r, y: Math.sin(ang) * r });
    });

    /* ---- edges ---- */
    const edges = [];
    partners.forEach((p) => {
      edges.push({ kind: "country", a: center, b: byCountry[p.code], value: p.usd || 0,
                   direction: p.direction, data: p, dashed: false,
                   evidence: "customs_aggregate" });
    });
    suppliers.forEach((s) => {
      const node = nodes.find((n) => n.id === "s:" + s.uid);
      if (node) edges.push({ kind: "supplier", a: node, b: center, value: s.usd || 0,
                             direction: "import", data: s, dashed: false,
                             evidence: "customs_import" });
    });
    buyers.forEach((b) => {
      const node = nodes.find((n) => n.id === "b:" + b.buyer_id);
      if (node) edges.push({ kind: "buyer", a: center, b: node, value: b.usd || 0,
                             direction: "export", data: b, dashed: true,
                             evidence: "bill_of_lading" });
    });

    const offset = (from, to, r1, r2) => {
      const dx = to.x - from.x, dy = to.y - from.y;
      const len = Math.hypot(dx, dy) || 1;
      const ux = dx / len, uy = dy / len;
      return { x1: from.x + ux * r1, y1: from.y + uy * r1,
               x2: to.x - ux * r2, y2: to.y - uy * r2 };
    };

    const maxEdge = Math.max(...edges.map((e) => e.value), 1);
    const edgeEls = [];
    edges.forEach((e) => {
      const wdt = 0.8 + 3.2 * Math.sqrt(e.value / maxEdge);
      const r1 = RADIUS[e.a.kind === "center" ? "center" : e.a.kind];
      const r2 = RADIUS[e.b.kind === "center" ? "center" : e.b.kind];
      const p = offset(e.a, e.b, r1 + 2, r2 + 4);
      const cls = "edge edge-" + e.kind + (e.kind === "country" ? " agg" : "");
      const line = el("line", {
        x1: p.x1, y1: p.y1, x2: p.x2, y2: p.y2, class: cls,
        "stroke-width": wdt.toFixed(2),
        "stroke-dasharray": e.dashed ? "4 3" : "0",
        "marker-end": e.kind === "buyer" ? "url(#arrow-export)"
          : e.kind === "supplier" ? "url(#arrow-import)" : "",
      });
      const tip = el("title");
      tip.textContent = e.kind === "country"
        ? `${label(e.data)} · ${money(e.value)}`
        : `${e.data.name} · ${money(e.value)}`;
      line.appendChild(tip);
      line.addEventListener("click", (ev) => {
        ev.stopPropagation();
        select(null);
        highlightEdge(line);
        opts.onSelect({ type: "edge", edge: e });
      });
      view.appendChild(line);
      edgeEls.push(line);
    });

    function highlightEdge(line) {
      edgeEls.forEach((l) => l.classList.toggle("sel", l === line));
    }

    /* ---- nodes ---- */
    const nodeEls = new Map();
    nodes.forEach((n) => {
      const g = el("g", { class: "node " + n.kind, "data-id": n.id });
      if (n.kind === "center") {
        g.appendChild(el("circle", { cx: n.x, cy: n.y, r: RADIUS.center }));
      } else if (n.kind === "country") {
        g.appendChild(el("circle", { cx: n.x, cy: n.y, r: RADIUS.country }));
      } else if (n.kind === "supplier") {
        const s = RADIUS.supplier;
        g.appendChild(el("rect", { x: n.x - s, y: n.y - s, width: s * 2, height: s * 2,
          rx: 3, transform: `rotate(45 ${n.x} ${n.y})` }));
      } else {
        const share = (n.data.usd || 0) / maxNamed;
        const r = 6 + 7 * Math.sqrt(share);
        g.appendChild(el("circle", { cx: n.x, cy: n.y, r }));
      }
      if (n.kind === "center") {
        const t = el("text", { x: n.x, y: n.y + 34 + 22, "text-anchor": "middle",
          style: "font-size:12.5px;font-weight:700;fill:#0d1b2a" });
        t.textContent = trim(n.data.name || "", 26);
        g.appendChild(t);
        const sub = el("text", { x: n.x, y: n.y + 34 + 40, "text-anchor": "middle",
          style: "font-size:10.5px;fill:#8fa2b6" });
        sub.textContent = (n.data.total_usd || 0) > 0 ? money(n.data.total_usd) : "—";
        g.appendChild(sub);
      } else if (n.kind === "country") {
        const t = el("text", { x: n.x, y: n.y - RADIUS.country - 7, "text-anchor": "middle",
          class: "lab lab-country" });
        t.textContent = n.data.code;
        g.appendChild(t);
      } else {
        // named counterparty: label pushed outward along the radius so the line stays clear
        const outward = n.x >= 0 ? 1 : -1;
        const anchor = n.x >= 0 ? "start" : "end";
        const t = el("text", {
          x: n.x + outward * (n.kind === "supplier" ? 18 : 13),
          y: n.y + 4, "text-anchor": anchor, class: "lab lab-" + n.kind,
        });
        t.textContent = trim(n.data.name || "", 20);
        g.appendChild(t);
      }
      const tip = el("title");
      tip.textContent = n.kind === "center" ? (n.data.name || "")
        : n.kind === "country" ? `${label(n.data)} · ${money(n.data.usd)}`
          : `${n.data.name} · ${money(n.data.usd)}`;
      g.appendChild(tip);
      g.addEventListener("click", (ev) => {
        ev.stopPropagation();
        highlightEdge(null);
        select(n);
        opts.onSelect({ type: n.kind, node: n });
      });
      view.appendChild(g);
      nodeEls.set(n.id, g);
    });

    function select(node) {
      state.sel = node ? node.id : null;
      nodeEls.forEach((g, id) => g.classList.toggle("sel", id === state.sel));
      if (!node) nodeEls.forEach((g) => g.classList.remove("sel"));
    }

    /* ---- pan & zoom ---- */
    apply();
    svg.addEventListener("pointerdown", (ev) => {
      if (ev.target.closest(".node")) return;
      state.drag = { x: ev.clientX, y: ev.clientY, ox: state.x, oy: state.y };
      svg.classList.add("dragging");
      svg.setPointerCapture(ev.pointerId);
    });
    svg.addEventListener("pointermove", (ev) => {
      if (!state.drag) return;
      state.x = state.drag.ox + (ev.clientX - state.drag.x);
      state.y = state.drag.oy + (ev.clientY - state.drag.y);
      apply();
    });
    const endDrag = () => { state.drag = null; svg.classList.remove("dragging"); };
    svg.addEventListener("pointerup", endDrag);
    svg.addEventListener("pointercancel", endDrag);

    svg.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const box = svg.getBoundingClientRect();
      const mx = ev.clientX - box.left, my = ev.clientY - box.top;
      const prev = state.k;
      state.k = clamp(state.k * (ev.deltaY < 0 ? 1.12 : 0.89), 0.45, 2.4);
      const scale = state.k / prev;
      state.x = mx - (mx - state.x) * scale;
      state.y = my - (my - state.y) * scale;
      apply();
    }, { passive: false });

    const zoom = (factor) => {
      const prev = state.k;
      state.k = clamp(state.k * factor, 0.45, 2.4);
      const scale = state.k / prev;
      state.x = w / 2 - (w / 2 - state.x) * scale;
      state.y = h / 2 - (h / 2 - state.y) * scale;
      apply();
    };

    const api = {
      zoomIn: () => zoom(1.2),
      zoomOut: () => zoom(0.83),
      reset: () => {
        state.k = 1; state.x = w / 2; state.y = h / 2; apply();
        select(null); highlightEdge(null);
        opts.onSelect({ type: "center" });
      },
      fit: () => {
        const pad = 128;
        const xs = nodes.map((n) => n.x), ys = nodes.map((n) => n.y);
        const minX = Math.min(...xs) - pad, maxX = Math.max(...xs) + pad;
        const minY = Math.min(...ys) - pad, maxY = Math.max(...ys) + pad;
        const k = Math.min(w / (maxX - minX), h / (maxY - minY), 2.0);
        state.k = k;
        state.x = w / 2 - ((minX + maxX) / 2) * k;
        state.y = h / 2 - ((minY + maxY) / 2) * k;
        apply();
      },
    };

    const btnIn = host.parentElement.querySelector("#net-in");
    const btnOut = host.parentElement.querySelector("#net-out");
    const btnReset = host.parentElement.querySelector("#net-reset");
    if (btnIn) btnIn.addEventListener("click", api.zoomIn);
    if (btnOut) btnOut.addEventListener("click", api.zoomOut);
    if (btnReset) btnReset.addEventListener("click", api.reset);

    api.fit();

    if (!partners.length && !buyers.length && !suppliers.length) {
      const note = document.createElement("div");
      note.className = "gap-note";
      note.style.cssText = "position:absolute;left:50%;top:76%;transform:translate(-50%,-50%);max-width:420px;text-align:center;color:#4a6076;font-size:13px;line-height:1.6";
      note.textContent = T("net.empty");
      host.appendChild(note);
    }

    const onResize = () => {
      const box = hostBox();
      if (Math.abs(box.w - w) < 4 && Math.abs(box.h - h) < 4) return;
      w = box.w; h = box.h;
      svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
      api.fit();
    };
    if (window.ResizeObserver) new ResizeObserver(onResize).observe(host);
  }

  window.Graph = { render };
})();
