/* Silicon Atlas: interactive chapter widgets. Each <div class="wdg" data-w="..."> becomes a small simulator.
   Plain JavaScript, no dependencies; colours come from the page's theme variables. */
(function () {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstChild; };
  const W = {};

  // ------------------------------------------------------------------ 1. five-stage pipeline hazards
  W.pipe = el => {
    const PROG = [
      { t: 'lw   x1, 0(x2)', d: 1, s: [2], load: 1 },
      { t: 'add  x3, x1, x4', d: 3, s: [1, 4] },
      { t: 'sub  x5, x3, x6', d: 5, s: [3, 6] },
      { t: 'beq  x5, x0, L', d: 0, s: [5, 0], br: 1 },
      { t: 'and  x9, x5, x5', d: 9, s: [5] },
      { t: 'xor  x10, x9, x1', d: 10, s: [9, 1] },
      { t: 'L: or x7, x8, x3', d: 7, s: [8, 3] }];
    let fwd = true, taken = false, cyc = 0, timer = null;
    el.innerHTML = '<div class="wh"><b>Pipeline hazards</b><span>a five-stage RV32I pipeline, cycle by cycle</span></div>' +
      '<div class="wc"><label><input type="checkbox" data-k="fwd" checked> Forwarding</label><label><input type="checkbox" data-k="br"> Branch taken</label>' +
      '<button data-a="prev">&#9664;</button><button data-a="play">Play</button><button data-a="next">&#9654;</button><span class="wcy"></span></div><div class="wout"></div><p class="wnote"></p>';
    function plan() {
      const rows = []; let prevID = 1, prevF = 0; const done = [];
      for (let i = 0; i < PROG.length; i++) {
        const I = PROG[i];
        if (taken && rows.some(r => r.br) && i > 3 && i < 6) continue;
        const F = rows.length ? prevID : 1; let id = F + 1, why = '';
        for (const s of I.s) { if (!s) continue; const p = [...done].reverse().find(r => r.I.d === s); if (!p) continue;
          const need = fwd ? (p.I.load ? p.id + 2 : p.id + 1) : p.id + 3;
          if (need > id) { id = need; why = fwd ? 'load-use: ' + I.t.split(' ')[0] + ' needs x' + s + ' from the load (1 stall even with forwarding)' : 'x' + s + ' is written back by "' + p.I.t + '": wait for WB'; } }
        const r = { I, F, id, why }; rows.push(r); done.push(r); prevID = id;
        if (I.br && taken) { // two wrong-path fetches are flushed when the branch resolves in EX
          rows.push({ I: PROG[4], F: id, id: id + 1, flush: 1 }); rows.push({ I: PROG[5], F: id + 1, id: id + 2, flush: 1, f2: 1 }); prevID = id + 2; r.br = 1; }
      }
      return rows;
    }
    function draw() {
      const rows = plan(), last = Math.max(...rows.map(r => r.flush ? r.id : r.id + 3)), C = Math.min(cyc, last);
      let t = '<table class="pipe-t"><tr><th>instruction</th>' + Array.from({ length: last }, (_, i) => '<th' + (i + 1 === C ? ' class="now"' : '') + '>' + (i + 1) + '</th>').join('') + '</tr>';
      for (const r of rows) {
        t += '<tr' + (r.flush ? ' class="fl"' : '') + '><td><code>' + esc(r.I.t) + '</code></td>';
        for (let c = 1; c <= last; c++) {
          let st = '';
          if (c >= r.F && c < r.id) st = c === r.F ? 'IF' : 'stall'; else if (c === r.id) st = r.flush ? 'flush' : 'ID';
          else if (!r.flush && c === r.id + 1) st = 'EX'; else if (!r.flush && c === r.id + 2) st = 'MEM'; else if (!r.flush && c === r.id + 3) st = 'WB';
          t += '<td class="' + (st ? 's-' + st.toLowerCase() : '') + (c > C ? ' fut' : '') + '">' + (st === 'stall' ? '&#183;&#183;' : st) + '</td>';
        }
        t += '</tr>';
      }
      el.querySelector('.wout').innerHTML = t + '</table>';
      const real = rows.filter(r => !r.flush).length, stalls = rows.reduce((a, r) => a + Math.max(0, r.id - r.F - 1), 0), fl = rows.filter(r => r.flush).length;
      el.querySelector('.wcy').textContent = 'cycle ' + C + ' / ' + last;
      el.querySelector('.wnote').innerHTML = '<b>' + real + '</b> instructions in <b>' + last + '</b> cycles &#183; ' + stalls + ' stall cycle' + (stalls === 1 ? '' : 's') + ' &#183; ' + fl + ' flushed &#183; CPI after fill = <b>' + ((last - 4) / real).toFixed(2) + '</b>' +
        (rows.filter(r => r.why).length ? '<br>' + rows.filter(r => r.why).map(r => '&#9888; ' + esc(r.why)).join('<br>') : '') + (taken ? '<br>&#9888; the branch resolves in EX: the two instructions fetched behind it are flushed.' : '');
    }
    el.onchange = e => { const k = e.target.dataset.k; if (k === 'fwd') fwd = e.target.checked; if (k === 'br') taken = e.target.checked; draw(); };
    el.onclick = e => { const a = e.target.dataset.a; if (!a) return; const last = 99;
      if (a === 'next') cyc++; if (a === 'prev') cyc = Math.max(0, cyc - 1);
      if (a === 'play') { if (timer) { clearInterval(timer); timer = null; e.target.textContent = 'Play'; } else { if (cyc > 14) cyc = 0; e.target.textContent = 'Pause'; timer = setInterval(() => { cyc++; draw(); if (cyc > 16) { clearInterval(timer); timer = null; e.target.textContent = 'Play'; } }, 650); } }
      draw(); };
    cyc = 99; draw();
  };

  // ------------------------------------------------------------------ 2. cache simulator
  W.cache = el => {
    const PRE = { 'Sequential bytes': '0 4 8 12 16 20 24 28 32 36 40 44 48 52 56 60', 'Conflict (stride 128)': '0 128 0 128 0 128 0 128', 'Loop over 160 B, twice': '0 32 64 96 128 0 32 64 96 128', 'Matrix column walk': '0 64 128 192 256 4 68 132 196 260' };
    el.innerHTML = '<div class="wh"><b>Cache simulator</b><span>8 lines of 16 bytes; choose the associativity, step through addresses</span></div>' +
      '<div class="wc"><label>Ways <select data-k="ways"><option value="1">1 (direct mapped)</option><option value="2" selected>2</option><option value="4">4</option><option value="8">8 (fully associative)</option></select></label>' +
      '<label>Pattern <select data-k="pre">' + Object.keys(PRE).map(k => '<option>' + k + '</option>').join('') + '</select></label></div>' +
      '<div class="wc"><input class="waddr" value="' + PRE['Sequential bytes'] + '" aria-label="addresses (decimal)"><button data-a="step">Step</button><button data-a="all">Run all</button><button data-a="reset">Reset</button></div>' +
      '<div class="wout"></div><p class="wnote"></p>';
    let ways = 2, sets, S, pos = 0, log = [];
    const addrs = () => el.querySelector('.waddr').value.trim().split(/[\s,]+/).filter(Boolean).map(x => x.startsWith('0x') ? parseInt(x, 16) : +x).filter(x => !isNaN(x));
    function reset() { sets = 8 / ways; S = Array.from({ length: sets }, () => []); pos = 0; log = []; draw(); }
    function access(a) {
      const off = a & 15, idx = (a >> 4) % sets, tag = Math.floor((a >> 4) / sets), set = S[idx];
      const i = set.findIndex(l => l.tag === tag); let hit = i >= 0, ev = null;
      if (hit) { const l = set.splice(i, 1)[0]; set.push(l); }
      else { if (set.length === ways) ev = set.shift(); set.push({ tag }); }
      log.push({ a, off, idx, tag, hit, ev });
    }
    function draw() {
      const L = log[log.length - 1], bitsI = Math.log2(sets);
      let t = '<div class="cgrid" style="--w:' + ways + '">';
      for (let s = 0; s < sets; s++) {
        t += '<div class="cset' + (L && L.idx === s ? ' cur' : '') + '"><span>set ' + s + '</span>';
        for (let w = 0; w < ways; w++) { const l = S[s][w]; t += '<i class="' + (l ? (L && L.idx === s && l.tag === L.tag ? (L.hit ? 'hit' : 'miss') : 'v') : '') + '">' + (l ? 'tag ' + l.tag : '&#8211;') + (l && w === S[s].length - 1 ? '<em>MRU</em>' : '') + '</i>'; }
        t += '</div>';
      }
      t += '</div>';
      const hits = log.filter(x => x.hit).length;
      el.querySelector('.wout').innerHTML = (L ? '<p class="cad">address <b>' + L.a + '</b> = tag <b>' + L.tag + '</b> | index <b>' + L.idx + '</b> (' + bitsI + ' bit' + (bitsI === 1 ? '' : 's') + ') | offset <b>' + L.off + '</b> (4 bits) &#8594; <span class="' + (L.hit ? 'ok' : 'bad') + '">' + (L.hit ? 'HIT' : 'MISS') + '</span>' + (L.ev ? ', evicts tag ' + L.ev.tag + ' (LRU)' : '') + '</p>' : '<p class="cad">Press Step.</p>') + t +
        '<div class="clog">' + log.map(x => '<span class="' + (x.hit ? 'ok' : 'bad') + '">' + x.a + '</span>').join('') + '</div>';
      el.querySelector('.wnote').innerHTML = log.length ? hits + ' hits / ' + log.length + ' accesses: hit rate <b>' + Math.round(100 * hits / log.length) + '%</b>. Try the conflict pattern with 1 way, then 2.' : sets + ' sets &#215; ' + ways + ' way' + (ways > 1 ? 's' : '') + ', LRU replacement.';
    }
    el.onchange = e => { const k = e.target.dataset.k; if (k === 'ways') { ways = +e.target.value; reset(); } if (k === 'pre') { el.querySelector('.waddr').value = PRE[e.target.value]; reset(); } };
    el.onclick = e => { const a = e.target.dataset.a; if (!a) return; const A = addrs();
      if (a === 'reset') return reset();
      if (a === 'step') { if (pos < A.length) access(A[pos++]); }
      if (a === 'all') while (pos < A.length) access(A[pos++]);
      draw(); };
    reset();
  };

  // ------------------------------------------------------------------ 3. setup and hold slack
  W.slack = el => {
    const P = [['T', 'Clock period', 2, 0.3, 5, .05], ['tcq', 'Clock to Q', 0.12, 0.02, 0.4, .01], ['dmax', 'Logic delay, max', 1.4, 0, 4, .05], ['dmin', 'Logic delay, min', 0.08, 0, 1, .01],
      ['su', 'Setup time', 0.08, 0, 0.4, .01], ['ho', 'Hold time', 0.05, 0, 0.4, .01], ['sk', 'Skew (capture - launch)', 0.05, -0.5, 0.5, .01], ['un', 'Uncertainty', 0.1, 0, 0.4, .01]];
    const v = {}; P.forEach(p => v[p[0]] = p[2]);
    el.innerHTML = '<div class="wh"><b>Setup and hold slack</b><span>move the sliders; units are nanoseconds</span></div><div class="sgrid">' +
      P.map(p => '<label><span>' + p[1] + '</span><input type="range" data-k="' + p[0] + '" min="' + p[3] + '" max="' + p[4] + '" step="' + p[5] + '" value="' + p[2] + '"><b data-o="' + p[0] + '"></b></label>').join('') + '</div><div class="wout"></div><p class="wnote"></p>';
    function draw() {
      P.forEach(p => el.querySelector('[data-o="' + p[0] + '"]').textContent = (+v[p[0]]).toFixed(2));
      const arr = v.tcq + v.dmax, req = v.T + v.sk - v.su - v.un, ss = req - arr;
      const harr = v.tcq + v.dmin, hreq = v.ho + v.sk + v.un, hs = harr - hreq;
      const W2 = 600, L0 = 150, span = Math.max(v.T + v.sk + 0.3, arr + 0.3, hreq + 0.3), x = t => L0 + (W2 - L0 - 14) * (t + 0.15) / (span + 0.15);
      const seg = (y, a, b, c, tip) => '<rect x="' + x(a) + '" y="' + y + '" width="' + Math.max(1.5, x(b) - x(a)) + '" height="14" rx="3" class="' + c + '"><title>' + tip + '</title></rect>';
      const lab = (y, t) => '<text x="6" y="' + (y + 11) + '" class="rl">' + t + '</text>';
      let g = '<svg viewBox="0 0 ' + W2 + ' 212" class="ssvg">' +
        '<line x1="' + x(0) + '" x2="' + x(0) + '" y1="8" y2="186" class="edge"/><text x="' + x(0) + '" y="202" class="sl" text-anchor="middle">launch</text>' +
        '<line x1="' + x(v.T) + '" x2="' + x(v.T) + '" y1="8" y2="186" class="edge"/><text x="' + x(v.T) + '" y="202" class="sl" text-anchor="middle">capture (T)</text>' +
        lab(14, 'arrival, max') + seg(14, 0, v.tcq, 'b1', 'clock to Q') + seg(14, v.tcq, arr, 'b2', 'max logic delay') +
        lab(38, 'required (setup)') + seg(38, 0, req, 'b0', 'T + skew - setup - uncertainty') + seg(38, req, v.T + v.sk, 'b3', 'setup + uncertainty') +
        '<line x1="' + x(Math.min(arr, req)) + '" x2="' + x(Math.max(arr, req)) + '" y1="66" y2="66" class="' + (ss >= 0 ? 'okl' : 'badl') + '"/>' +
        '<text x="' + Math.min(W2 - 70, Math.max(L0 + 70, (x(arr) + x(req)) / 2)) + '" y="84" text-anchor="middle" class="sv ' + (ss >= 0 ? 'ok' : 'bad') + '">setup slack ' + ss.toFixed(2) + '</text>' +
        lab(96, 'arrival, min') + seg(96, 0, v.tcq, 'b1', 'clock to Q') + seg(96, v.tcq, harr, 'b2', 'min logic delay') +
        lab(120, 'required (hold)') + seg(120, 0, hreq, 'b3', 'hold + skew + uncertainty') +
        '<line x1="' + x(Math.min(harr, hreq)) + '" x2="' + x(Math.max(harr, hreq)) + '" y1="148" y2="148" class="' + (hs >= 0 ? 'okl' : 'badl') + '"/>' +
        '<text x="' + Math.min(W2 - 70, Math.max(L0 + 70, (x(harr) + x(hreq)) / 2)) + '" y="166" text-anchor="middle" class="sv ' + (hs >= 0 ? 'ok' : 'bad') + '">hold slack ' + hs.toFixed(2) + '</text></svg>';
      el.querySelector('.wout').innerHTML = g;
      el.querySelector('.wnote').innerHTML = 'Setup: (T + skew &#8722; setup &#8722; uncertainty) &#8722; (clk&#8594;Q + max logic) = <b class="' + (ss >= 0 ? 'ok' : 'bad') + '">' + ss.toFixed(2) + ' ns</b>' +
        ' &#183; Hold: (clk&#8594;Q + min logic) &#8722; (hold + skew + uncertainty) = <b class="' + (hs >= 0 ? 'ok' : 'bad') + '">' + hs.toFixed(2) + ' ns</b>' +
        ' &#183; Fmax &#8776; <b>' + (1 / (v.tcq + v.dmax + v.su + v.un - v.sk)).toFixed(2) + ' GHz</b>. Notice: the period changes setup slack only; positive skew helps setup and hurts hold.';
    }
    el.oninput = e => { const k = e.target.dataset.k; if (k) { v[k] = +e.target.value; draw(); } };
    draw();
  };

  // ------------------------------------------------------------------ 4. valid/ready handshake
  W.axi = el => {
    const N = 12, PRE = {
      'Valid before ready': ['011111000000', '000011100000'], 'Ready before valid': ['000111000000', '011111111000'],
      'Back-to-back stream': ['011111100000', '011111111111'], 'Illegal: valid dropped': ['011010000000', '000001000000'] };
    let V = [], R = [];
    el.innerHTML = '<div class="wh"><b>VALID / READY handshake</b><span>click the cells to drive VALID (source) and READY (sink)</span></div>' +
      '<div class="wc"><label>Scenario <select data-k="pre">' + Object.keys(PRE).map(k => '<option>' + k + '</option>').join('') + '</select></label></div><div class="wout"></div><p class="wnote"></p>';
    const load = k => { V = PRE[k][0].split('').map(Number); R = PRE[k][1].split('').map(Number); draw(); };
    function draw() {
      // data: the source moves to the next beat after each transfer
      const D = []; let beat = 0; const bad = [];
      for (let c = 0; c < N; c++) { D.push(V[c] ? 'D' + beat : ''); if (V[c] && R[c]) beat++;
        if (c && V[c - 1] && !R[c - 1] && !V[c]) bad.push(c); }
      const cw = 44, x0 = 70, y = r => 24 + r * 34;
      let g = '<svg viewBox="0 0 ' + (x0 + N * cw + 10) + ' 160" class="axsvg">';
      for (let c = 0; c < N; c++) {
        g += '<text x="' + (x0 + c * cw + cw / 2) + '" y="14" class="sl" text-anchor="middle">' + (c + 1) + '</text>';
        const xf = V[c] && R[c]; if (xf) g += '<rect x="' + (x0 + c * cw) + '" y="18" width="' + cw + '" height="134" class="xfer"/>';
        if (bad.includes(c)) g += '<rect x="' + (x0 + c * cw) + '" y="18" width="' + cw + '" height="134" class="xbad"/>';
      }
      let clk = 'M' + x0 + ' ' + (y(0) + 16); for (let c = 0; c < N; c++) clk += ' V' + (y(0) + 2) + ' h' + cw / 2 + ' V' + (y(0) + 16) + ' h' + cw / 2;
      g += '<text x="6" y="' + (y(0) + 13) + '" class="wlab">clk</text><path d="' + clk + '" class="wclk2"/>';
      [['VALID', V, 1], ['READY', R, 2]].forEach(([n, A, r]) => {
        let p = ''; A.forEach((b, c) => { const yy = b ? y(r) + 2 : y(r) + 16; p += (c ? ' V' + yy : 'M' + x0 + ' ' + yy) + ' h' + cw; });
        g += '<text x="6" y="' + (y(r) + 13) + '" class="wlab">' + n + '</text><path d="' + p + '" class="wsig"/>';
        A.forEach((b, c) => g += '<rect x="' + (x0 + c * cw) + '" y="' + y(r) + '" width="' + cw + '" height="20" class="hit" data-r="' + r + '" data-c="' + c + '"/>');
      });
      g += '<text x="6" y="' + (y(3) + 13) + '" class="wlab">DATA</text>';
      let c = 0; while (c < N) { let j = c; while (j + 1 < N && D[j + 1] === D[c]) j++; if (D[c]) g += '<rect x="' + (x0 + c * cw + 2) + '" y="' + (y(3) + 2) + '" width="' + ((j - c + 1) * cw - 4) + '" height="16" rx="5" class="wbus2"/><text x="' + (x0 + (c + j + 1) * cw / 2) + '" y="' + (y(3) + 14) + '" class="sl" text-anchor="middle">' + D[c] + '</text>'; c = j + 1; }
      el.querySelector('.wout').innerHTML = g + '</svg>';
      const n = V.filter((b, i) => b && R[i]).length;
      el.querySelector('.wnote').innerHTML = '<b>' + n + '</b> transfer' + (n === 1 ? '' : 's') + ' (green: VALID and READY both high at the clock edge). ' +
        (bad.length ? '<span class="bad">&#9888; cycle ' + (bad[0] + 1) + ': VALID was withdrawn before READY accepted it. AXI forbids this: once VALID is high it must stay high (with stable data) until the handshake.</span>' : 'The source may not wait for READY before asserting VALID; the sink may wait for VALID before READY.');
    }
    el.onclick = e => { const r = e.target.dataset.r; if (!r) return; const c = +e.target.dataset.c; (r === '1' ? V : R)[c] ^= 1; draw(); };
    el.onchange = e => { if (e.target.dataset.k === 'pre') load(e.target.value); };
    load('Valid before ready');
  };

  // ------------------------------------------------------------------ 5. FIFO pointers, binary and Gray
  W.fifo = el => {
    const D = 8; let wp = 0, rp = 0, data = Array(D).fill(null), n = 0, msg = '';
    el.innerHTML = '<div class="wh"><b>FIFO pointers</b><span>depth 8, pointers with one extra wrap bit, binary and Gray</span></div>' +
      '<div class="wc"><button data-a="push">Push</button><button data-a="pop">Pop</button><button data-a="both">Push + pop</button><button data-a="fill">Fill</button><button data-a="reset">Reset</button></div><div class="wout"></div><p class="wnote"></p>';
    const bin = (v, w) => v.toString(2).padStart(w, '0'), gray = v => v ^ (v >> 1);
    function draw() {
      const full = (wp ^ rp) === D, empty = wp === rp, cx = 130, cy = 128, R = 80;
      let g = '<svg viewBox="0 0 480 256" class="fsvg">';
      for (let i = 0; i < D; i++) { const a0 = -Math.PI / 2 + i * 2 * Math.PI / D, a1 = a0 + 2 * Math.PI / D - 0.04;
        const p = (r, a) => (cx + r * Math.cos(a)).toFixed(1) + ' ' + (cy + r * Math.sin(a)).toFixed(1);
        g += '<path d="M' + p(R, a0) + ' A' + R + ' ' + R + ' 0 0 1 ' + p(R, a1) + ' L' + p(R - 34, a1) + ' A' + (R - 34) + ' ' + (R - 34) + ' 0 0 0 ' + p(R - 34, a0) + 'Z" class="' + (data[i] !== null ? 'fv' : 'fe') + '"/>';
        const am = (a0 + a1) / 2; g += '<text x="' + (cx + (R - 17) * Math.cos(am)) + '" y="' + (cy + (R - 17) * Math.sin(am) + 4) + '" class="sl" text-anchor="middle">' + (data[i] !== null ? data[i] : i) + '</text>'; }
      const mark = (ptr, cls, lab, off) => { const a = -Math.PI / 2 + ((ptr % D) + 0.5) * 2 * Math.PI / D; return '<line x1="' + (cx + (R + 4) * Math.cos(a)) + '" y1="' + (cy + (R + 4) * Math.sin(a)) + '" x2="' + (cx + (R + 22 + off) * Math.cos(a)) + '" y2="' + (cy + (R + 22 + off) * Math.sin(a)) + '" class="' + cls + '"/><text x="' + (cx + (R + 30 + off) * Math.cos(a)) + '" y="' + (cy + (R + 30 + off) * Math.sin(a) + 4) + '" class="sv ' + cls + '" text-anchor="middle">' + lab + '</text>'; };
      const inner = (ptr, cls, lab) => { const a = -Math.PI / 2 + ((ptr % D) + 0.5) * 2 * Math.PI / D; return '<line x1="' + (cx + (R - 38) * Math.cos(a)) + '" y1="' + (cy + (R - 38) * Math.sin(a)) + '" x2="' + (cx + 18 * Math.cos(a)) + '" y2="' + (cy + 18 * Math.sin(a)) + '" class="' + cls + '"/><text x="' + (cx + 8 * Math.cos(a)) + '" y="' + (cy + 8 * Math.sin(a) + 4) + '" class="sv ' + cls + '" text-anchor="middle">' + lab + '</text>'; };
      g += mark(wp, 'wpm', 'wr', 0) + inner(rp, 'rpm', 'rd');
      g += '<g class="ftab"><text x="260" y="40" class="sl">pointer   binary   Gray</text>' +
        '<text x="260" y="66" class="sv wpm">write     ' + bin(wp, 4) + '     ' + bin(gray(wp), 4) + '</text>' +
        '<text x="260" y="90" class="sv rpm">read      ' + bin(rp, 4) + '     ' + bin(gray(rp), 4) + '</text>' +
        '<text x="260" y="126" class="sv ' + (full ? 'bad' : '') + '">full  = ' + (full ? 1 : 0) + '</text><text x="350" y="126" class="sv ' + (empty ? 'ok' : '') + '">empty = ' + (empty ? 1 : 0) + '</text>' +
        '<text x="260" y="150" class="sl">count = ' + n + ' of ' + D + '</text></g></svg>';
      el.querySelector('.wout').innerHTML = g;
      el.querySelector('.wnote').innerHTML = (msg ? '<b>' + msg + '</b> ' : '') + 'Empty: the pointers are equal. Full: equal except the extra top bit. In Gray code exactly one bit changes per step, which is why the pointers can cross clock domains through two-flop synchronisers' + (full ? '; in Gray, full is "top two bits differ, the rest equal".' : '.');
    }
    let k = 0;
    const push = () => { if ((wp ^ rp) === D) { msg = 'Push refused: full.'; return false; } data[wp % D] = 'D' + (k++); wp = (wp + 1) % (2 * D); n++; return true; };
    const pop = () => { if (wp === rp) { msg = 'Pop refused: empty.'; return false; } data[rp % D] = null; rp = (rp + 1) % (2 * D); n--; return true; };
    el.onclick = e => { const a = e.target.dataset.a; if (!a) return; msg = '';
      if (a === 'push') push(); if (a === 'pop') pop();
      if (a === 'both') { const e0 = wp === rp; if (e0) { push(); msg = 'Empty: only the push happens.'; } else { pop(); push(); } }
      if (a === 'fill') while (push()); if (a === 'reset') { wp = rp = n = k = 0; data.fill(null); }
      if (a === 'fill') msg = 'Filled.';
      draw(); };
    draw();
  };

  // ------------------------------------------------------------------ 6. branch predictor: 2-bit counters vs 1-bit
  W.bpred = el => {
    const PRE = { 'Loop of 4 (TTTN repeated)': 'TTTNTTTNTTTNTTTN', 'Always taken': 'TTTTTTTTTTTT', 'Alternating': 'TNTNTNTNTNTN', 'Mostly taken, rare exit': 'TTTTTTTNTTTTTTTN' };
    const NAMES = ['strongly not taken', 'weakly not taken', 'weakly taken', 'strongly taken'];
    el.innerHTML = '<div class="wh"><b>Branch predictor</b><span>one branch, a 1-bit and a 2-bit saturating counter side by side</span></div>' +
      '<div class="wc"><label>Outcome pattern <select data-k="pre">' + Object.keys(PRE).map(k => '<option>' + k + '</option>').join('') + '</select></label>' +
      '<button data-a="T">Taken</button><button data-a="N">Not taken</button><button data-a="reset">Reset</button></div><div class="wout"></div><p class="wnote"></p>';
    let seq = [];
    function draw() {
      let c1 = 0, c2 = 1; const r1 = [], r2 = [];
      for (const o of seq) { const t = o === 'T';
        r1.push((c1 === 1) === t); c1 = t ? 1 : 0;
        r2.push((c2 >= 2) === t); c2 = t ? Math.min(3, c2 + 1) : Math.max(0, c2 - 1); }
      const row = (lab, r) => '<tr><td>' + lab + '</td>' + seq.map((o, i) => '<td class="' + (r[i] ? 'ok' : 'bad') + '">' + (r[i] ? '&#10003;' : '&#10007;') + '</td>').join('') + '</tr>';
      const fsm = [0, 1, 2, 3].map(i => '<span class="bst' + (i === c2 ? ' on' : '') + '">' + (i >> 1) + (i & 1) + '<small>' + NAMES[i] + '</small></span>').join('<i>&#8644;</i>');
      el.querySelector('.wout').innerHTML = '<table class="pipe-t"><tr><th>outcome</th>' + seq.map(o => '<th>' + o + '</th>').join('') + '</tr>' + row('1-bit', r1) + row('2-bit', r2) + '</table><div class="bfsm">' + fsm + '</div>';
      const a1 = r1.filter(Boolean).length, a2 = r2.filter(Boolean).length, n = seq.length || 1;
      el.querySelector('.wnote').innerHTML = seq.length ? '1-bit: <b>' + Math.round(100 * a1 / n) + '%</b> correct &#183; 2-bit: <b>' + Math.round(100 * a2 / n) + '%</b> correct. A loop exit costs the 1-bit predictor two mispredictions (the exit and the next entry); the 2-bit counter needs two wrong outcomes in a row to change its mind.' : 'Pick a pattern or click Taken / Not taken.';
    }
    el.onchange = e => { if (e.target.dataset.k === 'pre') { seq = PRE[e.target.value].split(''); draw(); } };
    el.onclick = e => { const a = e.target.dataset.a; if (!a) return; if (a === 'reset') seq = []; else if (seq.length < 24) seq.push(a); draw(); };
    seq = PRE['Loop of 4 (TTTN repeated)'].split(''); draw();
  };

  // ------------------------------------------------------------------ 7. MESI with two caches
  W.mesi = el => {
    el.innerHTML = '<div class="wh"><b>MESI coherence</b><span>two cores share one line; issue reads and writes and watch the states and bus messages</span></div>' +
      '<div class="wc"><button data-a="r0">Core 0 read</button><button data-a="w0">Core 0 write</button><button data-a="r1">Core 1 read</button><button data-a="w1">Core 1 write</button><button data-a="e0">Core 0 evict</button><button data-a="reset">Reset</button></div>' +
      '<div class="wout"></div><p class="wnote"></p>';
    let st = ['I', 'I'], mem = 0, val = [null, null], v = 0, log = [];
    const other = c => 1 - c;
    function op(a) {
      const c = +a[1], o = other(c); let m = '';
      if (a[0] === 'r') {
        if (st[c] !== 'I') m = 'Hit in ' + st[c] + ': no bus traffic.';
        else if (st[o] === 'M') { m = 'BusRd: core ' + o + ' has it Modified, supplies the data and writes it back; both end Shared.'; mem = val[o]; st = ['S', 'S']; val[c] = val[o]; }
        else if (st[o] === 'E' || st[o] === 'S') { m = 'BusRd: core ' + o + ' has a clean copy; both end Shared.'; st[o] = 'S'; st[c] = 'S'; val[c] = mem; }
        else { m = 'BusRd: no other copy, so the line is loaded Exclusive (a later write needs no bus message).'; st[c] = 'E'; val[c] = mem; }
      } else if (a[0] === 'w') {
        v++;
        if (st[c] === 'M') m = 'Hit in M: write locally.';
        else if (st[c] === 'E') m = 'E to M silently: no other copy exists, no bus message. This is what E buys.';
        else if (st[c] === 'S') { m = 'BusUpgr: invalidate core ' + o + '\'s copy, then write.'; st[o] = 'I'; val[o] = null; }
        else { m = 'BusRdX: read for ownership; core ' + o + (st[o] === 'M' ? ' supplies its dirty data and' : '') + ' invalidates its copy.'; if (st[o] === 'M') mem = val[o]; st[o] = 'I'; val[o] = null; }
        st[c] = 'M'; val[c] = 'v' + v;
      } else if (a[0] === 'e') { m = st[c] === 'M' ? 'Evict a Modified line: write it back to memory.' : 'Evict a clean line: just drop it.'; if (st[c] === 'M') mem = val[c]; st[c] = 'I'; val[c] = null; }
      log.unshift('core ' + a[1] + ' ' + ({ r: 'read', w: 'write', e: 'evict' })[a[0]] + ': ' + m); log = log.slice(0, 6); return m;
    }
    function draw() {
      const box = c => '<div class="mcache s' + st[c] + '"><span>core ' + c + ' cache</span><b>' + st[c] + '</b><em>' + ({ M: 'Modified (dirty, only copy)', E: 'Exclusive (clean, only copy)', S: 'Shared (clean)', I: 'Invalid' })[st[c]] + '</em><code>' + (val[c] === null ? '&#8211;' : (val[c] || 'v0')) + '</code></div>';
      el.querySelector('.wout').innerHTML = '<div class="mrow">' + box(0) + '<div class="mbus">bus</div>' + box(1) + '</div><div class="mmem">memory holds <code>' + (mem || 'v0') + '</code></div>';
      el.querySelector('.wnote').innerHTML = log.length ? log.map((l, i) => (i ? '<span class="old">' : '<b>') + l + (i ? '</span>' : '</b>')).join('<br>') : 'Both caches start Invalid. Try: core 0 read, core 0 write (silent!), core 1 read.';
    }
    el.onclick = e => { const a = e.target.dataset.a; if (!a) return; if (a === 'reset') { st = ['I', 'I']; mem = 0; val = [null, null]; v = 0; log = []; } else op(a); draw(); };
    draw();
  };

  // ------------------------------------------------------------------ 8. UART frame
  W.uart = el => {
    el.innerHTML = '<div class="wh"><b>UART frame</b><span>type a character; see the bits on the wire</span></div>' +
      '<div class="wc"><label>Character <input class="waddr wch" maxlength="1" value="A" style="max-width:60px"></label><label>Parity <select data-k="par"><option value="n">none</option><option value="e">even</option><option value="o">odd</option></select></label>' +
      '<label>Baud <select data-k="baud"><option>9600</option><option selected>115200</option><option>1000000</option></select></label><label>Receiver clock error <select data-k="err"><option value="0">0%</option><option value="2">2%</option><option value="4">4%</option><option value="6">6%</option></select></label></div>' +
      '<div class="wout"></div><p class="wnote"></p>';
    let par = 'n', baud = 115200, err = 0;
    function draw() {
      const ch = (el.querySelector('.wch').value || 'A').charCodeAt(0) & 255;
      const bits = [['start', 0]]; for (let i = 0; i < 8; i++) bits.push(['d' + i, (ch >> i) & 1]);
      const ones = bits.slice(1).reduce((a, b) => a + b[1], 0);
      if (par !== 'n') bits.push(['par', par === 'e' ? ones & 1 : 1 - (ones & 1)]);
      bits.push(['stop', 1]);
      const bw = 46, x0 = 40, W2 = x0 + (bits.length + 1) * bw;
      let p = 'M10 20 H' + x0, g = '';
      bits.forEach((b, i) => { const y = b[1] ? 20 : 56, x = x0 + i * bw; p += ' V' + y + ' H' + (x + bw);
        g += '<text x="' + (x + bw / 2) + '" y="84" class="sl" text-anchor="middle">' + b[0] + '</text><text x="' + (x + bw / 2) + '" y="102" class="sv" text-anchor="middle">' + b[1] + '</text>'; });
      p += ' V20 H' + (W2 - 4);
      // receiver sample points: mid-bit, drifting by err % per bit
      let samp = ''; const drift = err / 100;
      bits.forEach((b, i) => { const t = (i + 0.5) * (1 + drift), x = x0 + t * bw; const bi = Math.floor(t); const ok = bi === i;
        samp += '<line x1="' + x + '" x2="' + x + '" y1="12" y2="66" class="' + (ok ? 'smp' : 'smpbad') + '"/>'; });
      const lastOk = Math.floor((bits.length - 0.5) * (1 + drift)) === bits.length - 1;
      el.querySelector('.wout').innerHTML = '<svg viewBox="0 0 ' + W2 + ' 112" class="axsvg"><path d="' + p + '" class="wsig"/>' + samp + g + '</svg>';
      el.querySelector('.wnote').innerHTML = '\'' + String.fromCharCode(ch) + '\' = 0x' + ch.toString(16).padStart(2, '0') + ', sent LSB first. ' + bits.length + ' bits per character, so ' + Math.round(baud / bits.length) + ' characters/s at ' + baud + ' baud; one bit lasts ' + (1e6 / baud).toFixed(2) + ' &#181;s. ' +
        (err ? (lastOk ? 'With ' + err + '% clock error the receiver still samples every bit inside its cell (green).' : '<span class="bad">With ' + err + '% clock error the late samples fall into the next bit: a framing error.</span>') : 'Dashed lines: where the receiver samples, in the middle of each bit.');
    }
    el.oninput = e => { if (e.target.classList.contains('wch')) draw(); };
    el.onchange = e => { const k = e.target.dataset.k; if (k === 'par') par = e.target.value; if (k === 'baud') baud = +e.target.value; if (k === 'err') err = +e.target.value; draw(); };
    draw();
  };

  // ------------------------------------------------------------------ 9. roofline
  W.roofline = el => {
    const K = [['Vector add', 1 / 12], ['Dot product', 1 / 4], ['SpMV', 0.25], ['Stencil', 0.5], ['FFT', 2], ['GEMM, small tile', 8], ['GEMM, big tile', 64]];
    let P = 100, B = 50;
    el.innerHTML = '<div class="wh"><b>Roofline</b><span>peak compute and memory bandwidth decide which kernels are memory bound</span></div><div class="sgrid">' +
      '<label><span>Peak compute (GFLOP/s)</span><input type="range" data-k="P" min="10" max="2000" step="10" value="100"><b data-o="P"></b></label>' +
      '<label><span>Memory bandwidth (GB/s)</span><input type="range" data-k="B" min="5" max="1000" step="5" value="50"><b data-o="B"></b></label></div><div class="wout"></div><p class="wnote"></p>';
    function draw() {
      el.querySelector('[data-o="P"]').textContent = P; el.querySelector('[data-o="B"]').textContent = B;
      const W2 = 600, H = 260, lx = v => 50 + (Math.log10(v) + 2) / 5 * (W2 - 70), ly = v => H - 30 - (Math.log10(v) + 1) / 5 * (H - 50);
      const ridge = P / B;
      let g = '<svg viewBox="0 0 ' + W2 + ' ' + H + '" class="ssvg">';
      for (let e = -2; e <= 3; e++) g += '<line x1="' + lx(10 ** e) + '" x2="' + lx(10 ** e) + '" y1="10" y2="' + (H - 30) + '" class="rgrid"/><text x="' + lx(10 ** e) + '" y="' + (H - 12) + '" class="sl" text-anchor="middle">' + (10 ** e) + '</text>';
      for (let e = -1; e <= 4; e++) g += '<text x="44" y="' + (ly(10 ** e) + 4) + '" class="sl" text-anchor="end">' + (10 ** e) + '</text>';
      const x1 = 0.01, x2 = 1000;
      g += '<path d="M' + lx(x1) + ' ' + ly(Math.max(0.1, x1 * B)) + ' L' + lx(ridge) + ' ' + ly(P) + ' L' + lx(x2) + ' ' + ly(P) + '" class="roof"/>';
      g += '<line x1="' + lx(ridge) + '" x2="' + lx(ridge) + '" y1="' + ly(P) + '" y2="' + (H - 30) + '" class="edge"/><text x="' + (lx(ridge) + 4) + '" y="' + (H - 36) + '" class="sl">ridge ' + ridge.toFixed(1) + ' FLOP/B</text>';
      K.forEach(([n, ai], i) => { const perf = Math.min(P, ai * B), mb = ai < ridge;
        g += '<circle cx="' + lx(ai) + '" cy="' + ly(perf) + '" r="5" class="' + (mb ? 'kmb' : 'kcb') + '"><title>' + n + ': ' + perf.toFixed(1) + ' GFLOP/s</title></circle><text x="' + (lx(ai) + 7) + '" y="' + (ly(perf) - 6 - (i % 2) * 10) + '" class="sl">' + n + '</text>'; });
      g += '<text x="' + (W2 / 2) + '" y="' + (H) + '" class="sl" text-anchor="middle">arithmetic intensity (FLOP per byte)</text></svg>';
      el.querySelector('.wout').innerHTML = g;
      const mb = K.filter(k => k[1] < ridge).map(k => k[0]);
      el.querySelector('.wnote').innerHTML = 'Attainable = min(peak, intensity &#215; bandwidth). The ridge sits at <b>' + ridge.toFixed(1) + ' FLOP/byte</b>: ' + mb.length + ' of ' + K.length + ' kernels are memory bound (' + mb.join(', ') + '). Raise the compute peak and watch more kernels fall below the ridge: that is why accelerators fight for bandwidth and reuse.';
    }
    el.oninput = e => { const k = e.target.dataset.k; if (k) { if (k === 'P') P = +e.target.value; else B = +e.target.value; draw(); } };
    draw();
  };

  // ------------------------------------------------------------------ 10. SECDED (Hamming 8,4 plus overall parity)
  W.ecc = el => {
    let d = [1, 0, 1, 1], flips = new Set();
    el.innerHTML = '<div class="wh"><b>SECDED code</b><span>4 data bits, 3 Hamming parity bits, 1 overall parity; click bits to flip them</span></div>' +
      '<div class="wc"><span>Data:</span>' + [0, 1, 2, 3].map(i => '<button data-d="' + i + '"></button>').join('') + '<button data-a="clear">Clear errors</button></div><div class="wout"></div><p class="wnote"></p>';
    function enc() { // positions 1..7 Hamming, 0 overall
      const c = Array(8).fill(0); [c[3], c[5], c[6], c[7]] = d;
      c[1] = c[3] ^ c[5] ^ c[7]; c[2] = c[3] ^ c[6] ^ c[7]; c[4] = c[5] ^ c[6] ^ c[7];
      c[0] = c.slice(1).reduce((a, b) => a ^ b, 0); return c;
    }
    function draw() {
      el.querySelectorAll('[data-d]').forEach(b => b.textContent = 'd' + b.dataset.d + '=' + d[+b.dataset.d]);
      const c = enc(), r = c.map((b, i) => flips.has(i) ? b ^ 1 : b);
      const s = (r[1] ^ r[3] ^ r[5] ^ r[7]) | (r[2] ^ r[3] ^ r[6] ^ r[7]) << 1 | (r[4] ^ r[5] ^ r[6] ^ r[7]) << 2, op = r.reduce((a, b) => a ^ b, 0);
      const name = i => i === 0 ? 'P0' : [1, 2, 4].includes(i) ? 'p' + i : 'd' + [3, 5, 6, 7].indexOf(i);
      el.querySelector('.wout').innerHTML = '<div class="eccrow">' + r.map((b, i) => '<button class="eb' + ([0, 1, 2, 4].includes(i) ? ' par' : '') + (flips.has(i) ? ' fl' : '') + (s && s === i && op ? ' loc' : '') + '" data-f="' + i + '"><small>' + i + ' ' + name(i) + '</small>' + b + '</button>').join('') + '</div>' +
        '<p class="cad">syndrome = <b>' + s.toString(2).padStart(3, '0') + '</b> (' + s + ') &#183; overall parity ' + (op ? '<b class="bad">fails</b>' : '<b class="ok">holds</b>') + '</p>';
      let v;
      if (!s && !op) v = '<span class="ok">No error.</span>';
      else if (op) v = '<span class="ok">Single error at position ' + s + ' (' + name(s) + '): corrected by flipping it.</span>';
      else v = '<span class="bad">Syndrome is non-zero but overall parity holds: a double error. Detected, not correctable.</span>';
      el.querySelector('.wnote').innerHTML = v + ' The Hamming syndrome is the position of a single flipped bit; the extra overall parity tells one error (odd) from two (even). Real memories use 8 check bits for 64 data bits.';
    }
    el.onclick = e => { const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.d) { d[+b.dataset.d] ^= 1; flips.clear(); }
      if (b.dataset.f) { const i = +b.dataset.f; flips.has(i) ? flips.delete(i) : flips.add(i); }
      if (b.dataset.a === 'clear') flips.clear(); draw(); };
    draw();
  };

  // ------------------------------------------------------------------ 11. synchroniser MTBF
  W.mtbf = el => {
    const P = [['fc', 'Destination clock (MHz)', 500, 50, 3000, 50], ['fd', 'Data change rate (MHz)', 50, 1, 500, 1], ['tau', 'Flop time constant tau (ps)', 20, 5, 60, 1],
      ['t0', 'T0 window (ps)', 20, 5, 100, 1], ['n', 'Synchroniser stages', 2, 1, 4, 1], ['ov', 'Setup + clock-to-Q per stage (ps)', 120, 20, 400, 5]];
    const v = {}; P.forEach(p => v[p[0]] = p[2]);
    el.innerHTML = '<div class="wh"><b>Synchroniser MTBF</b><span>MTBF = e<sup>t/&#964;</sup> / (T0 &#183; f<sub>clk</sub> &#183; f<sub>data</sub>)</span></div><div class="sgrid">' +
      P.map(p => '<label><span>' + p[1] + '</span><input type="range" data-k="' + p[0] + '" min="' + p[3] + '" max="' + p[4] + '" step="' + p[5] + '" value="' + p[2] + '"><b data-o="' + p[0] + '"></b></label>').join('') + '</div><div class="wout"></div><p class="wnote"></p>';
    const human = s => s < 60 ? s.toExponential(1) + ' s' : s < 3600 * 24 ? (s / 3600).toFixed(1) + ' hours' : s < 3.15e7 * 1000 ? (s / 3.15e7).toFixed(1) + ' years' : '10^' + Math.log10(s / 3.15e7).toFixed(0) + ' years';
    function draw() {
      P.forEach(p => el.querySelector('[data-o="' + p[0] + '"]').textContent = v[p[0]]);
      const T = 1e6 / v.fc, rows = [];
      for (let n = 1; n <= 4; n++) { const t = n * T - n * v.ov; const m = t <= 0 ? 0 : Math.exp(t / v.tau) / (v.t0 * 1e-12 * v.fc * 1e6 * v.fd * 1e6); rows.push([n, t, m]); }
      el.querySelector('.wout').innerHTML = '<table class="pipe-t"><tr><th>stages</th><th>resolution time</th><th>MTBF</th></tr>' + rows.map(r => '<tr' + (r[0] === v.n ? ' class="cur"' : '') + '><td>' + r[0] + '</td><td>' + Math.max(0, r[1]).toFixed(0) + ' ps</td><td class="' + (r[2] > 3.15e7 * 100 ? 'ok' : 'bad') + '">' + (r[2] ? human(r[2]) : 'fails') + '</td></tr>').join('') + '</table>';
      const m = rows[v.n - 1][2];
      el.querySelector('.wnote').innerHTML = 'With ' + v.n + ' stage' + (v.n > 1 ? 's' : '') + ': MTBF &#8776; <b class="' + (m > 3.15e9 ? 'ok' : 'bad') + '">' + (m ? human(m) : 'fails') + '</b>. Every extra stage multiplies MTBF by e<sup>T/&#964;</sup>, which is why two flops are the minimum and three are used at high clock rates. Product lifetimes times units shipped set the target, typically far beyond the age of the universe per synchroniser.';
    }
    el.oninput = e => { const k = e.target.dataset.k; if (k) { v[k] = +e.target.value; draw(); } };
    draw();
  };

  // ------------------------------------------------------------------ 12. Booth radix-2 multiplier
  W.booth = el => {
    let A = 7, B = -3, step = 0;
    el.innerHTML = '<div class="wh"><b>Booth multiplication</b><span>radix-2, 8-bit signed; step through the add/subtract/shift</span></div>' +
      '<div class="wc"><label>Multiplicand <input class="waddr bm" type="number" min="-128" max="127" value="7" style="max-width:90px"></label><label>Multiplier <input class="waddr bq" type="number" min="-128" max="127" value="-3" style="max-width:90px"></label>' +
      '<button data-a="prev">&#9664;</button><button data-a="next">&#9654;</button><button data-a="all">All steps</button></div><div class="wout"></div><p class="wnote"></p>';
    const b8 = x => ((x & 255) >>> 0).toString(2).padStart(8, '0');
    function run() {
      let acc = 0, q = B & 255, q1 = 0; const m = A; const rows = [];
      for (let i = 0; i < 8; i++) {
        const pair = '' + (q & 1) + q1; let act = 'shift only';
        if (pair === '10') { acc = (acc - m) & 255; act = 'subtract M, shift'; } else if (pair === '01') { acc = (acc + m) & 255; act = 'add M, shift'; }
        const combined = (acc << 9) | (q << 1) | q1; const sign = acc & 128;
        let c = combined >> 1; if (sign) c |= 1 << 16;
        acc = (c >> 9) & 255; q = (c >> 1) & 255; q1 = c & 1;
        rows.push([i + 1, pair, act, b8(acc), b8(q), q1]);
      }
      let prod = (acc << 8) | q; if (prod & 0x8000) prod -= 0x10000; return [rows, prod];
    }
    function draw() {
      const [rows, prod] = run(), n = Math.min(step, 8);
      el.querySelector('.wout').innerHTML = '<table class="pipe-t"><tr><th>step</th><th>Q0 Q-1</th><th>action</th><th>A (high)</th><th>Q (low)</th><th>Q-1</th></tr><tr><td>0</td><td></td><td>start</td><td>00000000</td><td>' + b8(B) + '</td><td>0</td></tr>' +
        rows.slice(0, n).map(r => '<tr><td>' + r[0] + '</td><td>' + r[1] + '</td><td>' + r[2] + '</td><td><code>' + r[3] + '</code></td><td><code>' + r[4] + '</code></td><td>' + r[5] + '</td></tr>').join('') + '</table>';
      el.querySelector('.wnote').innerHTML = n === 8 ? 'Result A:Q = <b>' + prod + '</b> (' + A + ' &#215; ' + B + ' = ' + A * B + ')' + (prod === A * B ? ' <span class="ok">&#10003;</span>' : '') + '. Booth recodes runs of ones: only the edges of a run cost an add or subtract, so signed numbers need no correction step.' : 'Step ' + n + ' of 8. Look at Q0 and Q-1: 10 starts a run of ones (subtract), 01 ends it (add), 00 and 11 just shift.';
    }
    el.oninput = e => { const t = e.target; if (t.classList.contains('bm')) A = Math.max(-128, Math.min(127, +t.value || 0)); if (t.classList.contains('bq')) B = Math.max(-128, Math.min(127, +t.value || 0)); step = 0; draw(); };
    el.onclick = e => { const a = e.target.dataset.a; if (!a) return; if (a === 'next') step = Math.min(8, step + 1); if (a === 'prev') step = Math.max(0, step - 1); if (a === 'all') step = 8; draw(); };
    draw();
  };

  document.querySelectorAll('.wdg[data-w]').forEach(el => { const f = W[el.dataset.w]; if (f) try { f(el); } catch (e) { el.textContent = 'This widget could not start: ' + e.message; } });
})();
