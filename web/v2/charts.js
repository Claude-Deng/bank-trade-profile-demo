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
      tip.style.display = "block";
      tip.style.left = Math.min(box.width - 170, Math.max(8, (x(i) / w) * box.width - 80)) + "px";
      tip.innerHTML = `<b>${d.month}</b><div>${opts.legendExport || "Export"} ${money(d.export)}</div>` +
        `<div>${opts.legendImport || "Import"} ${money(d.import)}</div>`;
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
      row.innerHTML = `<span class="bar-label" title="${r.label}">${r.label}</span>
        <span class="bar-track"><i style="width:${Math.max(2, (100 * (r.value || 0)) / max)}%"></i></span>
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

  /** Equirectangular corridor map: graticule + country bubbles. */
  function map(host, rows, opts = {}) {
    const w = host.clientWidth || 360, h = opts.height || 250;
    host.innerHTML = "";
    const svg = el("svg", { viewBox: `0 0 ${w} ${h}`, class: "map" });
    const bg = el("rect", { x: 0, y: 0, width: w, height: h, class: "map-bg" });
    svg.appendChild(bg);
    for (let lon = -180; lon <= 180; lon += 30) {
      const x = ((lon + 180) / 360) * w;
      svg.appendChild(el("line", { x1: x, y1: 0, x2: x, y2: h, class: "grat" }));
    }
    for (let lat = -60; lat <= 60; lat += 30) {
      const y = ((90 - lat) / 180) * h;
      svg.appendChild(el("line", { x1: 0, y1: y, x2: w, y2: y, class: "grat" }));
    }
    // coarse continents, only to give the eye a frame (not a political map)
    const shapes = [
      [[-168, 65], [-95, 70], [-60, 48], [-80, 25], [-100, 18], [-125, 30], [-168, 55]],
      [[-80, 10], [-50, 5], [-35, -8], [-55, -25], [-70, -18], [-80, -2]],
      [[-10, 36], [30, 45], [45, 30], [35, 12], [10, 5], [-15, 12]],
      [[40, 60], [120, 65], [145, 45], [130, 20], [105, 5], [75, 8], [50, 25], [40, 45]],
      [[112, -12], [155, -10], [150, -38], [120, -34], [112, -20]],
    ];
    shapes.forEach((poly) => {
      const pts = poly.map(([lon, lat]) =>
        `${((lon + 180) / 360) * w},${((90 - lat) / 180) * h}`).join(" ");
      svg.appendChild(el("polygon", { points: pts, class: "land" }));
    });

    const max = Math.max(...rows.map((r) => r.value || 0), 1);
    const placed = [];
    const labelTop = opts.labelTop == null ? rows.length : opts.labelTop;
    rows.forEach((r, idx) => {
      const pos = opts.positions && opts.positions[r.code];
      if (!pos) return;
      const x = ((pos[0] + 180) / 360) * w, y = ((90 - pos[1]) / 180) * h;
      const rad = 4 + 16 * Math.sqrt((r.value || 0) / max);
      svg.appendChild(el("circle", { cx: x, cy: y, r: rad + 3.5, class: "bubble-halo" }));
      svg.appendChild(el("circle", { cx: x, cy: y, r: rad, class: "bubble" }));
      if (idx < labelTop) {
        const crowded = placed.some((p) => Math.abs(p[0] - x) < 30 && Math.abs(p[1] - y) < 22);
        if (!crowded) {
          placed.push([x, y]);
          const t = el("text", { x: x, y: y - rad - 5, class: "map-label", "text-anchor": "middle" });
          t.textContent = r.code;
          svg.appendChild(t);
        }
      }
      const hit = el("circle", { cx: x, cy: y, r: Math.max(10, rad), class: "bubble-hit" });
      const tip = document.createElement("div");
      tip.className = "chart-tip";
      hit.addEventListener("mouseenter", (ev) => {
        tip.style.display = "block";
        tip.innerHTML = `<b>${r.label}</b><div>${money(r.value)} · ${pct(r.share || 0)}</div>`;
      });
      hit.addEventListener("mousemove", (ev) => {
        const box = host.getBoundingClientRect();
        tip.style.left = Math.max(4, ev.clientX - box.left + 10) + "px";
        tip.style.top = Math.max(4, ev.clientY - box.top - 34) + "px";
      });
      hit.addEventListener("mouseleave", () => { tip.style.display = "none"; });
      svg.appendChild(hit);
      host.appendChild(tip);
    });
    host.appendChild(svg);
  }

  window.Charts = { flow, bars, donut, map, fmt, money, pct };
})();
