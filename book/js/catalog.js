/* catalog.js : search and filters for the catalogue page. Works without it as a plain page. */
(function () {
  "use strict";
  var $ = function (s) { return document.querySelector(s); }, $$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };
  var idx = JSON.parse($("#search-index").textContent);
  var q = $("#q"), res = $("#qres");
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function score(item, words) {
    var t = (item.t + " " + (item.c || "")).toLowerCase(), s = 0;
    for (var i = 0; i < words.length; i++) {
      var p = t.indexOf(words[i]); if (p < 0) return 0;
      s += (p === 0 ? 6 : /\W/.test(t[p - 1]) ? 4 : 1);
    }
    return s + (item.k === "ch" ? 3 : item.k === "topic" ? 2 : 0);
  }
  function search() {
    var words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) { res.hidden = true; filterTiles(); return; }
    var hits = idx.map(function (it) { return [score(it, words), it]; }).filter(function (x) { return x[0] > 0; })
      .sort(function (a, b) { return b[0] - a[0]; }).slice(0, 12);
    res.innerHTML = hits.length ? hits.map(function (h, i) {
      var it = h[1];
      return '<a href="' + it.h + '"' + (i === 0 ? ' class="sel"' : "") + '><span class="v">Vol ' + it.v + "</span><span>" + esc(it.t) +
        (it.c ? '<small>' + esc(it.c) + "</small>" : "") + "</span></a>";
    }).join("") : '<div class="none">Nothing matches. Try fewer or shorter words.</div>';
    res.hidden = false; filterTiles(words);
  }
  q.addEventListener("input", search);
  q.addEventListener("keydown", function (e) {
    var items = $$("#qres a"), cur = items.findIndex(function (a) { return a.classList.contains("sel"); });
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); if (!items.length) return;
      if (cur >= 0) items[cur].classList.remove("sel");
      cur = (cur + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length; items[cur].classList.add("sel");
    } else if (e.key === "Enter" && cur >= 0) { window.location.href = items[cur].getAttribute("href"); }
    else if (e.key === "Escape") { q.value = ""; search(); }
  });
  document.addEventListener("keydown", function (e) { if (e.key === "/" && document.activeElement !== q) { e.preventDefault(); q.focus(); } });

  // filters: category chips and depth chips combine with the search words
  var cat = null, depth = null;
  function filterTiles(words) {
    words = words || q.value.toLowerCase().split(/\s+/).filter(Boolean);
    $$(".cgroup").forEach(function (g) {
      var any = false;
      Array.prototype.forEach.call(g.querySelectorAll(".tile"), function (t) {
        var ok = (!cat || t.dataset.cat === cat) && (!depth || t.dataset.depth === depth) &&
                 words.every(function (w) { return t.dataset.k.indexOf(w) >= 0; });
        t.classList.toggle("hide", !ok); any = any || ok;
      });
      g.classList.toggle("hide", !any);
    });
    // on a phone the groups are folded; any active filter or search opens every matching group
    var m = document.getElementById("map");
    if (m) m.classList.toggle("filtering", !!(cat || depth || words.length));
  }
  $$(".cgroup h3").forEach(function (h) {
    h.setAttribute("role", "button"); h.tabIndex = 0;
    var t = function () { h.parentNode.classList.toggle("open"); h.setAttribute("aria-expanded", h.parentNode.classList.contains("open")); };
    h.addEventListener("click", t);
    h.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); t(); } });
  });
  $$(".chip[data-f]").forEach(function (b) { b.addEventListener("click", function () {
    cat = cat === b.dataset.f ? null : b.dataset.f;
    $$(".chip[data-f]").forEach(function (x) { x.classList.toggle("on", x.dataset.f === cat); }); filterTiles(); }); });
  $$(".chip[data-d]").forEach(function (b) { b.addEventListener("click", function () {
    depth = depth === b.dataset.d ? null : b.dataset.d;
    $$(".chip[data-d]").forEach(function (x) { x.classList.toggle("on", x.dataset.d === depth); }); filterTiles(); }); });
  $("#fclear").addEventListener("click", function () { cat = depth = null; q.value = ""; res.hidden = true;
    $$(".chip").forEach(function (x) { x.classList.remove("on"); }); filterTiles([]); });
})();

// ---------- mind map: ring of volumes (SVG) + the selected volume's parts and chapters (HTML) ----------
(function () {
  const el = document.getElementById("mm-data"), svg = document.getElementById("mmring"), tree = document.getElementById("mmtree");
  if (!el || !svg || !tree) return;
  const V = JSON.parse(el.textContent), NS = "http://www.w3.org/2000/svg", R = 330;
  const mk = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); (p || svg).appendChild(e); return e; };
  const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const defs = mk("defs", {}); const g = mk("radialGradient", { id: "mmg" }, defs);
  mk("stop", { offset: "0", "stop-color": "#f5d48a" }, g); mk("stop", { offset: "1", "stop-color": "#c9973a" }, g);
  const br = [], nodes = [];
  V.forEach((v, i) => {
    const a = -Math.PI / 2 + 2 * Math.PI * i / V.length, x = R * Math.cos(a), y = R * Math.sin(a);
    const cx = 0.45 * R * Math.cos(a + 0.35), cy = 0.45 * R * Math.sin(a + 0.35);   // curved branch
    br.push(mk("path", { class: "br", d: `M0 0 Q${cx.toFixed(1)} ${cy.toFixed(1)} ${x.toFixed(1)} ${y.toFixed(1)}`, stroke: v.c }));
    const n = mk("g", { class: "vn", tabindex: "0", role: "button", "aria-label": `Volume ${v.n}: ${v.t}`, style: `--vc:${v.c}` });
    mk("circle", { cx: x, cy: y, r: 30, stroke: v.c }, n);
    const t1 = mk("text", { x: x, y: y + 7, class: "num" }, n); t1.textContent = v.n;
    const out = 1.25, lx = x * out, ly = y * out + (Math.abs(Math.cos(a)) < 0.3 ? (y > 0 ? 12 : -4) : 4);
    const lbl = mk("text", { x: lx, y: ly }, n);
    lbl.setAttribute("text-anchor", Math.cos(a) > 0.3 ? "start" : Math.cos(a) < -0.3 ? "end" : "middle");
    lbl.textContent = v.s.length > 18 ? v.s.slice(0, 17) + "…" : v.s;
    n.addEventListener("click", () => show(i)); n.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); show(i); } });
    nodes.push(n);
  });
  const root = mk("g", { class: "root" }); mk("circle", { r: 80 }, root);
  const r1 = mk("text", { y: -8 }, root); r1.textContent = "Silicon";
  const r2 = mk("text", { y: 18 }, root); r2.textContent = "Atlas";
  const r3 = mk("text", { y: 44, class: "sub" }, root); r3.textContent = `${V.length} VOLUMES`;
  const r4 = mk("text", { y: 60, class: "sub" }, root); r4.textContent = `${svg.dataset.ch} CHAPTERS`;
  function show(i) {
    const v = V[i];
    nodes.forEach((n, k) => n.classList.toggle("on", k === i)); br.forEach((b, k) => b.classList.toggle("on", k === i));
    tree.style.setProperty("--vc", v.c);
    tree.innerHTML = `<div class="mmv">Volume ${v.n}</div><h3><a href="vol${v.n}.html">${esc(v.t)}</a></h3>` + (v.d ? `<p class="mmd">${esc(v.d)}</p>` : "") +
      v.p.map(p => `<div class="mmp">${p.t ? `<b>${esc(p.t)}</b>` : ""}<ul>` +
        p.c.map(([id, t], j) => `<li><a href="vol${v.n}.html#${id}">${esc(t)}</a></li>`).join("") + `</ul></div>`).join("") +
      `<div class="mmall">${v.p.reduce((k, p) => k + p.c.length, 0)} chapters · <a href="vol${v.n}.html">open the volume</a></div>`;
  }
  show(0);
})();
