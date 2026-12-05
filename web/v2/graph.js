/* GTI Demo 1.0 — relationship network (radial layout, drag/zoom/select). */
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

  function render(host, data, opts) {
    const T = opts.T, label = opts.label, money = opts.money;
    host.innerHTML = "";
    const hostBox = () => ({ w: host.clientWidth || 900, h: host.clientHeight || 620 });
    let { w, h } = hostBox();

    const svg = el("svg", { class: "net-svg", viewBox: `0 0 ${w} ${h}` });
    const view = el("g", { class: "viewport" });
    svg.appendChild(view);
    host.appendChild(svg);

    const state = { k: 1, x: w / 2, y: h / 2, sel: null, drag: null };
    const apply = () => view.setAttribute("transform", `translate(${state.x},${state.y}) scale(${state.k})`);

    const partners = (data.partners || []).slice(0, 12);
    const buyers = (data.buyers || []).slice(0, 26);
    const total = partners.reduce((s, p) => s + (p.usd || 0), 0) || 1;

    /* ---- layout ---- */
    const nodes = [];
    const center = { id: "center", kind: "center", x: 0, y: 0, data: data.center || {} };
    nodes.push(center);

    let acc = 0;
    const byCountry = {};
    partners.forEach((p, i) => {
      const share = (p.usd || 0) / total;
      const mid = acc + share / 2;
      acc += share;
      const ang = -Math.PI / 2 + mid * Math.PI * 2;
      const r = 210;
      const node = {
        id: "c:" + p.code, kind: "country", data: p, ang,
        x: Math.cos(ang) * r, y: Math.sin(ang) * r,
      };
      byCountry[p.code] = node;
      nodes.push(node);
    });

    buyers.forEach((b, i) => {
      const parent = byCountry[b.country_code];
      const base = parent ? parent.ang : -Math.PI / 2 + (i / Math.max(1, buyers.length)) * Math.PI * 2;
      const jitter = ((i % 3) - 1) * 0.16;
      const ang = base + jitter;
      const r = 330 + ((i * 37) % 60);
      nodes.push({
        id: "b:" + (b.name || i), kind: "buyer", data: b, parent: parent ? parent.id : null,
        x: Math.cos(ang) * r, y: Math.sin(ang) * r,
      });
    });

    /* ---- edges ---- */
    const edges = [];
    partners.forEach((p) => {
      edges.push({ a: center, b: byCountry[p.code], value: p.usd || 0, kind: "trade" });
    });
    nodes.filter((n) => n.kind === "buyer").forEach((n) => {
      const parent = nodes.find((m) => m.id === n.parent);
      if (parent) edges.push({ a: parent, b: n, value: n.data.usd || 0, kind: "bl" });
    });

    const maxEdge = Math.max(...edges.map((e) => e.value), 1);
    const edgeEls = edges.map((e) => {
      const wdt = 0.8 + 5 * Math.sqrt(e.value / maxEdge);
      const line = el("line", {
        x1: e.a.x, y1: e.a.y, x2: e.b.x, y2: e.b.y, class: "edge",
        "stroke-width": wdt.toFixed(2), "stroke-dasharray": e.kind === "bl" ? "3 3" : "0",
      });
      line.addEventListener("click", (ev) => {
        ev.stopPropagation();
        select(e.b, "edge");
        opts.onSelect({ type: "country", node: e.b, edge: e });
      });
      view.appendChild(line);
      return line;
    });

    const nodeEls = new Map();
    nodes.forEach((n) => {
      const g = el("g", { class: "node " + n.kind });
      const r = n.kind === "center" ? 30 : n.kind === "country" ? 13 : 7;
      g.appendChild(el("circle", { cx: n.x, cy: n.y, r }));
      const t = el("text", {
        x: n.x, y: n.y + (n.kind === "center" ? r + 20 : r + 13),
        "text-anchor": "middle",
        style: n.kind === "center" ? "font-size:12.5px;font-weight:700;fill:#0d1b2a" : "",
      });
      t.textContent = n.kind === "center" ? trim((data.center.name || ""), 22)
        : n.kind === "country" ? n.data.code : trim(n.data.name || "", 14);
      g.appendChild(t);
      if (n.kind === "center") {
        const sub = el("text", {
          x: n.x, y: n.y + r + 38, "text-anchor": "middle", style: "font-size:10.5px;fill:#8fa2b6",
        });
        sub.textContent = money((data.center || {}).total_usd);
        g.appendChild(sub);
      }
      g.addEventListener("click", (ev) => {
        ev.stopPropagation();
        select(n);
        opts.onSelect({ type: n.kind === "center" ? "center" : n.kind, node: n });
      });
      view.appendChild(g);
      nodeEls.set(n.id, g);
    });

    function select(node, viaEdge) {
      state.sel = node.id;
      nodeEls.forEach((g, id) => g.classList.toggle("sel", id === state.sel));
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
        nodeEls.forEach((g) => g.classList.remove("sel"));
        opts.onSelect({ type: "center" });
      },
      fit: () => {
        const pad = 60;
        const xs = nodes.map((n) => n.x), ys = nodes.map((n) => n.y);
        const minX = Math.min(...xs) - pad, maxX = Math.max(...xs) + pad;
        const minY = Math.min(...ys) - pad, maxY = Math.max(...ys) + pad;
        const k = Math.min(w / (maxX - minX), h / (maxY - minY), 2.2);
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

    if (!partners.length && !buyers.length) {
      const note = document.createElement("div");
      note.className = "gap-note";
      note.style.cssText = "position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);max-width:360px";
      note.textContent = T("company.nodata");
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
