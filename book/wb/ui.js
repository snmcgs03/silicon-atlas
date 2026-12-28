/* Silicon Atlas Workbench: the page. Yosys (WebAssembly) in a worker builds the netlists; the engine
   (engine.js) does simulation, timing and test; ngspice (WebAssembly) runs circuits. Nothing leaves the browser. */
(function () {
'use strict';
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const VER = '__VER__', qs = new URLSearchParams(location.search);
const YBASES = qs.get('yosys') ? [new URL(qs.get('yosys'), location.href).href]
  : ['https://cdn.jsdelivr.net/npm/@yowasp/yosys@' + VER + '/gen/', 'https://unpkg.com/@yowasp/yosys@' + VER + '/gen/'];
const VENDOR = new URL('assets/vendor/', location.href).href;
const SPICE_URLS = [VENDOR + 'eecircuit-engine.mjs', 'https://cdn.jsdelivr.net/npm/eecircuit-engine@1.9.0/dist/eecircuit-engine.mjs'];
const NLS_URLS = [VENDOR + 'netlistsvg.bundle.js', 'https://cdn.jsdelivr.net/npm/netlistsvg@1.0.2/built/netlistsvg.bundle.js'];
const ELK_URLS = [VENDOR + 'elk.bundled.js', 'https://cdn.jsdelivr.net/npm/elkjs@0.3.0/lib/elk.bundled.js'];
const SKIN_URLS = [VENDOR + 'netlistsvg-default.svg', 'https://cdn.jsdelivr.net/npm/netlistsvg@1.0.2/lib/default.svg'];

/* ---------------- tools ---------------- */
const TOOLS = [
  ['Design', [
    ['synth', 'Synthesise', 'Gates, flip-flops and logic depth after Yosys optimisation', ['A']],
    ['schem', 'Schematic', 'RTL blocks or gates; click a block to open it, any cell to find its source line', ['A', 'schem']],
    ['fsm', 'FSM viewer', 'Find the state machines: diagram, transition table, unreachable and dead-end states', ['A']],
    ['fpga', 'FPGA mapping', 'Map to iCE40 LUT4s or 6-input LUTs; LUT depth and a speed estimate', ['A', 'fpga']]]],
  ['Verify', [
    ['sim', 'Simulate', 'Run a stimulus, check outputs, see the waveform and toggle coverage', ['A', 'stim']],
    ['prove', 'Prove', 'Every assert inside `ifdef FORMAL holds for every input, N cycles from reset', ['A', 'cycles']],
    ['equiv', 'Equivalence', 'Prove design A and design B produce the same outputs', ['A', 'B', 'cycles']]]],
  ['Implement', [
    ['sta', 'Timing (STA)', 'Arrival times, slack, the critical path and Fmax from your SDC', ['A', 'sdc']],
    ['gds', 'Place & route (SKY130)', 'A real OpenROAD flow to GDSII: layout picture, timing, area, power (sign in)', ['A', 'gds']]]],
  ['Test (DFT)', [
    ['fsim', 'Fault simulation', 'Grade your stimulus: which stuck-at faults would it catch?', ['A', 'stim']],
    ['atpg', 'ATPG', 'Generate stuck-at tests with PODEM, prove redundancy, compact the set', ['A']],
    ['scan', 'Scan chains', 'Stitch the flip-flops into chains; pins, shift cycles and test time', ['A', 'scan']],
    ['lbist', 'Logic BIST', 'An LFSR feeds the logic, a MISR compresses the answers', ['A', 'lbist']],
    ['mbist', 'Memory BIST', 'March tests against stuck-at, transition, coupling and decoder faults', ['march']],
    ['diag', 'Fault diagnosis', 'A die fails on the tester: which defect explains the failing log?', ['A']]]],
  ['Analog', [
    ['spice', 'SPICE', 'Transient, DC and AC analysis with ngspice', ['spice']]]],
  ['Yosys', [
    ['script', 'Custom script', 'Your own Yosys commands on design A (a.v) and B (b.v)', ['A', 'B', 'script']]]],
];
const ALL = Object.fromEntries(TOOLS.flatMap(([g, l]) => l.map((t) => [t[0], { id: t[0], name: t[1], desc: t[2], panes: t[3], group: g }])));

/* ---------------- state ---------------- */
let S = { tool: 'sim', preset: Object.keys(WB_PRESETS)[0] };
try { Object.assign(S, JSON.parse(localStorage.getItem('atlas.wb') || '{}')); } catch (e) {}
const save = () => { try { localStorage.setItem('atlas.wb', JSON.stringify({ tool: S.tool, preset: S.preset, A: $('wbA').value, B: $('wbB').value, stim: $('wbStim').value, sdc: $('wbSdc').value, spice: $('wbSpice').value, march: $('wbMarch').value, script: $('wbScript').value })); } catch (e) {} };

/* ---------------- Yosys worker ---------------- */
const WORKER = `let run=null;
async function load(b){for(const x of b){try{const m=await import(x+'bundle.js');run=m.runYosys;return;}catch(e){}}throw new Error('Could not load Yosys');}
onmessage=async(e)=>{const d=e.data;try{if(!run){postMessage({t:'phase',m:'Loading Yosys (first run only, about 70 MB, then cached)'});await load(d.bases);}
let log='';const dec=new TextDecoder();const io={stdout:b=>{if(b)log+=dec.decode(b)},stderr:b=>{if(b)log+=dec.decode(b)},
fetchProgress:p=>{if(p&&p.totalLength)postMessage({t:'progress',done:p.doneLength,total:p.totalLength})}};
let out={};try{out=await run(['-s','run.ys'],Object.assign({},d.files,{'run.ys':d.script}),io)||{};}catch(err){log+='\\n[yosys exited: '+(err&&err.code!==undefined?err.code:err)+']';if(err&&err.files)out=err.files;}
const files={};for(const k of d.want||[]){if(out[k]!==undefined)files[k]=typeof out[k]==='string'?out[k]:dec.decode(out[k]);}
postMessage({t:'done',log:log.replace(/\\x1b\\[[0-9;]*m/g,''),files});}catch(err){postMessage({t:'fatal',m:String(err&&err.message||err)});}};`;
let worker = null, pending = null;
function yosys(files, script, want) {
  if (!worker) {
    worker = new Worker(URL.createObjectURL(new Blob([WORKER], { type: 'text/javascript' })), { type: 'module' });
    worker.onmessage = (e) => { const d = e.data;
      if (d.t === 'progress') status('Downloading Yosys: ' + Math.round(100 * d.done / d.total) + '%');
      else if (d.t === 'phase') status(d.m);
      else if (pending) { const p = pending; pending = null; p(d); } };
  }
  return new Promise((r) => { pending = r; worker.postMessage({ files, script, want, bases: YBASES }); });
}
const NETSCRIPT = 'read_verilog -sv a.v\nhierarchy -top top\nsynth -flatten -noabc -top top\nasync2sync\ndfflegalize -cell $_DFF_P_ 01 -cell $_DFF_N_ 01\nopt_clean -purge\nsetundef -undriven -zero\nwrite_json net.json\n';
let netCache = { src: null, net: null, json: null };
async function netlist() {
  const A = $('wbA').value;
  if (netCache.src === A) return netCache;
  status('Synthesising with Yosys');
  const d = await yosys({ 'a.v': A }, NETSCRIPT, ['net.json']);
  if (d.t === 'fatal') throw new Error(d.m);
  if (!d.files['net.json']) throw new Error(errorsOf(d.log));
  const json = JSON.parse(d.files['net.json']);
  netCache = { src: A, json, net: WB.build(json, 'top') };
  return netCache;
}
const errorsOf = (log) => { const e = log.split('\n').filter((x) => /ERROR|error:|syntax/i.test(x)); return e.length ? e.join('\n') : log.slice(-3000); };

/* ---------------- helpers ---------------- */
function status(m) { $('wbS').textContent = m; }
function out(h) { $('wbR').innerHTML = h; }
const box = (cls, h) => `<div class="lr ${cls}">${h}</div>`;
const kv = (pairs) => '<div class="wbkv">' + pairs.map(([k, v, c]) => `<div${c ? ` class="${c}"` : ''}><b>${v}</b><span>${k}</span></div>`).join('') + '</div>';
const pct = (x) => (100 * x).toFixed(x > 0.999 && x < 1 ? 2 : 1) + '%';
const fmtv = (v, w) => (w === 1 ? String(v) : (w <= 4 ? String(v) : '0x' + v.toString(16)));
function download(name, text, type = 'text/plain') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); }
function table(head, rows, cls = '') { return `<table class="wbt ${cls}"><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</table>`; }
async function loadScript(urls, global) {
  if (window[global]) return window[global];
  for (const u of urls) { try { await new Promise((ok, no) => { const s = document.createElement('script'); s.src = u; s.onload = ok; s.onerror = no; document.head.appendChild(s); }); if (window[global]) return window[global]; } catch (e) {} }
  throw new Error('could not load ' + global);
}
async function fetchText(urls) { for (const u of urls) { try { const r = await fetch(u); if (r.ok) return await r.text(); } catch (e) {} } throw new Error('could not load ' + urls[0]); }

/* ---------------- waveform (SVG) ---------------- */
function wave(sim, opts = {}) {
  const rows = sim.sigs, n = sim.trace.length, cw = Math.max(14, Math.min(46, 900 / Math.max(1, n))), lw = 120, rh = 30, H = (rows.length + 1) * rh + 10, W = lw + n * cw + 10;
  const bad = new Set(sim.checks.filter((c) => !c.ok).map((c) => c.cycle + ':' + c.sig));
  let s = `<svg class="wbwave" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" xmlns="http://www.w3.org/2000/svg">`;
  s += `<text x="6" y="${rh - 10}" class="wn">clk</text>`;
  let d = `M${lw},${rh - 6}`;
  for (let t = 0; t < n; t++) { const x = lw + t * cw; d += ` L${x},${rh - 6} L${x},${rh - 22} L${x + cw / 2},${rh - 22} L${x + cw / 2},${rh - 6}`; }
  s += `<path d="${d} L${lw + n * cw},${rh - 6}" class="wc"/>`;
  for (let t = 0; t < n; t += Math.max(1, Math.round(60 / cw))) s += `<text x="${lw + t * cw + 2}" y="${H - 2}" class="wt">${t}</text>`;
  rows.forEach((sg, i) => {
    const y0 = (i + 1) * rh + 4, y1 = y0 + rh - 10;
    s += `<text x="6" y="${y1 - 4}" class="wn ${sg.dir}">${esc(sg.name)}${sg.width > 1 ? `[${sg.width - 1}:0]` : ''}</text>`;
    if (sg.width === 1) {
      let p = '';
      for (let t = 0; t < n; t++) { const v = sim.trace[t][sg.name], y = v ? y0 : y1, x = lw + t * cw; p += (t ? ` L${x},${y}` : `M${x},${y}`) + ` L${x + cw},${y}`; }
      s += `<path d="${p}" class="w1"/>`;
    } else {
      let t = 0;
      while (t < n) { let u = t + 1; while (u < n && sim.trace[u][sg.name] === sim.trace[t][sg.name]) u++;
        const x0 = lw + t * cw, x1 = lw + u * cw, m = (y0 + y1) / 2;
        s += `<path d="M${x0 + 3},${y0} L${x1 - 3},${y0} L${x1},${m} L${x1 - 3},${y1} L${x0 + 3},${y1} L${x0},${m} Z" class="wb"/>`;
        { const lab = fmtv(sim.trace[t][sg.name], sg.width); if (x1 - x0 > lab.length * 6.6 + 8) s += `<text x="${(x0 + x1) / 2}" y="${m + 4}" class="wv">${lab}</text>`; }
        t = u; }
    }
    for (let t = 0; t < n; t++) if (bad.has(t + ':' + sg.name)) s += `<rect x="${lw + t * cw}" y="${y0 - 3}" width="${cw}" height="${rh - 4}" class="wbad"/>`;
  });
  return s + '</svg>';
}

/* ---------------- runners ---------------- */
const R = {};
R.synth = async () => {
  const d = await yosys({ 'a.v': $('wbA').value }, 'read_verilog -sv a.v\nhierarchy -top top\nsynth -flatten -noabc -top top\nopt -full\nopt_clean -purge\ntee -o stat.txt stat\nwrite_verilog -noattr gates.v\n', ['stat.txt', 'gates.v']);
  if (!d.files['stat.txt']) return out(box('err', '<b>Yosys stopped</b><pre class="lerr">' + esc(errorsOf(d.log)) + '</pre>'));
  const { net } = await netlist(), st = WB.stats(net);
  out(kv([['cells', st.cells], ['logic gates', st.gates], ['flip-flops', st.flops], ['logic levels', st.depth]]) +
    table(['Cell', 'Count', 'SKY130 equivalent'], Object.entries(st.byType).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, v, WB.CELLNAME[k] || ''])) +
    `<div class="lbtns"><button class="btn-ghost2" id="wbDl">Download gate-level Verilog</button></div><details><summary>Yosys statistics</summary><pre class="lerr">${esc(d.files['stat.txt'])}</pre></details>` +
    '<p class="wbnote">Generic gates before technology mapping (ABC does not run in the browser). Logic levels count gates on the deepest path between flip-flops or ports.</p>');
  $('wbDl').onclick = () => download('top_gates.v', d.files['gates.v']);
};
/* where a cell or wire came from: Yosys src attributes look like "a.v:12.5-14.20" (several joined by |) */
function srcLines(src) {
  if (!src) return null; let lo = Infinity, hi = 0;
  for (const part of String(src).split('|')) { const m = part.match(/a\.v:(\d+)\.\d+-(\d+)\.\d+/); if (m) { lo = Math.min(lo, +m[1]); hi = Math.max(hi, +m[2]); } }
  return hi ? [lo, hi] : null;
}
function showSource(lines) {
  const ta = $('wbA'), L = ta.value.split('\n'); if (!lines) return;
  const [lo, hi] = lines; let a = 0; for (let k = 0; k < lo - 1 && k < L.length; k++) a += L[k].length + 1;
  let b = a; for (let k = lo - 1; k < hi && k < L.length; k++) b += L[k].length + 1;
  ta.focus({ preventScroll: true }); ta.setSelectionRange(a, Math.max(a, b - 1));
  const lh = parseFloat(getComputedStyle(ta).lineHeight) || 20; ta.scrollTop = Math.max(0, (lo - 3) * lh);
  ta.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}
let SCH = null;   // { json, src: {module: {cell: src}}, types: {module: {cell: type}}, path: [module, ...] }
R.schem = async () => {
  const gates = $('wbSchem').value === 'gates';
  const script = gates ? NETSCRIPT.replace('async2sync\ndfflegalize -cell $_DFF_P_ 01 -cell $_DFF_N_ 01\n', '') : 'read_verilog -sv a.v\nhierarchy -top top\nprep -top top\nopt -full\nopt_clean -purge\nwrite_json net.json\n';
  const d = await yosys({ 'a.v': $('wbA').value }, script, ['net.json']);
  if (!d.files['net.json']) return out(box('err', '<b>Yosys stopped</b><pre class="lerr">' + esc(errorsOf(d.log)) + '</pre>'));
  const json = JSON.parse(d.files['net.json']), src = {}, types = {};
  for (const [mn, m] of Object.entries(json.modules)) { src[mn] = {}; types[mn] = {};
    for (const [cn, c] of Object.entries(m.cells || {})) { src[mn][cn] = (c.attributes || {}).src || ''; types[mn][cn] = c.type; }
    src[mn]['$module'] = (m.attributes || {}).src || ''; }
  SCH = { json, src, types, path: ['top'], gates };
  await drawSchem();
};
async function drawSchem() {
  const { json, src, types, path, gates } = SCH, mod = path[path.length - 1];
  const view = { creator: json.creator, modules: {} };
  for (const [mn, m] of Object.entries(json.modules)) {        // netlistsvg draws the module marked top
    const c2 = {}; for (const [cn, c] of Object.entries(m.cells || {})) c2[cn] = Object.assign({}, c, { attributes: {} });
    const n2 = {}; for (const [nn, n] of Object.entries(m.netnames || {})) n2[nn] = Object.assign({}, n, { attributes: {} });
    view.modules[mn] = Object.assign({}, m, { attributes: mn === mod ? { top: 1 } : {}, cells: c2, netnames: n2 });
  }
  const cells = Object.keys(json.modules[mod].cells || {}).length;
  if (cells > 400) return out(box('bad', `<b>${cells} cells is too many to draw clearly.</b> Try the RTL view, open a submodule, or a smaller block.`));
  status('Drawing (netlistsvg + ELK layout)');
  await loadScript(ELK_URLS, 'ELK');
  const [nls, skin] = await Promise.all([loadScript(NLS_URLS, 'netlistsvg'), fetchText(SKIN_URLS)]);
  const svg = await nls.render(skin, view);
  const crumbs = path.map((m, k) => k === path.length - 1 ? `<b>${esc(m)}</b>` : `<a href="#" data-up="${k}">${esc(m)}</a>`).join(' &#8250; ');
  const subs = Object.entries(types[mod]).filter(([, t]) => json.modules[t]).map(([cn, t]) => `<a href="#" data-cell="${esc(cn)}">${esc(cn)} (${esc(t)})</a>`);
  out(`<div class="wbcrumb">Module: ${crumbs}${subs.length ? ` &#183; open: ${subs.join(', ')}` : ''}</div>`
    + `<div class="wbsch" id="wbSch">${svg}</div><div class="wbprobe" id="wbProbe">Click a cell to see where it comes from in the source${subs.length ? '; double-click a block to open it' : ''}.</div>`
    + `<div class="lbtns"><button class="btn-ghost2" id="wbDl">Download SVG</button></div><p class="wbnote">${cells} ${gates ? 'gates and flip-flops' : 'RTL blocks'} in <code>${esc(mod)}</code>; drawn by netlistsvg with the ELK layout engine.${gates ? ' The gate view is flattened, so there are no submodules to open.' : ''}</p>`);
  $('wbDl').onclick = () => download(mod + '_schematic.svg', svg, 'image/svg+xml');
  const open = (cn) => { const t = types[mod][cn]; if (json.modules[t]) { SCH.path = path.concat(t); drawSchem().then(() => status('Opened ' + t)); return true; } return false; };
  $('wbR').querySelector('.wbcrumb').onclick = (e) => { const a = e.target.closest('a'); if (!a) return; e.preventDefault();
    if (a.dataset.up) { SCH.path = path.slice(0, +a.dataset.up + 1); drawSchem(); } else if (a.dataset.cell) open(a.dataset.cell); };
  const host = $('wbSch');
  const cellOf = (e) => {   // the cell under the pointer, also when the click lands in the blank inside a symbol
    const g = e.target.closest('g[id^="cell_"]'); if (g && host.contains(g)) return g;
    let best = null, area = Infinity;
    for (const c of host.querySelectorAll('g[id^="cell_"]')) { const b = c.getBoundingClientRect();
      if (e.clientX >= b.left - 2 && e.clientX <= b.right + 2 && e.clientY >= b.top - 2 && e.clientY <= b.bottom + 2 && b.width * b.height < area) { best = c; area = b.width * b.height; } }
    return best; };
  host.onclick = (e) => { const g = cellOf(e); if (!g) return; const cn = g.id.slice(5);
    host.querySelectorAll('.wbsel').forEach((x) => x.classList.remove('wbsel')); g.classList.add('wbsel');
    const lines = srcLines(src[mod][cn]), t = types[mod][cn];
    $('wbProbe').innerHTML = `<b>${esc(cn)}</b>${t ? ` &#183; <code>${esc(t)}</code>` : ' &#183; port'}${lines ? ` &#183; source line${lines[0] === lines[1] ? ' ' + lines[0] : 's ' + lines[0] + '&#8211;' + lines[1]}` : ' &#183; no source location'}${json.modules[t] ? ' &#183; <a href="#" id="wbOpen">open this module</a>' : ''}`;
    const o = $('wbOpen'); if (o) o.onclick = (ev) => { ev.preventDefault(); open(cn); };
    showSource(lines); };
  host.ondblclick = (e) => { const g = cellOf(e); if (g) open(g.id.slice(5)); };
}

/* ---------------- FSM viewer ---------------- */
// Yosys finds state registers (fsm_detect), extracts them into $fsm cells (fsm_extract) and the cell's
// parameters hold the state codes and the transition table; everything below decodes those parameters.
const FSMSCRIPT = (mark) => 'read_verilog -sv a.v\nhierarchy -top top\nproc\nflatten\nopt -nosdff -nodffe\n'
  + mark.map((w) => `setattr -set fsm_encoding "auto" top/w:${w}\n`).join('') + 'fsm_detect\nfsm_extract\nwrite_json fsm.json\n';
const pint = (v) => (typeof v === 'number' ? v : parseInt(String(v).replace(/[^01]/g, '0'), 2) || 0);
function stateNames(srcText) {
  // value -> name, from localparam/parameter lists and enum declarations
  const t = srcText.replace(/\/\/[^\n]*/g, '').replace(/\/\*[\s\S]*?\*\//g, ''), groups = [];
  const num = (x) => { x = x.trim().replace(/_/g, ''); let m;
    if ((m = x.match(/^\d*\s*'\s*[sS]?([bBoOdDhH])\s*([0-9a-fA-F]+)$/))) return parseInt(m[2], { b: 2, o: 8, d: 10, h: 16 }[m[1].toLowerCase()]);
    if (/^\d+$/.test(x)) return parseInt(x, 10); return null; };
  for (const m of t.matchAll(/\b(?:localparam|parameter)\b([^;]*);/g)) {
    const g = []; for (const it of m[1].replace(/^\s*(?:logic|reg|bit|int|integer)?\s*(?:\[[^\]]*\])?/, '').split(',')) { const q = it.match(/([A-Za-z_]\w*)\s*=\s*(.+)$/); if (q && num(q[2]) !== null) g.push([q[1], num(q[2])]); }
    if (g.length) groups.push(g); }
  for (const m of t.matchAll(/\benum\b[^{]*\{([^}]*)\}/g)) {
    const g = []; let v = 0; for (const it of m[1].split(',')) { const q = it.trim().match(/^([A-Za-z_]\w*)\s*(?:=\s*(.+))?$/); if (!q) continue; if (q[2] !== undefined && num(q[2]) !== null) v = num(q[2]); g.push([q[1], v]); v++; }
    if (g.length) groups.push(g); }
  const use = (n) => (t.match(new RegExp('\\b' + n + '\\b\\s*:|<=\\s*' + n + '\\b|=\\s*' + n + '\\b\\s*;', 'g')) || []).length;
  return { groups, use };
}
function decodeFsm(cell, mod, srcText) {
  const P = cell.parameters, nIn = pint(P.CTRL_IN_WIDTH), nOut = pint(P.CTRL_OUT_WIDTH), sb = pint(P.STATE_BITS), ns = pint(P.STATE_NUM), lg = pint(P.STATE_NUM_LOG2), nt = pint(P.TRANS_NUM);
  const st = String(P.STATE_TABLE), codes = [];
  for (let k = 0; k < ns; k++) codes.push(st.slice(st.length - (k + 1) * sb, st.length - k * sb));
  const rstRaw = String(P.STATE_RST), rst = /^[01]+$/.test(rstRaw) ? pint(rstRaw) : -1;
  const tt = String(P.TRANS_TABLE), w = lg + nIn + lg + nOut, trans = [];
  for (let k = 0; k < nt; k++) { const e = tt.slice(tt.length - (k + 1) * w, tt.length - k * w);
    trans.push({ from: parseInt(e.slice(0, lg), 2), cond: e.slice(lg, lg + nIn), to: parseInt(e.slice(lg + nIn, lg + nIn + lg), 2) }); }
  // names of the control inputs: CTRL_IN bit k is cond[nIn-1-k]
  const bitName = {}; for (const [nn, n] of Object.entries(mod.netnames)) n.bits.forEach((b, i) => { if (typeof b === 'number' && (!bitName[b] || bitName[b][0] === '$')) bitName[b] = n.bits.length > 1 ? `${nn}[${i}]` : nn; });
  const inNames = (cell.connections.CTRL_IN || []).map((b) => (bitName[b] || '?').replace(/^\\/, ''));
  const condText = (c) => { const terms = []; for (let k = 0; k < nIn; k++) { const ch = c[nIn - 1 - k], nm = inNames[k][0] === '$' ? `(internal ${k})` : inNames[k]; if (ch === '1') terms.push(nm); else if (ch === '0') terms.push('!' + nm); } return terms.length ? terms.join(' & ') : 'always'; };
  // a synchronous reset shows up as a control input that sends every state to the reset state: take it out of the graph
  let srst = null;
  if (rst >= 0) for (let k = 0; k < nIn && !srst; k++) for (const act of ['1', '0']) {
    const pos = nIn - 1 - k, on = trans.filter((t) => t.cond[pos] === act);
    if (/rst|reset/i.test(inNames[k]) && on.length && on.every((t) => t.to === rst) && new Set(on.map((t) => t.from)).size === ns) {
      srst = { name: inNames[k], act };
      for (let i = trans.length - 1; i >= 0; i--) if (trans[i].cond[pos] === act) trans.splice(i, 1);
      trans.forEach((t) => { t.cond = t.cond.slice(0, pos) + '-' + t.cond.slice(pos + 1); });
      break; } }
  trans.forEach((t) => { t.text = condText(t.cond); });
  // state names
  const { groups, use } = stateNames(srcText), vals = codes.map((c) => parseInt(c, 2));
  let best = null; for (const g of groups) { const hit = vals.filter((v) => g.some(([, x]) => x === v)).length; const sc = hit * 100 + g.reduce((s, [n]) => s + use(n), 0); if (hit >= Math.max(1, ns - 1) && (!best || sc > best.sc)) best = { g, sc }; }
  const names = vals.map((v, k) => { if (best) { const c = best.g.filter(([, x]) => x === v); if (c.length) return c.sort((a, b) => use(b[0]) - use(a[0]))[0][0]; } return `${sb}'b${codes[k]}`; });
  const declaredUnused = best ? best.g.filter(([n, x]) => !vals.includes(x)).map(([n, x]) => `${n} (${x})`) : [];
  // graph analysis
  const edges = {}; for (const t of trans) { const key = t.from + '>' + t.to; (edges[key] = edges[key] || []).push(t.text); }
  const reach = new Set(); if (rst >= 0) { const q = [rst]; reach.add(rst); while (q.length) { const s = q.shift(); for (const t of trans) if (t.from === s && !reach.has(t.to)) { reach.add(t.to); q.push(t.to); } } }
  const exits = (s) => trans.some((t) => t.from === s && t.to !== s);
  const states = codes.map((c, k) => ({ k, code: c, name: names[k], reset: k === rst, unreachable: rst >= 0 && !reach.has(k), deadend: !exits(k) }));
  return { reg: String(P.NAME).replace(/^\\/, ''), sb, states, trans, edges, rst, arst: (cell.connections.ARST || []).some((b) => b !== '0' && b !== 'x'), arstPol: pint(P.ARST_POLARITY),
    arstName: (bitName[(cell.connections.ARST || [])[0]] || '').replace(/^\\/, ''), inNames, srst, unusedCodes: (1 << sb) - ns, declaredUnused };
}
function fsmSvg(F) {
  const n = F.states.length, R = Math.max(110, n * 26), cx = R + 110, cy = R + 100, W = 2 * cx, H = 2 * cy, r = 26;
  // place states round a circle in breadth-first order from reset, so most arrows join neighbours; unreachable states last
  const order = [], seen = new Set(), q = F.rst >= 0 ? [F.rst] : [];
  if (F.rst >= 0) seen.add(F.rst);
  while (q.length) { const s = q.shift(); order.push(s); for (const t of F.trans) if (t.from === s && !seen.has(t.to)) { seen.add(t.to); q.push(t.to); } }
  F.states.forEach((s) => { if (!seen.has(s.k)) order.push(s.k); });
  const pos = []; order.forEach((k, i) => { const a = -Math.PI / 2 + 2 * Math.PI * i / n; pos[k] = [cx + R * Math.cos(a), cy + R * Math.sin(a)]; });
  let g = `<svg class="wbfsm" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" xmlns="http://www.w3.org/2000/svg"><defs><marker id="fa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" class="fah"/></marker></defs>`;
  const short = (s) => (s.length > 30 ? s.slice(0, 28) + '&#8230;' : s);
  for (const [key, conds] of Object.entries(F.edges)) {
    const [a, b] = key.split('>').map(Number), label = conds.length > 1 ? conds.join(' | ') : conds[0];
    if (a === b) { const [x, y] = pos[a], ang = Math.atan2(y - cy, x - cx), ux = Math.cos(ang), uy = Math.sin(ang), bx = x + ux * r, by = y + uy * r;
      const p1 = [bx + (-uy) * 12 + ux * 44, by + ux * 12 + uy * 44], p2 = [bx - (-uy) * 12 + ux * 44, by - ux * 12 + uy * 44];
      g += `<path d="M${x + ux * r - uy * 9},${y + uy * r + ux * 9} C${p1} ${p2} ${x + ux * r + uy * 9},${y + uy * r - ux * 9}" class="fe" marker-end="url(#fa)"><title>${esc(label)}</title></path>`;
      g += `<text x="${x + ux * (r + 58)}" y="${y + uy * (r + 58) + 4}" class="fl" text-anchor="middle"><title>${esc(label)}</title>${short(esc(label))}</text>`; continue; }
    const [x1, y1] = pos[a], [x2, y2] = pos[b], dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy), nx = -dy / L, ny = dx / L, bend = 26;
    const mx = (x1 + x2) / 2 + nx * bend, my = (y1 + y2) / 2 + ny * bend;
    const s1 = [x1 + (mx - x1) / Math.hypot(mx - x1, my - y1) * r, y1 + (my - y1) / Math.hypot(mx - x1, my - y1) * r], s2 = [x2 + (mx - x2) / Math.hypot(mx - x2, my - y2) * (r + 2), y2 + (my - y2) / Math.hypot(mx - x2, my - y2) * (r + 2)];
    g += `<path d="M${s1} Q${mx},${my} ${s2}" class="fe" marker-end="url(#fa)"><title>${esc(label)}</title></path>`;
    g += `<text x="${mx + nx * 6}" y="${my + ny * 6 + 4}" class="fl" text-anchor="middle"><title>${esc(label)}</title>${short(esc(label))}</text>`;
  }
  F.states.forEach((s, i) => { const [x, y] = pos[i], cls = s.unreachable ? 'fu' : s.deadend ? 'fd' : 'fn';
    if (s.reset) { const ang = Math.atan2(y - cy, x - cx) - Math.PI / 2;   // from the side, clear of a self-loop
      g += `<path d="M${x + Math.cos(ang) * (r + 34)},${y + Math.sin(ang) * (r + 34)} L${x + Math.cos(ang) * (r + 3)},${y + Math.sin(ang) * (r + 3)}" class="fe fr" marker-end="url(#fa)"/><text x="${x + Math.cos(ang) * (r + 40)}" y="${y + Math.sin(ang) * (r + 40) - 4}" class="fl" text-anchor="end">reset</text>`; }
    g += `<circle cx="${x}" cy="${y}" r="${r}" class="${cls}"/>${s.reset ? `<circle cx="${x}" cy="${y}" r="${r - 4}" class="${cls} fin"/>` : ''}`;
    g += `<text x="${x}" y="${y + 4}" class="fs" text-anchor="middle"><title>${esc(s.name)} = ${s.code}</title>${esc(s.name.length > 9 ? s.name.slice(0, 8) + '…' : s.name)}</text>`; });
  return g + '</svg>';
}
R.fsm = async () => {
  const A = $('wbA').value;
  let d = await yosys({ 'a.v': A }, FSMSCRIPT([]), ['fsm.json']);
  if (!d.files['fsm.json']) return out(box('err', '<b>Yosys stopped</b><pre class="lerr">' + esc(errorsOf(d.log)) + '</pre>'));
  // a state register that drives a port, or whose users would not gain from recoding, is skipped by fsm_detect: mark it and run again
  const skipped = [...d.log.matchAll(/Not marking top\.(\S+) as FSM state register:\n((?:\s{4}.*\n)+)/g)].map((m) => [m[1], m[2].trim().split('\n').map((x) => x.trim())]);
  const markable = skipped.filter(([, why]) => why.every((x) => /connected to module port|benefit from recoding/.test(x))).map(([w]) => w);
  if (markable.length) d = await yosys({ 'a.v': A }, FSMSCRIPT(markable), ['fsm.json']);
  const mod = JSON.parse(d.files['fsm.json'] || '{"modules":{"top":{"cells":{},"netnames":{}}}}').modules.top;
  const fsms = Object.values(mod.cells || {}).filter((c) => c.type === '$fsm').map((c) => decodeFsm(c, mod, A));
  const why = skipped.filter(([w]) => !markable.includes(w)).map(([w, r]) => `<li><code>${esc(w)}</code>: ${esc(r.join(' '))}</li>`).join('');
  if (!fsms.length) return out(box('bad', '<b>No state machine found.</b> Yosys looks for a register that is loaded only with constants or with its own value, through a multiplexer tree, and that controls logic by comparisons.')
    + (why ? `<p>Registers Yosys looked at and skipped:</p><ul>${why}</ul>` : '')
    + '<p class="wbnote">Typical reasons: the next state is computed arithmetically (a counter is not an FSM), the state register is assigned from an input, or the states are stored in a memory. Write the next state as constants in a case statement.</p>');
  let h = '';
  for (const F of fsms) {
    const rs = F.rst >= 0 ? F.states[F.rst].name : null, unr = F.states.filter((s) => s.unreachable), dead = F.states.filter((s) => s.deadend);
    h += `<h4>State register <code>${esc(F.reg)}</code>${markable.includes(F.reg) ? ' <small>(drives a port; marked for the viewer)</small>' : ''}</h4>`;
    h += kv([['states', F.states.length], ['transitions', Object.keys(F.edges).length], ['state bits', F.sb], ['reset state', rs ? esc(rs) : 'none found', rs ? '' : 'neg'], ['unreachable', unr.length, unr.length ? 'neg' : ''], ['dead-end', dead.length, dead.length ? 'neg' : '']]);
    h += `<div class="wbsch">${F.states.length <= 24 ? fsmSvg(F) : '<p>More than 24 states: see the table.</p>'}</div>`;
    h += '<div class="wbleg"><span><i style="background:#2fa86a"></i>state</span><span><i style="background:#e0a030"></i>dead end (never leaves)</span><span><i style="background:#e2503c"></i>unreachable from reset</span><span>double circle: reset state</span></div>';
    const notes = [];
    if (F.arst) notes.push(`Asynchronous reset on <code>${esc(F.arstName)}</code> (active ${F.arstPol ? 'high' : 'low'}) goes to ${esc(rs || '?')}.`);
    if (F.srst) notes.push(`Synchronous reset: <code>${esc(F.srst.name)}</code> = ${F.srst.act} sends every state to ${esc(rs)}; those transitions are left out of the diagram and the table.`);
    if (rs === null) notes.push('No reset state was found: reachability cannot be checked. Add a reset that loads a constant state.');
    if (unr.length) notes.push(`Unreachable from reset: ${unr.map((s) => '<code>' + esc(s.name) + '</code>').join(', ')}. Nothing leads there; either a transition is missing or the state is dead code.`);
    if (dead.length) notes.push(`Dead end: ${dead.map((s) => '<code>' + esc(s.name) + '</code>').join(', ')}. Once entered, only reset leaves it. Intended for a fault or done state; a bug otherwise.`);
    if (F.declaredUnused.length) notes.push(`Declared but never entered: ${F.declaredUnused.map((x) => '<code>' + esc(x) + '</code>').join(', ')}.`);
    if (F.unusedCodes) notes.push(`${F.unusedCodes} of ${1 << F.sb} encodings of ${F.sb} bits are not states; make sure the default branch sends them to a safe state.`);
    h += notes.length ? '<ul class="wbnotes">' + notes.map((x) => `<li>${x}</li>`).join('') + '</ul>' : '';
    h += table(['From', 'Condition', 'To'], F.trans.map((t) => [esc(F.states[t.from].name), esc(t.text), esc(F.states[t.to].name) + (t.to === t.from ? ' <small>(stays)</small>' : '')]));
    h += table(['State', 'Encoding', 'Reached from reset', 'Leaves'], F.states.map((s) => [esc(s.name) + (s.reset ? ' <small>(reset)</small>' : ''), s.code, F.rst < 0 ? '?' : s.unreachable ? '<b class="neg">no</b>' : 'yes', s.deadend ? '<b class="neg">never</b>' : 'yes']));
  }
  out(h + '<p class="wbnote">Found by Yosys <code>fsm_detect</code> and <code>fsm_extract</code> in the flattened design; conditions are the control inputs Yosys chose, after its own simplification. Hover an arrow or label for the full condition.</p>');
};
R.fpga = async () => {
  const fam = $('wbFpga').value;
  const synth = fam === 'ice40' ? 'synth_ice40 -noabc -top top' : 'synth -flatten -lut 6 -noabc -top top';
  const d = await yosys({ 'a.v': $('wbA').value }, `read_verilog -sv a.v\n${synth}\ntee -q -o stat.txt stat\nwrite_json fpga.json\n`, ['stat.txt', 'fpga.json']);
  if (!d.files['fpga.json']) return out(box('err', '<b>Yosys stopped</b><pre class="lerr">' + esc(errorsOf(d.log)) + '</pre>'));
  const m = JSON.parse(d.files['fpga.json']).modules.top, cnt = {};
  for (const c of Object.values(m.cells)) cnt[c.type] = (cnt[c.type] || 0) + 1;
  // LUT depth between flip-flops/ports
  const isFF = (t) => /DFF|\$_DFF|\$dff|\$_SDFF|\$_DFFE/.test(t), drv = {}, depth = {};
  for (const [n, c] of Object.entries(m.cells)) for (const [p, bits] of Object.entries(c.connections)) if ((c.port_directions || {})[p] === 'output') for (const b of bits) drv[b] = n;
  const lvl = (n, seen = new Set()) => { if (depth[n] !== undefined) return depth[n]; if (seen.has(n)) return 0; seen.add(n); const c = m.cells[n];
    if (isFF(c.type)) return (depth[n] = 0); let best = 0;
    for (const [p, bits] of Object.entries(c.connections)) if ((c.port_directions || {})[p] === 'input') for (const b of bits) if (drv[b]) { const u = m.cells[drv[b]]; if (!isFF(u.type)) best = Math.max(best, lvl(drv[b], seen)); }
    return (depth[n] = best + (/CARRY/.test(c.type) ? 0.15 : 1)); };
  let L = 0; for (const n of Object.keys(m.cells)) L = Math.max(L, lvl(n));
  const luts = Object.entries(cnt).filter(([k]) => /LUT|\$lut|\$_/.test(k) && !isFF(k)).reduce((s, [, v]) => s + v, 0);
  const ffs = Object.entries(cnt).filter(([k]) => isFF(k)).reduce((s, [, v]) => s + v, 0);
  const lv = Math.ceil(L), t = fam === 'ice40' ? 0.54 + 0.47 + lv * (0.45 + 0.9) : 0.35 + 0.1 + lv * (0.12 + 0.45);
  const cap = fam === 'ice40' ? { luts: 5280, ffs: 5280, name: 'iCE40 UP5K' } : { luts: 20800, ffs: 41600, name: 'a 7-series XC7A35T' };
  out(kv([['LUTs', luts], ['flip-flops', ffs], ['LUT levels', lv], ['estimated Fmax', (1000 / t).toFixed(0) + ' MHz']]) +
    `<p>On ${cap.name}: ${pct(luts / cap.luts)} of the LUTs and ${pct(ffs / cap.ffs)} of the flip-flops.</p>` +
    table(['FPGA primitive', 'Count'], Object.entries(cnt).sort((a, b) => b[1] - a[1])) +
    `<details><summary>Yosys statistics</summary><pre class="lerr">${esc(d.files['stat.txt'] || '')}</pre></details>` +
    `<p class="wbnote">Mapping is real (Yosys <code>${synth}</code>). The speed is an estimate: ${fam === 'ice40' ? 'clock-to-out 0.54 ns + setup 0.47 ns + per level 0.45 ns LUT + 0.9 ns routing' : 'clock-to-out 0.35 ns + setup 0.1 ns + per level 0.12 ns LUT + 0.45 ns routing'}. Place and route (nextpnr) gives the real number.</p>`);
};
R.sim = async () => {
  const { net } = await netlist(); status('Simulating');
  const sim = WB.simulate(net, $('wbStim').value);
  const fail = sim.checks.filter((c) => !c.ok);
  const cov = sim.coverage;
  out((sim.checks.length ? (fail.length ? box('bad', `<b>&#10007; ${fail.length} of ${sim.checks.length} checks failed</b>`) : box('ok', `<b>&#10003; All ${sim.checks.length} checks passed</b>`)) : box('', `<b>${sim.cycles} cycles simulated</b> (add <code>expect</code> lines to check outputs)`)) +
    `<div class="wbwavew">${wave(sim)}</div>` +
    (fail.length ? table(['Cycle', 'Signal', 'Expected', 'Got'], fail.slice(0, 20).map((c) => [c.cycle, esc(c.sig), c.want.toString(), c.got.toString()])) : '') +
    kv([['cycles', sim.cycles], ['checks', sim.checks.length], ['toggle coverage', pct(cov.full / Math.max(1, cov.total))], ['bits never toggled', cov.items.filter((c) => !c.rise && !c.fall).length]]) +
    `<details${cov.full < cov.total ? ' open' : ''}><summary>Toggle coverage: bits that did not toggle both ways</summary>${cov.full === cov.total ? '<p>Every named bit rose and fell.</p>' : table(['Bit', 'Rose', 'Fell'], cov.items.filter((c) => !(c.rise && c.fall)).slice(0, 80).map((c) => [esc(c.name), c.rise ? '&#10003;' : '&#8212;', c.fall ? '&#10003;' : '&#8212;']))}</details>` +
    '<div class="lbtns"><button class="btn-ghost2" id="wbDl">Download VCD (GTKWave, Surfer)</button></div>' +
    '<p class="wbnote">Cycle-based simulation of the synthesised netlist: inputs change, then the clock rises. Values are sampled just before each rising edge.</p>');
  $('wbDl').onclick = () => download('wave.vcd', WB.vcd(sim, net.clk));
};
R.prove = async () => { await formal(false); };
R.equiv = async () => { await formal(true); };
async function formal(eq) {
  const n = Math.max(1, Math.min(60, +$('wbN').value || 10)), A = $('wbA').value, B = $('wbB').value;
  const hasClk = (s) => /\binput\b[^;)]*\bclk\b/.test(s), hasRst = /\brst\b/.test(A);
  let files = { 'a.v': A }, s;
  if (!eq) s = 'read_verilog -sv -formal a.v\nprep -top top -flatten\nmemory\nopt_clean\nasync2sync\nsat -verify -prove-asserts -set-assumes -seq ' + n + (hasRst ? ' -set-at 1 rst 1 -prove-skip 1' : '') + ' -set-init-zero -show-ports top\n';
  else { files['b.v'] = B; s = 'read_verilog -sv a.v\nrename top __a\nread_verilog -sv b.v\nrename top __b\nproc\nmemory\nflatten\nopt_clean\nasync2sync\nmiter -equiv -flatten -make_outputs __a __b __m\nhierarchy -top __m\nsat -verify -prove trigger 0 ' + (hasClk(A) ? '-seq ' + n + (hasRst ? ' -set-at 1 in_rst 1 -prove-skip 1' : '') + ' -set-init-zero ' : '') + '-show-ports __m\n'; }
  const d = await yosys(files, s, []); const log = d.log || '';
  let head = /no model found/.test(log) ? box('ok', '<b>&#10003; Proved' + (eq ? ': the designs are equivalent' : ': every assertion holds') + '</b> ' + (hasClk(A) ? `for ${n} cycles from reset` : 'for every input')) :
    /model found/.test(log) ? box('bad', '<b>&#10007; Counterexample found</b>: the trace below breaks it') : box('err', '<b>Error</b>: see the log');
  let body;
  const i = log.indexOf('Time Signal');
  if (/no model found/.test(log)) body = log.slice(log.search(/SAT (temporal induction )?proof finished/)).split('\n')[0];
  else if (i >= 0) { const k = log.indexOf('\n\n', i); body = log.slice(i, k > 0 ? k : i + 8000).split('\n').filter((x) => !/\$auto\$|\$flatten/.test(x)).join('\n'); }
  else body = errorsOf(log);
  if (!eq && !/\bassert\b/.test(A)) head = box('bad', '<b>No assertions to prove.</b> Add <code>assert</code> statements inside <code>`ifdef FORMAL</code> (see the "Mod-10 counter with an assertion" example).');
  out(head + `<pre class="lerr">${esc(body.slice(0, 20000))}</pre><p class="wbnote">SAT-based bounded proof (Yosys <code>sat</code>); the time grows quickly with the cycle count and with memories, so start with 10. For unbounded proofs use k-induction (SymbiYosys) on your machine.</p>`);
}
R.sta = async () => {
  const { net } = await netlist(), sdc = WB.parseSdc($('wbSdc').value), r = WB.sta(net, sdc);
  if (!r.endpoints) return out(box('bad', 'No timing endpoints: the design has no flip-flops or outputs driven by logic.'));
  const p = r.paths[0];
  const hist = (() => { const xs = r.hist, lo = Math.min(...xs), hi = Math.max(...xs), B = 24, w = (hi - lo) / B || 1, c = new Array(B).fill(0);
    xs.forEach((x) => c[Math.min(B - 1, Math.floor((x - lo) / w))]++); const mx = Math.max(...c);
    return `<svg class="wbhist" viewBox="0 0 480 120" width="480" height="120">${c.map((v, k) => `<rect x="${k * 20}" y="${100 - 90 * v / mx}" width="18" height="${90 * v / mx}" class="${lo + k * w < 0 ? 'neg' : 'pos'}"/>`).join('')}<text x="0" y="116">${(lo / 1000).toFixed(2)} ns</text><text x="480" y="116" text-anchor="end">${(hi / 1000).toFixed(2)} ns</text></svg>`; })();
  out((r.violations ? box('bad', `<b>&#10007; ${r.violations} of ${r.endpoints} endpoints fail setup</b>`) : box('ok', `<b>&#10003; Setup met at ${sdc.period} ns</b> on all ${r.endpoints} endpoints`)) +
    kv([['worst slack (WNS)', (r.paths[0].slack / 1000).toFixed(3) + ' ns', r.paths[0].slack < 0 ? 'neg' : ''], ['total negative slack', (r.tns / 1000).toFixed(3) + ' ns'], ['Fmax', isFinite(r.fmax) ? r.fmax.toFixed(0) + ' MHz' : '&#8734;'], ['hold violations', r.holdViol]]) +
    `<h4>Critical path: ${esc(p.from || '')} &#8594; ${esc(p.to)}</h4>` +
    table(['Point', 'Cell', 'Incr (ps)', 'Arrival (ps)'], p.points.map((q, k) => [esc(q.net), q.cell || (String(q.inst || '').startsWith('ff:') ? 'dfxtp_1 clock&#8594;Q' : 'input delay'), k ? (q.at - p.points[k - 1].at).toFixed(0) : q.at.toFixed(0), q.at.toFixed(0)]).concat([
      ['data arrival', '', '', p.arr.toFixed(0)], ['required (period &#8722; ' + (p.kind === 'setup' ? 'setup' : 'output delay') + ' &#8722; uncertainty)', '', '', p.req.toFixed(0)], ['<b>slack</b>', '', '', `<b class="${p.slack < 0 ? 'neg' : 'pos'}">${p.slack.toFixed(0)}</b>`]]), 'path') +
    `<h4>Endpoint slack histogram</h4>${hist}` +
    `<details><summary>Next worst paths</summary>${table(['From', 'To', 'Arrival (ps)', 'Slack (ps)'], r.paths.slice(1).map((q) => [esc(q.from || ''), esc(q.to), q.arr.toFixed(0), q.slack.toFixed(0)]))}</details>` +
    `<details><summary>Hold check (shortest paths into flip-flops)</summary>${r.hold.length ? table(['To', 'Min arrival (ps)', 'Slack (ps)'], r.hold.map((h) => [esc(h.to), h.arr.toFixed(0), h.slack.toFixed(0)])) : '<p>No flip-flops.</p>'}</details>` +
    `<p class="wbnote">Delay model: SKY130 HD typical corner, drive strength 1, delay = intrinsic + per-fanout load (inv 35+16 ps, nand2 45+18, xor2 140+20, mux2 150+16 ...), flop clock-to-Q ${WB.FF.clk2q} ps, setup ${WB.FF.setup} ps. No wires, no slews: graph-based STA to learn from; sign-off uses OpenSTA, PrimeTime or Tempus with Liberty tables.</p>`);
};
let lastAtpg = null;
async function atpgCached() { const { net, src } = await netlist(); if (lastAtpg && lastAtpg.src === src) return lastAtpg.r; status('Running ATPG (random patterns, then PODEM)'); await new Promise((r) => setTimeout(r, 20)); const r = WB.atpg(net); lastAtpg = { src, r }; return r; }
R.fsim = async () => {
  const { net } = await netlist(), sim = WB.simulate(net, $('wbStim').value), sv = WB.scanView(net), faults = WB.faultList(net);
  // sequential grading: each cycle of the stimulus is a pattern (state from the good machine, observed at outputs only)
  const v = new Uint32Array(net.N); const pats = [];
  for (const row of sim.trace) pats.push(Uint8Array.from(sv.pis, (p) => { const nm = p.name.replace(/\[(\d+)\]$/, ''), bit = (p.name.match(/\[(\d+)\]$/) || [0, 0])[1];
    if (row[nm] !== undefined) return Number((row[nm] >> BigInt(bit)) & 1n); return 0; }));
  // flop states are not in the trace: re-simulate to get them
  const st = stateTrace(net, sim); st.forEach((s, k) => { net.dffs.forEach((f, j) => { const idx = sv.pis.findIndex((p) => p.net === f.q); pats[k][idx] = s[j]; }); });
  const observe = { ...net, }; const r = WB.faultSim(net, faults, pats);
  const det = r.detected.filter((x) => x >= 0).length;
  out(kv([['stuck-at faults', faults.length], ['detected', det], ['fault coverage', pct(det / faults.length)], ['patterns (cycles)', pats.length]]) +
    `<details open><summary>Faults your stimulus misses (first 60)</summary>${table(['Fault'], faults.filter((_, k) => r.detected[k] < 0).slice(0, 60).map((f) => [esc(f.name)]))}</details>` +
    '<p class="wbnote">Each simulated cycle is one pattern; a fault counts as detected when it changes an output or a flip-flop input (the full-scan view). Raise coverage with more varied stimulus, or let ATPG generate the patterns.</p>');
};
function stateTrace(net, sim) { // replay to recover flip-flop values per cycle
  const states = []; const v = new Uint32Array(net.N); const ports = Object.fromEntries(net.ports.map((p) => [p.name, p]));
  for (const row of sim.trace) { for (const p of net.inputs) { const x = row[p.name]; p.bits.forEach((b, i) => { if (b > 1) v[b] = (x >> BigInt(i)) & 1n ? 0xffffffff : 0; }); }
    states.push(net.dffs.map((f) => v[f.q] & 1)); WBeval(net, v); const q = net.dffs.map((f) => v[f.d]); net.dffs.forEach((f, k) => { v[f.q] = q[k]; }); }
  return states;
}
function WBeval(net, v) { v[0] = 0; v[1] = 0xffffffff; for (const g of net.order) v[g.out] = g.f(v[g.ins[0]], v[g.ins[1]], v[g.ins[2]], v[g.ins[3]]); }
R.atpg = async () => {
  const { net } = await netlist(); const t0 = performance.now(); const r = await atpgCached(); const ms = performance.now() - t0;
  const red = r.faults.filter((_, k) => r.status[k] === 'redundant'), ab = r.faults.filter((_, k) => r.status[k] === 'aborted');
  const pats = r.patterns.map((p) => [...p].join('')).join('\n');
  out(kv([['faults', r.faults.length], ['test coverage', pct(r.testCoverage)], ['fault coverage', pct(r.faultCoverage)], ['patterns', `${r.patterns.length} <small>(${r.before} before compaction)</small>`]]) +
    table(['Class', 'Faults'], [['Detected', r.detected], ['Redundant (proved untestable)', r.redundant], ['Aborted (backtrack limit)', r.aborted], ['PODEM runs', r.podemRuns]]) +
    (red.length ? `<details open><summary>Redundant faults: no input can ever reveal them (look for removable logic)</summary>${table(['Fault'], red.slice(0, 40).map((f) => [esc(f.name)]))}</details>` : '') +
    (ab.length ? `<details><summary>Aborted faults</summary>${table(['Fault'], ab.slice(0, 40).map((f) => [esc(f.name)]))}</details>` : '') +
    `<details><summary>Pattern set (${r.pis.length} inputs per pattern: ${esc(r.pis.map((p) => p.name).slice(0, 24).join(', '))}${r.pis.length > 24 ? ' ...' : ''})</summary><pre class="lerr">${esc(pats.slice(0, 20000))}</pre></details>` +
    `<div class="lbtns"><button class="btn-ghost2" id="wbDl">Download patterns</button></div>` +
    `<p class="wbnote">Full-scan view: flip-flop outputs are pseudo-inputs, flip-flop inputs pseudo-outputs. Phase 1: 64 random patterns; phase 2: PODEM for every fault left; then reverse-order compaction. ${ms.toFixed(0)} ms. Test coverage = detected / (all &#8722; redundant).</p>`);
  $('wbDl').onclick = () => download('patterns.txt', '# ' + r.pis.map((p) => p.name).join(' ') + '\n' + pats);
};
R.scan = async () => {
  const { net } = await netlist(), r = await atpgCached(), ch = Math.max(1, +$('wbChains').value || 1), mhz = +$('wbShift').value || 50;
  if (!net.dffs.length) return out(box('bad', 'This design has no flip-flops, so there is nothing to put in a scan chain. ATPG tests it directly through its pins.'));
  const p = WB.scanPlan(net, ch, r.patterns.length, mhz);
  const rows = [1, 2, 4, 8, 16].filter((c) => c <= Math.max(1, net.dffs.length)).map((c) => { const q = WB.scanPlan(net, c, r.patterns.length, mhz); return [c, q.length, q.extraPins, q.cycles, q.timeUs.toFixed(2) + ' &#181;s']; });
  out(kv([['flip-flops', p.flops], ['chains', ch], ['longest chain', p.length], ['test time', p.timeUs.toFixed(2) + ' &#181;s']]) +
    `<div class="wbchain">${p.chains.map((c, i) => `<div><b>chain ${i}</b> scan_in${i} &#8594; ${c.map((x) => `<span>${esc(x)}</span>`).join(' &#8594; ')} &#8594; scan_out${i}</div>`).join('')}</div>` +
    `<h4>More chains: fewer cycles, more pins</h4>` + table(['Chains', 'Length', 'Extra pins', 'Tester cycles', `Time at ${mhz} MHz`], rows) +
    `<p class="wbnote">Every flip-flop gets a mux on D (scan_en selects scan_in), ${p.muxes} muxes in all. Cycles = (patterns + 1) x chain length + patterns, with ${r.patterns.length} ATPG patterns. Order here is by name; real tools order by placement to keep the scan wires short, and balance chains across clock domains.</p>`);
};
R.lbist = async () => {
  const { net } = await netlist(), n = Math.max(32, Math.min(20000, +$('wbLb').value || 1024));
  status('Running logic BIST'); await new Promise((r) => setTimeout(r, 20));
  const r = WB.lbist(net, n, { seed: +$('wbSeed').value || 1 });
  const cv = r.curve, W = 520, H = 170, lo = Math.max(0, Math.floor(10 * Math.min(...cv.map((c) => c[1]))) / 10 - 0.1), L = 44;
  const X = (x) => (L + (W - L - 10) * x / n).toFixed(1), Y = (y) => (H - 22 - (H - 34) * (y - lo) / (1 - lo)).toFixed(1);
  const path = cv.map(([x, y], k) => `${k ? 'L' : 'M'}${X(x)},${Y(y)}`).join(' ');
  const grid = [0, 0.25, 0.5, 0.75, 1].map((f) => { const y = lo + (1 - lo) * f; return `<line x1="${L}" x2="${W - 10}" y1="${Y(y)}" y2="${Y(y)}" class="g"/><text x="${L - 4}" y="${+Y(y) + 4}" text-anchor="end">${(100 * y).toFixed(0)}%</text>`; }).join('');
  out(kv([['patterns', n], ['fault coverage', pct(r.coverage)], ['LFSR width', r.width], ['MISR signature', '0x' + r.misr.toString(16).padStart(Math.ceil(r.misrWidth / 4), '0')]]) +
    `<svg class="wbcurve" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${grid}<path d="${path}"/><text x="${L}" y="${H - 4}">0</text><text x="${W - 10}" y="${H - 4}" text-anchor="end">${n} patterns</text></svg>` +
    (r.resistant.length ? `<details open><summary>Random-pattern-resistant faults (${r.total - r.detected}): add test points or top up with ATPG</summary>${table(['Fault'], r.resistant.map((f) => [esc(f)]))}</details>` : '') +
    `<p class="wbnote">A maximal-length LFSR (primitive polynomial, width ${r.width}) drives every input and scan cell; a ${r.misrWidth}-bit MISR compacts the responses. A wrong response masks itself in the signature (aliasing) with probability about 2<sup>&#8722;${r.misrWidth}</sup>.</p>`);
};
R.mbist = async () => {
  const words = Math.max(8, Math.min(256, +$('wbWords').value || 16)), r = WB.mbist($('wbMarch').value, words);
  out(kv([['complexity', r.complexity], ['operations', r.ops], ['faults detected', pct(r.coverage)], ['memory', words + ' x 1 bit']]) +
    table(['Fault model', 'Detected', ''], Object.entries(r.kinds).map(([k, [a, b]]) => [k, `${a} / ${b}`, `<i class="wbbar" style="--p:${100 * a / b}%"></i>`])) +
    `<details><summary>Every injected fault</summary>${table(['Fault', 'Cell', 'Result', 'First failing read'], r.rows.map((x) => [x.kind, x.a !== undefined ? `${x.a} &#8594; ${x.v}` : x.c + (x.c2 !== undefined ? ', ' + x.c2 : ''), x.detected ? '&#10003;' : '<b class="neg">missed</b>', x.first ? `element ${x.first.element}, address ${x.first.addr}, ${x.first.op}` : '']))}</details>` +
    '<p class="wbnote">Notation: b(...) any order, u(...) addresses up, d(...) down; operations w0, w1, r0 (expect 0), r1, and del (a pause for retention faults). SAF stuck-at, TF transition, CFin/CFid/CFst coupling (inversion, idempotent, state), AF address decoder, SOF stuck-open, DRF data retention.</p>');
};
R.diag = async () => {
  const { net } = await netlist(), r = await atpgCached();
  const det = r.status.map((s, k) => (s === 'detected' ? k : -1)).filter((k) => k >= 0);
  if (!det.length) return out(box('bad', 'No detectable faults.'));
  const hid = det[Math.floor(Math.random() * det.length)], d = WB.diagnose(net, r, hid);
  out(box('', `<b>Die #${1000 + (hid % 9000)} failed</b> ${d.failing} compare(s) over ${r.patterns.length} ATPG patterns.`) +
    `<h4>Failing log (pattern, output)</h4><pre class="lerr">${esc(d.log.map((x) => `pattern ${x.pattern}  ${x.out}`).join('\n'))}</pre>` +
    `<h4>Candidate defects, ranked by how well each fault's predicted failures match</h4>` +
    table(['Rank', 'Candidate', 'Matched', 'Predicted but not seen', 'Score'], d.candidates.map((c, k) => [k + 1, esc(c.name), c.match, c.extra, (100 * c.score).toFixed(0) + '%'])) +
    `<div class="lbtns"><button class="btn-ghost2" id="wbRev">Reveal the defect</button><button class="btn-ghost2" id="wbAgain">Another die</button></div><div id="wbAns"></div>` +
    `<p class="wbnote">${d.equivalentClass > 1 ? d.equivalentClass + ' faults tie for first: they fail exactly the same patterns (equivalent faults), so the tester cannot tell them apart. ' : ''}Next step in a real lab: physical failure analysis at the top candidate's location.</p>`);
  $('wbRev').onclick = () => { $('wbAns').innerHTML = box(d.rank === 1 ? 'ok' : '', `The injected defect was <b>${esc(d.hidden)}</b>, ranked #${d.rank}.`); };
  $('wbAgain').onclick = () => run();
};
let spiceWorker = null, spiceWait = null;
R.spice = async () => {
  if (!spiceWorker) {
    const code = `let sim=null;const urls=${JSON.stringify(SPICE_URLS)};
onmessage=async(e)=>{try{if(!sim){postMessage({t:'phase',m:'Loading ngspice (first run only, about 20 MB)'});let M=null;for(const u of urls){try{M=await import(u);break;}catch(x){}}if(!M)throw new Error('could not load ngspice');sim=new M.Simulation();await sim.start();}
sim.setNetList(e.data.net);const r=await sim.runSim();postMessage({t:'done',r});}catch(err){postMessage({t:'fatal',m:String(err&&err.message||err)});}};`;
    spiceWorker = new Worker(URL.createObjectURL(new Blob([code], { type: 'text/javascript' })), { type: 'module' });
    spiceWorker.onmessage = (e) => { if (e.data.t === 'phase') status(e.data.m); else if (spiceWait) { const p = spiceWait; spiceWait = null; p(e.data); } };
  }
  status('Running ngspice');
  const d = await new Promise((r) => { spiceWait = r; spiceWorker.postMessage({ net: $('wbSpice').value }); });
  if (d.t === 'fatal') return out(box('err', '<b>ngspice stopped</b>: ' + esc(d.m)));
  const r = d.r; if (!r || !r.data || !r.data.length) return out(box('err', 'No results: check the analysis line (.tran, .dc or .ac).'));
  const complex = r.dataType === 'complex', x = r.data[0].values.map((v) => (complex ? v.real : v));
  const series = r.data.slice(1).filter((s) => /^v\(/.test(s.name) && !/v\(vdd\)/.test(s.name));
  const isAC = complex, logx = isAC;
  const ys = series.map((s) => s.values.map((v) => (complex ? 20 * Math.log10(Math.hypot(v.real, v.img) || 1e-12) : v)));
  const W = 740, H = 300, xl = logx ? x.map((v) => Math.log10(v)) : x, x0 = Math.min(...xl), x1 = Math.max(...xl);
  const all = ys.flat(), y0 = Math.min(...all), y1 = Math.max(...all) + 1e-12, pad = 40;
  const col = ['var(--accent)', '#e0705f', '#3fb6a8', '#d6a53a', '#8c7bff', '#5aa0e0'];
  const P = (xi, yi) => `${(pad + (W - pad - 34) * (xi - x0) / (x1 - x0 || 1)).toFixed(1)},${(H - 30 - (H - 50) * (yi - y0) / (y1 - y0 || 1)).toFixed(1)}`;
  let svg = `<svg class="wbplot" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
  for (let k = 0; k <= 4; k++) { const yy = y0 + (y1 - y0) * k / 4, py = H - 30 - (H - 50) * k / 4; svg += `<line x1="${pad}" x2="${W - 10}" y1="${py}" y2="${py}" class="g"/><text x="${pad - 4}" y="${py + 4}" text-anchor="end">${yy.toFixed(isAC ? 0 : 2)}</text>`; }
  const unit = r.data[0].name === 'time' ? 's' : isAC ? 'Hz' : 'V';
  const fx = (v) => (Math.abs(v) >= 1e6 ? (v / 1e6).toPrecision(3) + 'M' : Math.abs(v) >= 1e3 ? (v / 1e3).toPrecision(3) + 'k' : Math.abs(v) < 1e-9 && v ? (v * 1e12).toPrecision(3) + 'p' : Math.abs(v) < 1e-6 && v ? (v * 1e9).toPrecision(3) + 'n' : Math.abs(v) < 1e-3 && v ? (v * 1e6).toPrecision(3) + '&#181;' : v.toPrecision(3)) + unit;
  for (let k = 0; k <= 4; k++) { const xv = x0 + (x1 - x0) * k / 4; svg += `<text x="${pad + (W - pad - 34) * k / 4}" y="${H - 10}" text-anchor="middle">${fx(logx ? Math.pow(10, xv) : xv)}</text>`; }
  ys.forEach((y, s) => { svg += `<path d="M${y.map((v, k) => P(xl[k], v)).join(' L')}" style="stroke:${col[s % col.length]}" class="tr"/>`; });
  svg += '</svg>';
  // measurements
  const meas = [];
  if (r.data[0].name === 'time') {
    const vin = series.find((s) => /v\((in|vin|b)\)/.test(s.name)), vout = series.find((s) => /v\((out|y)\)/.test(s.name));
    if (vin && vout) { const vdd = Math.max(...vin.values), half = vdd / 2;
      const cross = (vals, from, dir) => { for (let k = Math.max(1, from); k < vals.length; k++) if ((dir > 0 ? vals[k - 1] < half && vals[k] >= half : vals[k - 1] > half && vals[k] <= half)) return x[k - 1] + (x[k] - x[k - 1]) * (half - vals[k - 1]) / (vals[k] - vals[k - 1]); return null; };
      const tin = cross(vin.values, 1, +1), tout = tin !== null ? cross(vout.values, x.findIndex((t) => t >= tin), -1) : null;
      if (tin !== null && tout !== null) meas.push(['tpHL (input rise to output fall, 50%)', fx(tout - tin)]);
      const tin2 = tin !== null ? cross(vin.values, x.findIndex((t) => t > tin) + 1, -1) : null, tout2 = tin2 !== null ? cross(vout.values, x.findIndex((t) => t >= tin2), +1) : null;
      if (tin2 !== null && tout2 !== null) meas.push(['tpLH (input fall to output rise, 50%)', fx(tout2 - tin2)]); }
    const osc = series.find((s) => /v\(n1\)/.test(s.name));
    if (osc) { const m = (Math.max(...osc.values) + Math.min(...osc.values)) / 2, ups = []; for (let k = 1; k < x.length; k++) if (osc.values[k - 1] < m && osc.values[k] >= m) ups.push(x[k]);
      if (ups.length > 2) { const T = (ups[ups.length - 1] - ups[1]) / (ups.length - 2); meas.push(['oscillation period', fx(T)], ['frequency', (1 / T / 1e9).toFixed(2) + ' GHz']); } }
  }
  if (isAC && ys[1]) { const g = ys.find((_, k) => /out/.test(series[k].name)) || ys[0], g0 = g[0]; const k3 = g.findIndex((v) => v <= g0 - 3); if (k3 > 0) meas.push(['-3 dB frequency', fx(x[k3])]); }
  if (r.data[0].name !== 'time' && !isAC) { const vout = series.find((s) => /v\(out\)/.test(s.name)); if (vout) { const k = vout.values.findIndex((v, i) => v <= x[i]); if (k > 0) meas.push(['switching threshold VM (Vout = Vin)', fx(x[k])]); } }
  out(`<div class="wbleg">${series.map((s, k) => `<span><i style="background:${col[k % col.length]}"></i>${esc(s.name)}${isAC ? ' (dB)' : ''}</span>`).join('')}</div>${svg}` +
    (meas.length ? table(['Measurement', 'Value'], meas) : '') + `<p class="wbnote">ngspice 45 compiled to WebAssembly (EEcircuit engine), ${r.numPoints} points. Level-1 MOSFET models keep the examples readable; paste any SPICE deck.</p>`);
};
/* ---------------- place and route (server: GitHub Actions + OpenROAD) ---------------- */
const api = async (path, opt = {}) => { const r = await fetch(path, { credentials: 'same-origin', ...opt });
  const ct = r.headers.get('content-type') || ''; if (!ct.includes('json')) throw new Error('This copy of the site has no back end for layout jobs.');
  const j = await r.json(); if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status)); return j; };
const fmtNum = (v, d = 2) => (typeof v === 'number' ? (Math.abs(v) >= 1000 ? v.toFixed(0) : v.toFixed(d)) : esc(v));
function jobView(j) {
  const m = j.metrics || {}, files = Object.fromEntries((j.files || []).map((f) => [f.name, f]));
  const url = (n) => `/api/gds/files/${encodeURIComponent(j.id)}/${n}`;
  const took = j.finished && j.started ? ` in ${Math.round((j.finished - j.started) / 60)} min` : '';
  if (j.status === 'queued' || j.status === 'running') return box('', `<b>${j.status === 'queued' ? 'Queued: waiting for a free runner' : 'Running: synthesis, floorplan, placement, clock tree, routing, finishing'}</b> (${Math.round((Date.now() / 1000 - j.created) / 60)} min so far, usually 4 to 10 minutes). This page checks every 15 seconds; you can leave and come back.`);
  if (j.status !== 'done') return box('err', '<b>The flow failed.</b>') + `<pre class="lerr">${esc((j.log || '').slice(-6000))}</pre>` + (files['flow.log'] ? `<div class="lbtns"><a class="btn-ghost2" href="${url('flow.log')}" target="_blank">Full flow log</a></div>` : '');
  const kvs = [['setup slack (WNS)', m.setup_wns_ns !== undefined ? fmtNum(m.setup_wns_ns) + ' ns' : '&#8212;', m.setup_wns_ns < 0 ? 'neg' : ''], ['cell area', m.cell_area_um2 !== undefined ? fmtNum(m.cell_area_um2, 0) + ' &#181;m&#178;' : '&#8212;'],
    ['instances', m.instances ?? '&#8212;'], ['routing DRC errors', m.drc_errors ?? '&#8212;', m.drc_errors > 0 ? 'neg' : '']];
  const rows = Object.entries(m).filter(([k]) => k !== 'raw_keys').map(([k, v]) => [esc(k.replace(/_/g, ' ')), fmtNum(v, 4)]);
  return box('ok', `<b>&#10003; Layout finished${took}</b>: ${esc(j.top)} at ${j.period} ns, ${j.utilization} % utilisation, SKY130 HD.`) + kv(kvs) +
    (files['layout.png'] ? `<a href="${url('layout.png')}" target="_blank"><img class="wblayout" src="${url('layout.png')}" alt="Final layout of ${esc(j.top)}"></a>` : '<p>No layout picture (KLayout was not available in the runner).</p>') +
    '<div class="lbtns">' + [['final.gds.gz', 'GDSII (gzip)'], ['netlist.v', 'Gate-level netlist'], ['timing.rpt', 'Timing report'], ['drc.rpt', 'DRC report'], ['flow.log', 'Flow log']]
      .filter(([n]) => files[n]).map(([n, t]) => `<a class="btn-ghost2" href="${url(n)}" download>${t}</a>`).join('') + '</div>' +
    table(['Metric', 'Value'], rows) +
    '<p class="wbnote">OpenROAD-flow-scripts on the SkyWater SKY130 HD library: Yosys synthesis, floorplan, global and detailed placement, clock-tree synthesis, global and detailed routing, parasitic extraction and sign-off timing. Real tools and a real PDK; DRC and LVS here are the flow\'s own checks, not a foundry sign-off.</p>';
}
let gdsTimer = null;
async function gdsPoll(id) {
  clearTimeout(gdsTimer);
  const j = await api('/api/gds/jobs/' + encodeURIComponent(id));
  if (S.tool !== 'gds') return;
  $('wbGdsJob').innerHTML = jobView(j);
  if (j.status === 'queued' || j.status === 'running') gdsTimer = setTimeout(() => gdsPoll(id).catch(() => {}), 15000);
  else gdsList().catch(() => {});
}
async function gdsList() {
  const r = await api('/api/gds/jobs');
  const el = $('wbGdsList'); if (!el) return r;
  el.innerHTML = r.jobs.length ? `<h4>Your layout jobs</h4>` + table(['Started', 'Top', 'Period', 'Status', ''], r.jobs.map((j) => [new Date(j.created * 1000).toLocaleString(), esc(j.top), j.period + ' ns', esc(j.status), `<button class="btn-ghost2" data-job="${esc(j.id)}">Open</button>`])) + `<p class="wbnote">${r.left} of ${r.perDay} jobs left today.</p>` : '';
  el.onclick = (e) => { const b = e.target.closest('[data-job]'); if (b) { $('wbGdsJob').innerHTML = box('', 'Loading&#8230;'); gdsPoll(b.dataset.job).catch((x) => { $('wbGdsJob').innerHTML = box('err', esc(x.message)); }); } };
  return r;
}
R.gds = async () => {
  const acct = window.atlasAccount;
  if (!acct || !acct.configured || !acct.configured.gds) return out(box('bad', '<b>Layout jobs are not switched on for this copy of the site.</b> Every other tool works without a server; this one runs OpenROAD on a GitHub Actions runner. On your own copy, see DEPLOY.md, section "Accounts and layout jobs".'));
  if (!acct.user) return out(box('', '<b>Sign in to run a layout.</b> Place and route runs the real OpenROAD flow on a server for about 5 minutes, so it needs an account (free, 5 layouts a day).') + `<div class="lbtns"><a class="btn-gold" href="/login?next=${encodeURIComponent('/playground')}">Sign in</a></div>`);
  const A = $('wbA').value, top = (A.match(/\bmodule\s+(top)\b/) ? 'top' : ((A.match(/\bmodule\s+([A-Za-z_]\w*)/) || [])[1] || 'top'));
  out(box('', 'Submitting&#8230;') + '<div id="wbGdsJob"></div><div id="wbGdsList"></div>');
  try {
    const r = await api('/api/gds/jobs', { method: 'POST', headers: { 'x-atlas': '1', 'content-type': 'application/json' },
      body: JSON.stringify({ top, verilog: A, period: +$('wbGdsP').value || 10, utilization: +$('wbGdsU').value || 40 }) });
    $('wbR').firstChild.remove();
    $('wbGdsJob').innerHTML = box('', 'Queued.');
    await gdsPoll(r.id); await gdsList();
  } catch (e) { $('wbR').innerHTML = box('bad', esc(e.message)) + '<div id="wbGdsJob"></div><div id="wbGdsList"></div>'; gdsList().catch(() => {}); }
};
R.script = async () => {
  const d = await yosys({ 'a.v': $('wbA').value, 'b.v': $('wbB').value }, $('wbScript').value, []);
  out(`<pre class="lerr">${esc((d.log || d.m || '').slice(-30000))}</pre>`);
};

/* ---------------- page wiring ---------------- */
function rail() {
  $('wbRail').innerHTML = TOOLS.map(([g, l]) => `<div class="wbg"><h5>${g}</h5>${l.map((t) => `<button data-t="${t[0]}"${t[0] === S.tool ? ' class="on"' : ''}><b>${t[1]}</b><span>${t[2]}</span></button>`).join('')}</div>`).join('');
  $('wbRail').onclick = (e) => { const b = e.target.closest('button'); if (!b) return; pick(b.dataset.t); };
}
function pick(t) {
  S.tool = t; const T = ALL[t];
  document.querySelectorAll('#wbRail button').forEach((b) => b.classList.toggle('on', b.dataset.t === t));
  $('wbTitle').innerHTML = `<span>${T.group}</span>${T.name}`; $('wbDesc').textContent = T.desc;
  for (const p of ['A', 'B', 'stim', 'sdc', 'spice', 'march', 'script', 'cycles', 'schem', 'fpga', 'scan', 'lbist', 'gds']) document.querySelectorAll(`[data-p="${p}"]`).forEach((el) => { el.hidden = !T.panes.includes(p); });
  $('wbEx').hidden = t === 'spice' || t === 'mbist'; $('wbExS').hidden = t !== 'spice';
  if (location.hash !== '#' + t) history.replaceState(null, '', '#' + t);
  out(''); status(''); save();
  if (t === 'gds') { $('wbR').innerHTML = '<div id="wbGdsJob"></div><div id="wbGdsList"></div>'; if (window.atlasAccount && window.atlasAccount.user) gdsList().catch(() => {}); }
}
function loadPreset(name) {
  const p = WB_PRESETS[name]; if (!p) return; S.preset = name;
  $('wbA').value = p.A; $('wbB').value = p.B || p.A; $('wbStim').value = p.stim || 'random 20'; $('wbSdc').value = p.sdc || 'create_clock -period 2 [get_ports clk]';
  netCache.src = null; save();
}
async function run() {
  const b = $('wbRun'); b.disabled = true; const t0 = performance.now(); status('Running');
  try { await R[S.tool](); status('Done in ' + ((performance.now() - t0) / 1000).toFixed(1) + ' s'); }
  catch (e) { out(box('err', '<b>Stopped</b><pre class="lerr">' + esc(e && e.message || e) + '</pre>')); status(''); }
  b.disabled = false; save();
}
function init() {
  $('wbEx').innerHTML = '<label>Example <select id="wbX">' + Object.keys(WB_PRESETS).map((k) => `<option${k === S.preset ? ' selected' : ''}>${esc(k)}</option>`).join('') + '</select></label>';
  $('wbExS').innerHTML = '<label>Circuit <select id="wbXS">' + Object.keys(WB_SPICE).map((k) => `<option>${esc(k)}</option>`).join('') + '</select></label>';
  $('wbMarchX').innerHTML = Object.keys(WB.MARCH).map((k) => `<option${k === 'March C-' ? ' selected' : ''}>${k}</option>`).join('');
  $('wbX').onchange = (e) => { loadPreset(e.target.value); const p = WB_PRESETS[e.target.value]; if (p.tool && !['spice', 'mbist'].includes(S.tool)) pick(p.tool); };
  $('wbXS').onchange = (e) => { $('wbSpice').value = WB_SPICE[e.target.value]; save(); };
  $('wbMarchX').onchange = (e) => { $('wbMarch').value = WB.MARCH[e.target.value]; save(); };
  loadPreset(S.preset in WB_PRESETS ? S.preset : Object.keys(WB_PRESETS)[0]);
  for (const k of ['A', 'B', 'stim', 'sdc', 'spice', 'march', 'script']) { const el = $('wb' + k[0].toUpperCase() + k.slice(1)); if (S[k]) el.value = S[k]; el.addEventListener('input', () => { if (k === 'A') netCache.src = null; save(); }); }
  if (!$('wbSpice').value) $('wbSpice').value = Object.values(WB_SPICE)[0];
  if (!$('wbMarch').value) $('wbMarch').value = WB.MARCH['March C-'];
  rail(); $('wbRun').onclick = run;
  document.addEventListener('atlas:account', () => { if (S.tool === 'gds') pick('gds'); });
  document.addEventListener('keydown', (e) => { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); run(); } });
  const h = location.hash.slice(1); pick(ALL[h] ? h : (ALL[S.tool] ? S.tool : 'sim'));
}
init();
})();
