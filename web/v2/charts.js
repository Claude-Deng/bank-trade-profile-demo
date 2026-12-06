/* GTI Demo 1.0 — SVG chart primitives (no external libraries). */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs) => {
    const n = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v));
    return n;
  };
  const fmt = (v, digits = 1) => {
    const n = Number(v) || 0;
    if (Math.abs(n) >= 1e9) return (n / 1e9).toFixed(digits) + "B";
    if (Math.abs(n) >= 1e7) return (n / 1e6).toFixed(0) + "M";
    if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(1) + "M";
    if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(0) + "K";
    return n.toFixed(0);
  };
  const money = (v) => "$" + fmt(v, 2);
  const pct = (v) => (Number(v) || 0).toFixed(1) + "%";

  /** Two-series area + line chart. */
  function flow(host, data, opts = {}) {
    host.style.position = "relative";
    const w = host.clientWidth || 720, h = opts.height || 260;
    const pad = { t: 14, r: 12, b: 26, l: 44 };
    const iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
    host.innerHTML = "";
    if (!data.length) { host.innerHTML = '<div class="chart-empty">—</div>'; return; }

    const max = Math.max(...data.map((d) => Math.max(d.export || 0, d.import || 0)), 1);
    const x = (i) => pad.l + (data.length === 1 ? iw / 2 : (iw * i) / (data.length - 1));
    const y = (v) => pad.t + ih - (ih * v) / max;

    const svg = el("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart" });
    [0, 0.25, 0.5, 0.75, 1].forEach((f) => {
      const gy = pad.t + ih - ih * f;
      svg.appendChild(el("line", { x1: pad.l, y1: gy, x2: w - pad.r, y2: gy, class: "grid" }));
      const t = el("text", { x: pad.l - 8, y: gy + 4, class: "axis", "text-anchor": "end" });
      t.textContent = fmt(max * f, 0);
      svg.appendChild(t);
    });

    const series = [
      { key: "export", cls: "line-exp" },
      { key: "import", cls: "line-imp" },
    ];
    series.forEach((s) => {
      const pts = data.map((d, i) => `${x(i)},${y(d[s.key] || 0)}`).join(" ");
      const area = data.map((d, i) => `${x(i)},${y(d[s.key] || 0)}`).join(" ") +
        ` ${x(data.length - 1)},${pad.t + ih} ${x(0)},${pad.t + ih}`;
      svg.appendChild(el("polygon", { points: area, class: s.cls + "-area" }));
      svg.appendChild(el("polyline", { points: pts, class: s.cls }));
    });

    const step = Math.max(1, Math.ceil(data.length / 8));
    data.forEach((d, i) => {
      if (i % step) return;
      const t = el("text", { x: x(i), y: h - 8, class: "axis", "text-anchor": "middle" });
      t.textContent = (d.month || "").slice(2);
      svg.appendChild(t);
    });

    const hover = el("rect", { x: pad.l, y: pad.t, width: iw, height: ih, class: "hover" });
    svg.appendChild(hover);
    const guide = el("line", { x1: 0, y1: pad.t, x2: 0, y2: pad.t + ih, class: "guide" });
    guide.style.display = "none";
    svg.appendChild(guide);
    const tip = document.createElement("div");
    tip.className = "chart-tip";
    host.appendChild(svg);
    host.appendChild(tip);

    svg.addEventListener("mousemove", (ev) => {
      const box = svg.getBoundingClientRect();
      const px = ((ev.clientX - box.left) / box.width) * w;
      const i = Math.max(0, Math.min(data.length - 1,
        Math.round(((px - pad.l) / iw) * (data.length - 1))));
      const d = data[i];
      guide.style.display = "";
      guide.setAttribute("x1", x(i)); guide.setAttribute("x2", x(i));
      tip.innerHTML = `<b>${d.month}</b><div>${opts.legendExport || "Export"} ${money(d.export)}</div>` +
        `<div>${opts.legendImport || "Import"} ${money(d.import)}</div>`;
      tip.style.display = "block";
      const tw = tip.offsetWidth, th = tip.offsetHeight;
      const cx = (x(i) / w) * box.width;
      const left = Math.max(8, Math.min(box.width - tw - 8, cx - tw / 2));
      const top = Math.max(6, Math.min(box.height - th - 6, ev.clientY - box.top - th - 14));
      tip.style.left = left + "px";
      tip.style.top = top + "px";
    });
    svg.addEventListener("mouseleave", () => { guide.style.display = "none"; tip.style.display = "none"; });
  }

  /** Horizontal bars with label + value + share. */
  const nfmt = (v) => Number(v || 0).toLocaleString("en-US");

  function bars(host, rows, opts = {}) {
    host.innerHTML = "";
    if (!rows || !rows.length) { host.innerHTML = '<div class="chart-empty">—</div>'; return; }
    const max = Math.max(...rows.map((r) => r.value || 0), 1);
    rows.forEach((r) => {
      const row = document.createElement("div");
      row.className = "bar-row";
      row.style.setProperty("--i", host.children.length);
      row.innerHTML = `<span class="bar-label" title="${r.label}">${r.label}</span>
        <span class="bar-track"><i style="width:${Math.max(2, (100 * (r.value || 0)) / max)}%;animation-delay:${(host.children.length * 0.05).toFixed(2)}s"></i></span>
        <span class="bar-val">${opts.count ? nfmt(r.value) : (opts.percent ? pct(r.value) : money(r.value))}</span>`;
      host.appendChild(row);
    });
  }

  /** Donut with legend, returns nothing. */
  function donut(host, rows, centerLabel) {
    host.innerHTML = "";
    const total = rows.reduce((s, r) => s + (r.value || 0), 0) || 1;
    const size = 190, r = 74, cx = size / 2, cy = size / 2, sw = 22;
    const svg = el("svg", { viewBox: `0 0 ${size} ${size}`, class: "donut" });
    let a0 = -Math.PI / 2;
    const colors = ["#0f3b66", "#12617e", "#0fb5c9", "#5ec6d4", "#9ad9e2",
      "#7f9cc0", "#b8c9de", "#dbe4ef"];
    rows.forEach((r, i) => {
      const a1 = a0 + (2 * Math.PI * (r.value || 0)) / total;
      const large = a1 - a0 > Math.PI ? 1 : 0;
      const p = (ang) => [cx + r * Math.cos(ang), cy + r * Math.sin(ang)];
      const [x0, y0] = p(a0), [x1, y1] = p(a1);
      svg.appendChild(el("path", {
        d: `M ${x0} ${y0} A ${r} ${r} 0 ${large} 1 ${x1} ${y1}`,
        stroke: colors[i % colors.length], "stroke-width": sw, fill: "none",
      }));
      a0 = a1;
    });
    const t = el("text", { x: cx, y: cy + 4, "text-anchor": "middle", class: "donut-center" });
    t.textContent = centerLabel || "";
    svg.appendChild(t);
    host.appendChild(svg);

    const legend = document.createElement("div");
    legend.className = "donut-legend";
    rows.forEach((r, i) => {
      const item = document.createElement("div");
      item.innerHTML = `<i style="background:${colors[i % colors.length]}"></i>
        <span>${r.label}</span><b>${pct((100 * (r.value || 0)) / total)}</b>`;
      legend.appendChild(item);
    });
    host.appendChild(legend);
  }

  /** Corridor map: real coastlines (baked) + origin arcs + partner dots. */
function map(host, rows, opts = {}) {
  const w = host.clientWidth || 560, h = opts.height || 300;
  host.innerHTML = "";
  const svg = el("svg", { viewBox: `0 0 ${w} ${h}`, class: "map", preserveAspectRatio: "xMidYMid meet" });
  svg.appendChild(el("rect", { x: 0, y: 0, width: w, height: h, class: "map-bg" }));

  const LAT_TOP = 84, LAT_BOT = -58;
  const proj = (lon, lat) => [((lon + 180) / 360) * w, ((LAT_TOP - lat) / (LAT_TOP - LAT_BOT)) * h];
  const sx = w / 1000, sy = h / 500;

  const world = window.GTI_WORLD;
  if (world) {
    const g = el("g", { class: "land-layer" });
    world.split("|").forEach((poly) => {
      const v = poly.split(",");
      if (v.length < 6) return;
      let d = "";
      for (let i = 0; i + 1 < v.length; i += 2) {
        const x = (parseFloat(v[i]) * sx).toFixed(1);
        const y = (parseFloat(v[i + 1]) * sy).toFixed(1);
        d += (i === 0 ? "M" : "L") + x + " " + y;
      }
      g.appendChild(el("path", { d: d + "Z", class: "land" }));
    });
    svg.appendChild(g);
  }

  const grid = el("g", { class: "grat-layer" });
  for (let lon = -150; lon <= 150; lon += 30) {
    const x = proj(lon, 0)[0];
    grid.appendChild(el("line", { x1: x, y1: 0, x2: x, y2: h }));
  }
  for (let lat = -60; lat <= 60; lat += 30) {
    const y = proj(0, lat)[1];
    grid.appendChild(el("line", { x1: 0, y1: y, x2: w, y2: y }));
  }
  svg.appendChild(grid);

  const max = Math.max(...rows.map((r) => r.value || 0), 1);
  const ORIGIN_XY = { VN: [106.0, 16.0], CN: [105.0, 35.0] };
  const originPos = opts.originPos || (opts.origin && ORIGIN_XY[opts.origin]) || null;
  const o = originPos ? proj(originPos[0], originPos[1]) : null;
  const arcs = el("g", { class: "arc-layer" });
  const dots = el("g", { class: "dot-layer" });
  const sel = opts.selected || null;
  const labels = [];
  const placed = [];

  rows.forEach((r, idx) => {
    const pos = opts.positions && opts.positions[r.code];
    if (!pos) return;
    const [x, y] = proj(pos[0], pos[1]);
    const weight = (r.value || 0) / max;

    if (o && r.code !== opts.origin) {
      const dx = x - o[0], dy = y - o[1];
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const lift = Math.min(130, dist * 0.34);
      const cx = (o[0] + x) / 2 - (dy / dist) * lift;
      const cy = (o[1] + y) / 2 + (dx / dist) * lift;
      const d = "M" + o[0].toFixed(1) + " " + o[1].toFixed(1) + "Q" + cx.toFixed(1) + " " + cy.toFixed(1) +
        " " + x.toFixed(1) + " " + y.toFixed(1);
      const wgt = (1.0 + 2.4 * Math.sqrt(weight) + (sel === r.code ? 1.8 : 0)).toFixed(2);
      arcs.appendChild(el("path", {
        d, class: "arc" + (sel === r.code ? " sel" : ""), "stroke-width": wgt,
        style: "opacity:" + (sel === r.code ? 1 : 0.32 + 0.42 * Math.sqrt(weight)).toFixed(2),
      }));
      arcs.appendChild(el("path", {
        d, class: "arc arc-flow", "pathLength": 100, "stroke-width": wgt,
        style: "animation-delay:" + (0.4 + idx * 0.45).toFixed(2) + "s",
      }));
    }

    const rad = 2.2 + 7 * Math.sqrt(weight);
    if (sel === r.code) dots.appendChild(el("circle", { cx: x, cy: y, r: rad + 10, class: "dot-sel" }));
    dots.appendChild(el("circle", { cx: x, cy: y, r: rad + 4.5, class: "dot-halo" }));
    dots.appendChild(el("circle", {
      cx: x, cy: y, r: Math.max(3.2, rad), class: "dot-ping",
      style: "animation-delay:" + (idx * 0.35).toFixed(2) + "s",
    }));
    const dot = el("circle", {
      cx: x, cy: y, r: rad, class: "dot" + (sel === r.code ? " on" : ""), "data-code": r.code,
      tabindex: "0", role: "button",
      "aria-label": (r.label || r.code) + " · " + (r.value != null ? Math.round(r.value).toLocaleString("en-US") : ""),
      "aria-pressed": sel === r.code ? "true" : "false",
    });
    dot.style.cursor = "pointer";
    dot.addEventListener("click", () => { if (opts.onSelect) opts.onSelect(r.code); });
    dot.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); if (opts.onSelect) opts.onSelect(r.code); }
    });
    const tt = document.createElementNS("http://www.w3.org/2000/svg", "title");
    tt.textContent = (r.label || r.code) + " · " + (r.value != null ? Math.round(r.value).toLocaleString("en-US") : "");
    dot.appendChild(tt);
    dots.appendChild(dot);

    if (idx < (opts.labelTop == null ? 8 : opts.labelTop)) {
      const crowded = placed.some((q) => Math.abs(q[0] - x) < 34 && Math.abs(q[1] - y) < 17);
      if (!crowded) {
        placed.push([x, y]);
        labels.push({ x, y: y - rad - 7, code: r.code });
      }
    }
  });

  if (o) {
    dots.appendChild(el("circle", { cx: o[0], cy: o[1], r: 7, class: "origin-pulse" }));
    dots.appendChild(el("circle", { cx: o[0], cy: o[1], r: 6, class: "origin-pulse p2" }));
    dots.appendChild(el("circle", { cx: o[0], cy: o[1], r: 9, class: "origin-halo" }));
    dots.appendChild(el("circle", { cx: o[0], cy: o[1], r: 4, class: "origin-dot" }));
  }

  svg.appendChild(arcs);
  svg.appendChild(dots);
  labels.forEach((l) => {
    const t = el("text", { x: l.x, y: l.y, class: "map-label", "text-anchor": "middle" });
    t.textContent = l.code;
    svg.appendChild(t);
  });
  host.appendChild(svg);
}

window.Charts = { flow, bars, donut, map, fmt, money, pct };
})();
