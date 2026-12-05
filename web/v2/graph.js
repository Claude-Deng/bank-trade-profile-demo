/* GTI Demo — relationship network.
 *
 * Centre = the company, middle ring = partner countries, outer ring = named
 * buyers (export, cyan, dashed) and suppliers (import, amber diamonds).
 *
 * 3.3.1: nodes are now draggable and settle with a small force simulation, so
 * overlapping labels separate on their own instead of sitting on top of each other.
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
  const R_COUNTRY = 196;
  const R_NAMED = 300;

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

    const state = { k: 1, x: w / 2, y: h / 2, sel: null, pan: null, node: null };
    const apply = () => view.setAttribute("transform", `translate(${state.x},${state.y}) scale(${state.k})`);

    const partners = (data.partners || []).slice(0, 12);
    const buyers = (data.buyers || []).slice(0, 24);
    const suppliers = (data.suppliers || []).slice(0, 24);
    const total = partners.reduce((s, p) => s + (p.usd || 0), 0) || 1;
    const maxNamed = Math.max(...buyers.concat(suppliers).map((n) => n.usd || 0), 1);

    /* ---- seed positions: angular order by value, like a sunburst ---- */
    const nodes = [];
    const center = { id: "center", kind: "center", x: 0, y: 0, vx: 0, vy: 0, data: data.center || {} };
    nodes.push(center);

    const byCountry = {};
    let acc = 0;
    partners.forEach((p) => {
      const share = (p.usd || 0) / total;
      const mid = acc + share / 2;
      acc += share;
      const ang = -Math.PI / 2 + mid * Math.PI * 2;
      const node = { id: "c:" + p.code, kind: "country", data: p, ang,
        x: Math.cos(ang) * R_COUNTRY, y: Math.sin(ang) * R_COUNTRY, vx: 0, vy: 0 };
      byCountry[p.code] = node;
      nodes.push(node);
    });

    const rings = { buyer: 0, supplier: 0 };
    buyers.forEach((b) => {
      const parent = byCountry[b.country_code];
      const base = parent ? parent.ang : -Math.PI / 2 + rings.buyer * 0.5;
      const ang = base - 0.10 - (rings.buyer % 3) * 0.07;
      rings.buyer += 1;
      const r = R_NAMED - 8 + (rings.buyer % 2) * 26;
      nodes.push({ id: "b:" + b.buyer_id, kind: "buyer", data: b,
        parent: parent ? parent.id : null, ang,
        x: Math.cos(ang) * r, y: Math.sin(ang) * r, vx: 0, vy: 0 });
    });
    suppliers.forEach((s) => {
      const parent = byCountry[s.code];
      const base = parent ? parent.ang : -Math.PI / 2 + 0.4 + rings.supplier * 0.5;
      const ang = base + 0.16 + (rings.supplier % 3) * 0.07;
      rings.supplier += 1;
      const r = R_NAMED - 16 + (rings.supplier % 2) * 26;
      nodes.push({ id: "s:" + s.uid, kind: "supplier", data: s,
        parent: parent ? parent.id : null, ang,
        x: Math.cos(ang) * r, y: Math.sin(ang) * r, vx: 0, vy: 0 });
    });

    /* ---- force simulation ---- */
    const named = nodes.filter((n) => n.kind !== "center");
    function simulate(steps, strength = 1) {
      for (let s = 0; s < steps; s++) {
        const dt = 0.5 * strength * (1 - s / (steps * 1.35));
        for (let i = 0; i < named.length; i++) {
          const a = named[i];
          // radial spring keeps the two rings readable
          const d = Math.hypot(a.x, a.y) || 1;
          const target = a.kind === "country" ? R_COUNTRY : R_NAMED;
          const rf = (d - target) * 0.035 * dt;
          a.vx -= (a.x / d) * rf;
          a.vy -= (a.y / d) * rf;
          // pairwise repulsion: this is what removes the overlap
          for (let j = i + 1; j < named.length; j++) {
            const b = named[j];
            let dx = b.x - a.x, dy = b.y - a.y;
            let dist = Math.hypot(dx, dy) || 0.01;
            const min = a.kind === "country" && b.kind === "country" ? 54 : 74;
            if (dist < min * 2.6) {
              const push = (min * min) / (dist * dist) * (a.kind === "country" ? 260 : 620);
              dx /= dist; dy /= dist;
              a.vx -= dx * push * dt; a.vy -= dy * push * dt;
              b.vx += dx * push * dt; b.vy += dy * push * dt;
            }
          }
        }
        named.forEach((n) => {
          n.vx *= 0.72; n.vy *= 0.72;
          n.x += n.vx * dt; n.y += n.vy * dt;
          const d = Math.hypot(n.x, n.y) || 1;
          const cap = n.kind === "country" ? R_COUNTRY + 26 : R_NAMED + 40;
          if (d > cap) { n.x = (n.x / d) * cap; n.y = (n.y / d) * cap; }
        });
      }
    }
    simulate(220);
    // final relaxation: hard separation pass so no two labels start stacked
    for (let pass = 0; pass < 60; pass++) {
      let moved = false;
      for (let i = 0; i < named.length; i++) {
        for (let j = i + 1; j < named.length; j++) {
          const a = named[i], b = named[j];
          const dx = b.x - a.x, dy = b.y - a.y;
          const dist = Math.hypot(dx, dy) || 0.01;
          const min = a.kind === "country" && b.kind === "country" ? 50 : 68;
          if (dist < min) {
            const shift = (min - dist) / 2 + 0.5;
            const ux = dx / dist, uy = dy / dist;
            a.x -= ux * shift; a.y -= uy * shift;
            b.x += ux * shift; b.y += uy * shift;
            moved = true;
          }
        }
      }
      if (!moved) break;
    }

    /* ---- edges ---- */
    const edges = [];
    partners.forEach((p) => {
      edges.push({ kind: "country", a: center, b: byCountry[p.code], value: p.usd || 0,
                   direction: p.direction, data: p, dashed: false, evidence: "customs_aggregate" });
    });
    suppliers.forEach((s) => {
      const node = nodes.find((n) => n.id === "s:" + s.uid);
      if (node) edges.push({ kind: "supplier", a: node, b: center, value: s.usd || 0,
                             direction: "import", data: s, dashed: false, evidence: "customs_import" });
    });
    buyers.forEach((b) => {
      const node = nodes.find((n) => n.id === "b:" + b.buyer_id);
      if (node) edges.push({ kind: "buyer", a: center, b: node, value: b.usd || 0,
                             direction: "export", data: b, dashed: true, evidence: "bill_of_lading" });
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
      const cls = "edge edge-" + e.kind + (e.kind === "country" ? " agg" : "");
      const line = el("line", {
        class: cls, "stroke-width": wdt.toFixed(2),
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
      e._line = line;
      e._w = wdt;
      edgeEls.push(line);
    });

    function paintEdge(e) {
      const r1 = RADIUS[e.a.kind] || 14;
      const r2 = RADIUS[e.b.kind] || 14;
      const p = offset(e.a, e.b, r1 + 2, r2 + 4);
      e._line.setAttribute("x1", p.x1); e._line.setAttribute("y1", p.y1);
      e._line.setAttribute("x2", p.x2); e._line.setAttribute("y2", p.y2);
    }

    /* ---- nodes ---- */
    const nodeEls = new Map();
    nodes.forEach((n) => {
      const g = el("g", { class: "node " + n.kind, "data-id": n.id });
      let shape;
      if (n.kind === "center") {
        shape = el("circle", { r: RADIUS.center });
      } else if (n.kind === "country") {
        const share = (n.data.usd || 0) / total;
        n._share = share;
        shape = el("circle", { r: 8 + 9 * Math.sqrt(share) });
      } else if (n.kind === "supplier") {
        const s = RADIUS.supplier;
        shape = el("rect", { x: -s, y: -s, width: s * 2, height: s * 2, rx: 3 });
      } else {
        const share = (n.data.usd || 0) / maxNamed;
        shape = el("circle", { r: 6 + 7 * Math.sqrt(share) });
      }
      g.appendChild(shape);

      let text = null, sub = null;
      if (n.kind === "center") {
        text = el("text", { y: RADIUS.center + 52, "text-anchor": "middle",
          style: "font-size:12.5px;font-weight:700;fill:#0d1b2a" });
        text.textContent = trim(n.data.name || "", 26);
        g.appendChild(text);
        sub = el("text", { y: RADIUS.center + 68, "text-anchor": "middle",
          style: "font-size:10.5px;fill:#8fa2b6" });
        sub.textContent = (n.data.total_usd || 0) > 0 ? money(n.data.total_usd) : "—";
        g.appendChild(sub);
      } else if (n.kind === "country") {
        const r = 8 + 9 * Math.sqrt(n._share || 0);
        text = el("text", { y: -r - 7, "text-anchor": "middle", class: "lab lab-country" });
        text.textContent = n.data.code;
        g.appendChild(text);
        sub = el("text", { y: r + 13, "text-anchor": "middle", class: "lab lab-sub" });
        sub.textContent = Math.round((n._share || 0) * 100) + "%";
        g.appendChild(sub);
      } else {
        text = el("text", { x: 13, y: 4, "text-anchor": "start", class: "lab lab-" + n.kind });
        text.textContent = trim(n.data.name || "", 20);
        g.appendChild(text);
      }

      const tip = el("title");
      tip.textContent = n.kind === "center" ? (n.data.name || "")
        : n.kind === "country" ? `${label(n.data)} · ${money(n.data.usd)}`
          : `${n.data.name} · ${money(n.data.usd)}`;
      g.appendChild(tip);

      n._g = g; n._shape = shape; n._text = text; n._sub = sub;

      g.addEventListener("click", (ev) => {
        if (n._dragged) { n._dragged = false; return; }
        ev.stopPropagation();
        highlightEdge(null);
        select(n);
        opts.onSelect({ type: n.kind, node: n });
      });

      g.addEventListener("pointerdown", (ev) => {
        ev.stopPropagation();
        startNodeDrag(n, ev);
      });

      view.appendChild(g);
      nodeEls.set(n.id, g);
    });

    function paintNode(n) {
      n._g.setAttribute("transform", `translate(${n.x},${n.y})`);
      if (n.kind === "supplier") {
        n._shape.setAttribute("transform", "rotate(45 0 0)");
      }
      if (n._sub && n.kind === "country") {
        const r = 8 + 9 * Math.sqrt(n._share || 0);
        n._sub.setAttribute("y", r + 13);
      }
      if (n._text && n.kind !== "center" && n.kind !== "country") {
        const side = n.x >= 0 ? 1 : -1;
        n._text.setAttribute("x", side * (n.kind === "supplier" ? 18 : 13));
        n._text.setAttribute("text-anchor", side >= 0 ? "start" : "end");
      }
    }

    function layout() {
      nodes.forEach(paintNode);
      edges.forEach(paintEdge);
    }
    layout();

    function select(node) {
      state.sel = node ? node.id : null;
      nodeEls.forEach((g, id) => g.classList.toggle("sel", id === state.sel));
      if (!node) nodeEls.forEach((g) => g.classList.remove("sel"));
    }
    function highlightEdge(line) {
      edgeEls.forEach((l) => l.classList.toggle("sel", l === line));
    }

    /* ---- node dragging ---- */
    const toWorld = (ev) => {
      const box = svg.getBoundingClientRect();
      return { x: (ev.clientX - box.left - state.x) / state.k,
               y: (ev.clientY - box.top - state.y) / state.k };
    };

    function startNodeDrag(n, ev) {
      if (n.kind === "center") return;
      state.node = n;
      n._dragged = true;
      n._g.classList.add("dragging-node");
      svg.setPointerCapture(ev.pointerId);
      const move = (e2) => {
        const p = toWorld(e2);
        const d = Math.hypot(p.x, p.y) || 1;
        const cap = n.kind === "country" ? R_COUNTRY + 60 : R_NAMED + 90;
        n.x = (p.x / d) * Math.min(d, cap);
        n.y = (p.y / d) * Math.min(d, cap);
        layout();
      };
      const up = () => {
        n._g.classList.remove("dragging-node");
        state.node = null;
        svg.removeEventListener("pointermove", move);
        svg.removeEventListener("pointerup", up);
        svg.removeEventListener("pointercancel", up);
        layout();
        if (overflowing()) api.fit();   // only zoom out when the drag pushed a node out of view
        setTimeout(() => { n._dragged = false; }, 0);
      };
      svg.addEventListener("pointermove", move);
      svg.addEventListener("pointerup", up);
      svg.addEventListener("pointercancel", up);
    }

    /* ---- pan & zoom ---- */
    apply();
    svg.addEventListener("pointerdown", (ev) => {
      if (ev.target.closest(".node")) return;
      state.pan = { x: ev.clientX, y: ev.clientY, ox: state.x, oy: state.y };
      svg.classList.add("dragging");
      svg.setPointerCapture(ev.pointerId);
    });
    svg.addEventListener("pointermove", (ev) => {
      if (!state.pan || state.node) return;
      state.x = state.pan.ox + (ev.clientX - state.pan.x);
      state.y = state.pan.oy + (ev.clientY - state.pan.y);
      apply();
    });
    const endPan = () => { state.pan = null; svg.classList.remove("dragging"); };
    svg.addEventListener("pointerup", endPan);
    svg.addEventListener("pointercancel", endPan);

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

    const overflowing = () => {
      const m = 34, bottom = 88;
      return nodes.some((n) => {
        const sx = n.x * state.k + state.x;
        const sy = n.y * state.k + state.y;
        return sx < m || sx > w - m || sy < m || sy > h - bottom;
      });
    };

    const api = {
      zoomIn: () => zoom(1.2),
      zoomOut: () => zoom(0.83),
      reset: () => {
        simulate(120, 0.6);
        layout();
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
