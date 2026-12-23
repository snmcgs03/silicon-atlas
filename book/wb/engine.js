/* Silicon Atlas Workbench engine: everything that runs on a Yosys gate-level netlist, in the browser.
   Input: the JSON that Yosys writes after
     synth -flatten -noabc -top top; async2sync; dfflegalize -cell $_DFF_P_ 01 -cell $_DFF_N_ 01;
     opt_clean -purge; setundef -undriven -zero; write_json
   Provides: cycle simulation with a small stimulus language, VCD, toggle coverage, static timing with a
   SKY130-calibrated delay model, stuck-at faults, parallel-pattern fault simulation, PODEM ATPG with
   compaction, scan-chain planning, logic BIST (LFSR + MISR), memory BIST (March tests) and fault diagnosis.
   Pure functions, no DOM: the same file is tested with node (tools/wb/test_engine.mjs). Apache-2.0. */
const WB = (() => {
'use strict';
const ONE = 0xffffffff >>> 0;
const GATES = { // fine-grained Yosys cells: pins, 32-pattern bit-parallel evaluation
  $_BUF_: [['A'], (a) => a], $_NOT_: [['A'], (a) => ~a >>> 0],
  $_AND_: [['A','B'], (a,b) => (a & b) >>> 0], $_NAND_: [['A','B'], (a,b) => ~(a & b) >>> 0],
  $_OR_: [['A','B'], (a,b) => (a | b) >>> 0], $_NOR_: [['A','B'], (a,b) => ~(a | b) >>> 0],
  $_XOR_: [['A','B'], (a,b) => (a ^ b) >>> 0], $_XNOR_: [['A','B'], (a,b) => ~(a ^ b) >>> 0],
  $_ANDNOT_: [['A','B'], (a,b) => (a & ~b) >>> 0], $_ORNOT_: [['A','B'], (a,b) => (a | ~b) >>> 0],
  $_MUX_: [['A','B','S'], (a,b,s) => ((a & ~s) | (b & s)) >>> 0],
  $_NMUX_: [['A','B','S'], (a,b,s) => ~((a & ~s) | (b & s)) >>> 0],
  $_AOI3_: [['A','B','C'], (a,b,c) => ~((a & b) | c) >>> 0], $_OAI3_: [['A','B','C'], (a,b,c) => ~((a | b) & c) >>> 0],
  $_AOI4_: [['A','B','C','D'], (a,b,c,d) => ~((a & b) | (c & d)) >>> 0], $_OAI4_: [['A','B','C','D'], (a,b,c,d) => ~((a | b) & (c | d)) >>> 0],
};
// delay model (ps): SKY130 HD typical corner, drive 1, intrinsic + per-fanout load; roughly the
// sky130_fd_sc_hd__*_1 cells at 25 C, 1.8 V with a 20 fF-class load (see the Timing tab notes)
const DELAY = { $_BUF_: [75, 14], $_NOT_: [35, 16], $_AND_: [110, 14], $_NAND_: [45, 18], $_OR_: [160, 14], $_NOR_: [65, 26],
  $_XOR_: [140, 20], $_XNOR_: [140, 20], $_ANDNOT_: [120, 16], $_ORNOT_: [170, 16], $_MUX_: [150, 16], $_NMUX_: [130, 18],
  $_AOI3_: [80, 22], $_OAI3_: [90, 22], $_AOI4_: [95, 24], $_OAI4_: [105, 24] };
const CELLNAME = { $_BUF_: 'buf_1', $_NOT_: 'inv_1', $_AND_: 'and2_1', $_NAND_: 'nand2_1', $_OR_: 'or2_1', $_NOR_: 'nor2_1',
  $_XOR_: 'xor2_1', $_XNOR_: 'xnor2_1', $_ANDNOT_: 'and2b_1', $_ORNOT_: 'or2b_1', $_MUX_: 'mux2_1', $_NMUX_: 'mux2i_1',
  $_AOI3_: 'a21oi_1', $_OAI3_: 'o21ai_1', $_AOI4_: 'a22oi_1', $_OAI4_: 'o22ai_1', $_DFF_P_: 'dfxtp_1', $_DFF_N_: 'dfxtp_1 (neg)' };
const FF = { clk2q: 310, setup: 120, hold: -40 };
const nice = (n) => { n = String(n).replace(/^\\/, ''); if (!n.includes('$')) return n; const mm = n.match(/([A-Za-z_]+)\$(\d+)([._A-Za-z0-9[\]]*)$/); return mm ? mm[1] + mm[2] + mm[3] : 'n' + n.length; };

/* ---------- netlist ---------- */
function build(json, topName) {
  const mods = json.modules || {};
  const top = topName && mods[topName] ? topName : Object.keys(mods).find(k => mods[k].attributes && mods[k].attributes.top) || Object.keys(mods)[0];
  const m = mods[top];
  if (!m) throw new Error('no module in the netlist');
  let maxId = 1;
  const bit = (b) => (b === '1' ? 1 : (typeof b === 'number' ? b : 0)); // '0','x','z' -> 0
  const seen = (b) => { if (typeof b === 'number' && b > maxId) maxId = b; };
  for (const p of Object.values(m.ports)) p.bits.forEach(seen);
  for (const c of Object.values(m.cells)) for (const v of Object.values(c.connections)) v.forEach(seen);
  for (const n of Object.values(m.netnames || {})) n.bits.forEach(seen);
  const N = maxId + 1;
  const names = new Array(N).fill(null); names[0] = "1'b0"; names[1] = "1'b1";
  const nn = Object.entries(m.netnames || {}).sort((a, b) => (a[1].hide_name - b[1].hide_name) || a[0].length - b[0].length);
  const signals = [];
  for (const [name, n] of nn) {
    const clean = n.hide_name ? nice(name) : name.replace(/^\\/, '');
    n.bits.forEach((b, i) => { if (typeof b === 'number' && names[b] === null) names[b] = n.bits.length > 1 ? `${clean}[${i + (n.offset || 0)}]` : clean; });
    if (!n.hide_name && !/\$/.test(name)) signals.push({ name: clean, bits: n.bits.map(bit) });
  }
  for (let i = 2; i < N; i++) if (names[i] === null) names[i] = 'n' + i;
  // flip-flops whose Q net has only a tool-made name take the name of the public signal they feed
  const pub = new Map(); for (const s of signals) s.bits.forEach((b, i) => { if (b > 1 && !pub.has(b)) pub.set(b, s.bits.length > 1 ? `${s.name}[${i}]` : s.name); });
  const named = (b) => pub.get(b);
  const ports = Object.entries(m.ports).map(([name, p]) => ({ name, dir: p.direction, bits: p.bits.map(bit) }));
  const gates = [], dffs = [];
  for (const [cname, c] of Object.entries(m.cells)) {
    const t = c.type, con = c.connections;
    if (GATES[t]) gates.push({ name: cname, type: t, ins: GATES[t][0].map(p => bit(con[p][0])), out: bit(con.Y[0]), f: GATES[t][1] });
    else if (t === '$_DFF_P_' || t === '$_DFF_N_') dffs.push({ name: cname, type: t, d: bit(con.D[0]), q: bit(con.Q[0]), clk: bit(con.C[0]),
      init: (m.netnames && Object.values(m.netnames).some(n => n.attributes && n.attributes.init && n.bits[0] === con.Q[0])) ? 0 : 0 });
    else throw new Error(`cell type ${t} (${cname}) is not supported by the Workbench engine; keep designs synthesizable, single-clock`);
  }
  for (const f of dffs) if (!named(f.q)) { const g = gates.find(x => x.ins.includes(f.q) && named(x.out)); if (g) names[f.q] = named(g.out) + '_reg'; }
  for (const g of gates) g.label = nice(g.name);
  // levelize the combinational gates
  const driver = new Int32Array(N).fill(-1);
  gates.forEach((g, i) => { driver[g.out] = i; });
  const level = new Int32Array(gates.length).fill(-1), order = [];
  const visiting = new Uint8Array(gates.length);
  function visit(i) {
    if (level[i] >= 0) return level[i];
    if (visiting[i]) throw new Error('combinational loop through ' + names[gates[i].out]);
    visiting[i] = 1; let l = 0;
    for (const x of gates[i].ins) { const d = driver[x]; if (d >= 0) l = Math.max(l, visit(d) + 1); }
    visiting[i] = 0; level[i] = l; order.push(i); return l;
  }
  for (let i = 0; i < gates.length; i++) visit(i);
  const fanout = new Int32Array(N);
  for (const g of gates) for (const x of g.ins) fanout[x]++;
  for (const f of dffs) fanout[f.d]++;
  for (const p of ports) if (p.dir === 'output') for (const b of p.bits) fanout[b]++;
  const clocks = [...new Set(dffs.map(f => f.clk))];
  const clkPort = ports.find(p => p.dir === 'input' && p.bits.length === 1 && clocks.includes(p.bits[0]));
  if (clocks.length > 1) throw new Error('more than one clock: the Workbench engine handles single-clock designs');
  const inputs = ports.filter(p => p.dir === 'input' && p !== clkPort), outputs = ports.filter(p => p.dir === 'output');
  return { top, N, names, ports, inputs, outputs, clk: clkPort ? clkPort.name : null, gates, order: order.map(i => gates[i]),
           dffs, driver, fanout, level, signals, depth: gates.length ? Math.max(...level) + 1 : 0 };
}

function stats(net) {
  const c = {}; for (const g of net.gates) c[g.type] = (c[g.type] || 0) + 1;
  for (const f of net.dffs) c[f.type] = (c[f.type] || 0) + 1;
  return { cells: net.gates.length + net.dffs.length, gates: net.gates.length, flops: net.dffs.length, depth: net.depth, byType: c };
}

/* ---------- simulation ---------- */
function evalComb(net, v, fault) { // v: Uint32Array per net (32 patterns); fault: {net, val, gate, pin} or null
  v[0] = 0; v[1] = ONE;
  if (fault && fault.gate < 0) v[fault.net] = fault.val ? ONE : 0;
  for (const g of net.order) {
    const a = g.ins;
    let x0 = v[a[0]], x1 = a.length > 1 ? v[a[1]] : 0, x2 = a.length > 2 ? v[a[2]] : 0, x3 = a.length > 3 ? v[a[3]] : 0;
    if (fault && fault.gate >= 0 && fault.g === g) { const fv = fault.val ? ONE : 0; if (fault.pin === 0) x0 = fv; else if (fault.pin === 1) x1 = fv; else if (fault.pin === 2) x2 = fv; else x3 = fv; }
    v[g.out] = g.f(x0, x1, x2, x3);
    if (fault && fault.gate < 0 && fault.net === g.out) v[g.out] = fault.val ? ONE : 0;
  }
}
const parseVal = (s) => {
  s = String(s).trim().replace(/_/g, '');
  let m;
  if ((m = s.match(/^(\d+)?'([bhdo])([0-9a-fA-F]+)$/))) return BigInt((m[2] === 'b' ? '0b' : m[2] === 'h' ? '0x' : m[2] === 'o' ? '0o' : '') + m[3]);
  if (/^-\d+$/.test(s)) return BigInt(s);
  return BigInt(s);
};
function setPort(net, v, p, val) { const n = BigInt.asUintN(Math.max(1, p.bits.length), val); p.bits.forEach((b, i) => { if (b > 1) v[b] = (n >> BigInt(i)) & 1n ? ONE : 0; }); }
function getPort(v, p) { let n = 0n; p.bits.forEach((b, i) => { if (v[b] & 1) n |= 1n << BigInt(i); }); return n; }

/* stimulus language, one command per line (# comments):
     set a=3 b=0x1f        drive inputs (they keep their value)
     step [n]              n clock cycles (default 1)
     reset [name] [n]      hold reset (rst, rst_n or reset found automatically) for n cycles (default 2), then release
     expect y=8 [z=1]      check outputs now (before the next clock edge)
     random n [seed]       n cycles with random values on every input except the clock and reset
     repeat n { ... }      repeat the commands inside the braces
     show name ...         add internal signals to the waveform                                    */
function parseStim(text) {
  const toks = text.replace(/#[^\n]*/g, '').replace(/[{}]/g, m => `\n${m}\n`).split('\n').map(s => s.trim()).filter(Boolean);
  let i = 0;
  function block() {
    const out = [];
    while (i < toks.length) {
      const line = toks[i++];
      if (line === '}') return out;
      const w = line.split(/\s+/), cmd = w[0].toLowerCase();
      if (cmd === 'repeat') { const n = +w[1]; if (toks[i] !== '{') throw new Error('repeat needs { on the next line or after the count'); i++; out.push({ cmd, n, body: block() }); }
      else if (line === '{') throw new Error('unexpected {');
      else out.push({ cmd, args: w.slice(1), line });
    }
    return out;
  }
  return block();
}

function simulate(net, text, maxCycles = 5000) {
  const v = new Uint32Array(net.N), prog = parseStim(text);
  const byName = Object.fromEntries(net.ports.map(p => [p.name, p]));
  const rstPort = net.inputs.find(p => /^(rst|reset|rst_n|resetn|reset_n|rstn|arst|arst_n)$/i.test(p.name));
  const extra = [];
  const trace = []; const checks = []; let cycle = 0;
  const tog = new Uint8Array(net.N); // bit0 rose, bit1 fell
  const last = new Uint8Array(net.N);
  let rng = 0x12345678;
  const rand32 = () => { rng ^= rng << 13; rng >>>= 0; rng ^= rng >>> 17; rng ^= rng << 5; rng >>>= 0; return rng; };
  function sample() {
    const row = {};
    for (const p of net.ports) if (p.name !== net.clk) row[p.name] = getPort(v, p);
    for (const s of extra) { let n = 0n; s.bits.forEach((b, k) => { if (v[b] & 1) n |= 1n << BigInt(k); }); row[s.name] = n; }
    trace.push(row);
    for (let b = 2; b < net.N; b++) { const x = v[b] & 1; if (cycle > 0 && x !== last[b]) tog[b] |= x ? 1 : 2; last[b] = x; }
  }
  function edge() {
    evalComb(net, v);
    sample();
    const q = net.dffs.map(f => v[f.d]);
    net.dffs.forEach((f, k) => { v[f.q] = q[k]; });
    cycle++;
    if (cycle > maxCycles) throw new Error(`more than ${maxCycles} cycles`);
  }
  for (const f of net.dffs) v[f.q] = 0;
  function run(list) {
    for (const c of list) {
      const a = c.args || [];
      if (c.cmd === 'set') for (const kv of a) { const [k, val] = kv.split('='); const p = byName[k]; if (!p || p.dir !== 'input') throw new Error(`set: ${k} is not an input`); setPort(net, v, p, parseVal(val)); }
      else if (c.cmd === 'step') { const n = a.length ? +a[0] : 1; for (let k = 0; k < n; k++) edge(); }
      else if (c.cmd === 'reset') {
        let p = rstPort, n = 2;
        for (const x of a) { if (byName[x]) p = byName[x]; else n = +x; }
        if (!p) throw new Error('reset: no reset input found (name it rst, rst_n or reset, or give the name)');
        const low = /_?n$/i.test(p.name);
        setPort(net, v, p, low ? 0n : 1n); for (let k = 0; k < n; k++) edge(); setPort(net, v, p, low ? 1n : 0n);
      }
      else if (c.cmd === 'expect') {
        evalComb(net, v);
        for (const kv of a) { const [k, val] = kv.split('='); const p = byName[k] || extra.find(s => s.name === k);
          if (!p) throw new Error(`expect: unknown signal ${k}`);
          const got = p.dir ? getPort(v, p) : (() => { let n = 0n; p.bits.forEach((b, i) => { if (v[b] & 1) n |= 1n << BigInt(i); }); return n; })();
          const want = BigInt.asUintN(p.bits.length, parseVal(val));
          checks.push({ cycle, sig: k, want, got, ok: got === want }); }
      }
      else if (c.cmd === 'random') {
        const n = +a[0] || 1; if (a[1]) rng = (+a[1] >>> 0) || 1;
        for (let k = 0; k < n; k++) { for (const p of net.inputs) if (p !== rstPort) p.bits.forEach(b => { if (b > 1) v[b] = rand32() & 1 ? ONE : 0; }); edge(); }
      }
      else if (c.cmd === 'repeat') { for (let k = 0; k < c.n; k++) run(c.body); }
      else if (c.cmd === 'show') for (const nm of a) { const s = net.signals.find(x => x.name === nm); if (!s) throw new Error(`show: no signal ${nm}`); if (!extra.includes(s)) extra.push(s); }
      else throw new Error(`unknown command: ${c.line}`);
    }
  }
  run(prog);
  evalComb(net, v); sample();
  // toggle coverage over named bits
  const cov = [];
  const clkBits = new Set(net.dffs.map(f => f.clk));
  for (const s of net.signals) s.bits.forEach((b, i) => { if (b > 1 && !clkBits.has(b)) cov.push({ name: s.bits.length > 1 ? `${s.name}[${i}]` : s.name, rise: !!(tog[b] & 1), fall: !!(tog[b] & 2) }); });
  const uniq = Object.values(Object.fromEntries(cov.map(c => [c.name, c])));
  const full = uniq.filter(c => c.rise && c.fall).length;
  const sigs = [...net.ports.filter(p => p.name !== net.clk).map(p => ({ name: p.name, width: p.bits.length, dir: p.dir })), ...extra.map(s => ({ name: s.name, width: s.bits.length, dir: 'internal' }))];
  return { trace, checks, cycles: cycle, sigs, coverage: { items: uniq, full, total: uniq.length } };
}

function vcd(sim, clkName) {
  const ids = sim.sigs.map((s, i) => { let n = i + 33, id = ''; do { id += String.fromCharCode(33 + (n % 94)); n = Math.floor(n / 94); } while (n > 0); return id; });
  let out = '$timescale 1ns $end\n$scope module top $end\n';
  if (clkName) out += `$var wire 1 ! ${clkName} $end\n`;
  sim.sigs.forEach((s, i) => { out += `$var wire ${s.width} ${ids[i]} ${s.name} $end\n`; });
  out += '$upscope $end\n$enddefinitions $end\n';
  sim.trace.forEach((row, t) => {
    out += `#${t * 10}\n` + (clkName ? '0!\n' : '');
    sim.sigs.forEach((s, i) => { const x = row[s.name]; out += s.width === 1 ? `${x}${ids[i]}\n` : `b${x.toString(2)} ${ids[i]}\n`; });
    if (clkName) out += `#${t * 10 + 5}\n1!\n`;
  });
  return out;
}

/* ---------- static timing ---------- */
function parseSdc(text) {
  const c = { period: 10, inDelay: 0, outDelay: 0, uncertainty: 0 };
  for (const raw of text.split('\n')) {
    const l = raw.replace(/#.*/, '').trim(); if (!l) continue;
    let m;
    if ((m = l.match(/create_clock\b.*-period\s+([\d.]+)/))) c.period = +m[1];
    else if ((m = l.match(/set_input_delay\s+(?:-max\s+)?([\d.]+)/))) c.inDelay = +m[1];
    else if ((m = l.match(/set_output_delay\s+(?:-max\s+)?([\d.]+)/))) c.outDelay = +m[1];
    else if ((m = l.match(/set_clock_uncertainty\s+([\d.]+)/))) c.uncertainty = +m[1];
  }
  return c;
}
function sta(net, sdc) {
  const T = sdc.period * 1000, unc = sdc.uncertainty * 1000;
  const N = net.N, arr = new Float64Array(N).fill(-Infinity), amin = new Float64Array(N).fill(Infinity), from = new Int32Array(N).fill(-1);
  const startOf = new Array(N).fill(null);
  for (const p of net.inputs) for (const b of p.bits) { arr[b] = amin[b] = sdc.inDelay * 1000; startOf[b] = 'in:' + p.name; }
  for (const f of net.dffs) { arr[f.q] = amin[f.q] = FF.clk2q; startOf[f.q] = 'ff:' + net.names[f.q]; }
  arr[0] = arr[1] = -Infinity; amin[0] = amin[1] = Infinity;
  const gdelay = (g) => { const d = DELAY[g.type] || [100, 15]; return d[0] + d[1] * Math.max(1, net.fanout[g.out]); };
  for (const g of net.order) {
    const d = gdelay(g); let best = -Infinity, bi = -1, mn = Infinity;
    for (const x of g.ins) { if (arr[x] > best) { best = arr[x]; bi = x; } if (amin[x] < mn) mn = amin[x]; }
    if (bi >= 0 && best > -Infinity) { arr[g.out] = best + d; from[g.out] = bi; amin[g.out] = mn + d; }
  }
  const ends = [];
  for (const f of net.dffs) if (arr[f.d] > -Infinity) ends.push({ kind: 'setup', to: 'ff:' + net.names[f.q], pin: f.d, req: T - FF.setup - unc, arr: arr[f.d], holdArr: amin[f.d] });
  for (const p of net.outputs) for (const b of p.bits) if (arr[b] > -Infinity) ends.push({ kind: 'output', to: 'out:' + p.name, pin: b, req: T - sdc.outDelay * 1000 - unc, arr: arr[b] });
  const hold = [];
  for (const f of net.dffs) if (amin[f.d] < Infinity) hold.push({ to: 'ff:' + net.names[f.q], arr: amin[f.d], req: FF.hold + unc, slack: amin[f.d] - (FF.hold + unc) });
  for (const e of ends) e.slack = e.req - e.arr;
  ends.sort((a, b) => a.slack - b.slack);
  const trace = (pin) => { const pts = []; let x = pin; while (x >= 0) { const g = net.driver[x] >= 0 ? net.gates[net.driver[x]] : null; pts.push({ net: net.names[x], at: arr[x], cell: g ? CELLNAME[g.type] || g.type : null, inst: g ? g.label : startOf[x] }); x = from[x]; } return pts.reverse(); };
  const paths = ends.slice(0, 8).map(e => ({ ...e, points: trace(e.pin), from: (trace(e.pin)[0] || {}).inst }));
  const wns = ends.length ? Math.min(0, ends[0].slack) : 0, tns = ends.reduce((s, e) => s + Math.min(0, e.slack), 0);
  const crit = ends.length ? ends[0].arr + (ends[0].kind === 'setup' ? FF.setup : sdc.outDelay * 1000) + unc : 0;
  hold.sort((a, b) => a.slack - b.slack);
  return { period: T, endpoints: ends.length, wns, tns, violations: ends.filter(e => e.slack < 0).length, fmax: crit > 0 ? 1e6 / crit : Infinity,
           paths, hold: hold.slice(0, 5), holdViol: hold.filter(h => h.slack < 0).length, hist: ends.map(e => e.slack) };
}

/* ---------- faults (full-scan view: flop outputs are pseudo-inputs, flop inputs pseudo-outputs) ---------- */
function scanView(net) {
  const pis = [], pos = [];
  for (const p of net.inputs) p.bits.forEach((b, i) => { if (b > 1) pis.push({ net: b, name: p.bits.length > 1 ? `${p.name}[${i}]` : p.name }); });
  for (const f of net.dffs) pis.push({ net: f.q, name: net.names[f.q] + ' (scan)' });
  for (const p of net.outputs) p.bits.forEach((b, i) => pos.push({ net: b, name: p.bits.length > 1 ? `${p.name}[${i}]` : p.name }));
  for (const f of net.dffs) pos.push({ net: f.d, name: net.names[f.q] + '.D (scan)' });
  return { pis, pos };
}
function faultList(net) {
  const sv = scanView(net), fl = [];
  const used = new Set(); for (const g of net.gates) g.ins.forEach(x => used.add(x)); for (const o of sv.pos) used.add(o.net);
  const stems = new Set([...sv.pis.map(p => p.net), ...net.gates.map(g => g.out)]);
  for (const s of stems) if (s > 1 && used.has(s)) for (const val of [0, 1]) fl.push({ net: s, val, gate: -1, pin: -1, g: null, name: `${net.names[s]} s-a-${val}` });
  for (const g of net.gates) g.ins.forEach((x, k) => { if (x > 1 && net.fanout[x] > 1) for (const val of [0, 1]) fl.push({ net: x, val, gate: 1, pin: k, g, name: `${net.names[x]} -> ${g.label}.${GATES[g.type][0][k]} s-a-${val}` }); });
  return fl;
}
// patterns: array of Uint8Array (one value per PI of the scan view). Returns detected[] and, if wanted, per-pattern fail bits.
function faultSim(net, faults, patterns, opts = {}) {
  const sv = scanView(net), good = new Uint32Array(net.N), bad = new Uint32Array(net.N);
  const det = new Int32Array(faults.length).fill(-1), sig = opts.signature ? faults.map(() => []) : null;
  for (let base = 0; base < patterns.length; base += 32) {
    const chunk = patterns.slice(base, base + 32), mask = chunk.length === 32 ? ONE : ((1 << chunk.length) - 1) >>> 0;
    good.fill(0);
    sv.pis.forEach((p, i) => { let w = 0; chunk.forEach((pt, k) => { if (pt[i]) w |= 1 << k; }); good[p.net] = w >>> 0; });
    evalComb(net, good);
    for (let f = 0; f < faults.length; f++) {
      if (det[f] >= 0 && !sig) continue;
      bad.set(good);
      evalComb(net, bad, faults[f]);
      let diffAll = 0;
      for (let o = 0; o < sv.pos.length; o++) { const d = ((good[sv.pos[o].net] ^ bad[sv.pos[o].net]) & mask) >>> 0; if (d) { diffAll |= d; if (sig) for (let k = 0; k < 32; k++) if (d >>> k & 1) sig[f].push((base + k) * 4096 + o); } }
      if (diffAll && det[f] < 0) det[f] = base + Math.clz32(0) - 32 + (31 - Math.clz32(diffAll & -diffAll));
    }
  }
  return { detected: det, signatures: sig, pis: sv.pis.length, pos: sv.pos.length };
}

/* ---------- PODEM (combinational, on the full-scan view) ---------- */
// three-valued simulation of the good and the faulty circuit: values 0, 1, 2 (= X)
function sim3(net, pinVal, fault) {
  const g3 = new Uint8Array(net.N).fill(2), f3 = new Uint8Array(net.N).fill(2);
  g3[0] = f3[0] = 0; g3[1] = f3[1] = 1;
  for (const [n, x] of pinVal) { g3[n] = f3[n] = x; }
  if (fault.gate < 0 && fault.net > 1 && net.driver[fault.net] < 0) f3[fault.net] = fault.val;
  const ev = (t, a) => {
    const b = (x) => x === 2;
    switch (t) {
      case '$_BUF_': return a[0];
      case '$_NOT_': return a[0] === 2 ? 2 : 1 - a[0];
      case '$_AND_': return a[0] === 0 || a[1] === 0 ? 0 : (b(a[0]) || b(a[1]) ? 2 : 1);
      case '$_NAND_': { const r = ev('$_AND_', a); return r === 2 ? 2 : 1 - r; }
      case '$_OR_': return a[0] === 1 || a[1] === 1 ? 1 : (b(a[0]) || b(a[1]) ? 2 : 0);
      case '$_NOR_': { const r = ev('$_OR_', a); return r === 2 ? 2 : 1 - r; }
      case '$_XOR_': return b(a[0]) || b(a[1]) ? 2 : a[0] ^ a[1];
      case '$_XNOR_': return b(a[0]) || b(a[1]) ? 2 : 1 - (a[0] ^ a[1]);
      case '$_ANDNOT_': return ev('$_AND_', [a[0], a[1] === 2 ? 2 : 1 - a[1]]);
      case '$_ORNOT_': return ev('$_OR_', [a[0], a[1] === 2 ? 2 : 1 - a[1]]);
      case '$_MUX_': return a[2] === 0 ? a[0] : a[2] === 1 ? a[1] : (a[0] === a[1] && a[0] !== 2 ? a[0] : 2);
      case '$_NMUX_': { const r = ev('$_MUX_', a); return r === 2 ? 2 : 1 - r; }
      case '$_AOI3_': { const r = ev('$_OR_', [ev('$_AND_', [a[0], a[1]]), a[2]]); return r === 2 ? 2 : 1 - r; }
      case '$_OAI3_': { const r = ev('$_AND_', [ev('$_OR_', [a[0], a[1]]), a[2]]); return r === 2 ? 2 : 1 - r; }
      case '$_AOI4_': { const r = ev('$_OR_', [ev('$_AND_', [a[0], a[1]]), ev('$_AND_', [a[2], a[3]])]); return r === 2 ? 2 : 1 - r; }
      case '$_OAI4_': { const r = ev('$_AND_', [ev('$_OR_', [a[0], a[1]]), ev('$_OR_', [a[2], a[3]])]); return r === 2 ? 2 : 1 - r; }
    }
    return 2;
  };
  for (const g of net.order) {
    g3[g.out] = ev(g.type, g.ins.map(x => g3[x]));
    const fin = g.ins.map((x, k) => (fault.g === g && fault.pin === k) ? fault.val : f3[x]);
    f3[g.out] = ev(g.type, fin);
    if (fault.gate < 0 && fault.net === g.out) f3[g.out] = fault.val;
  }
  return [g3, f3];
}
const CTRL = { $_AND_: 0, $_NAND_: 0, $_OR_: 1, $_NOR_: 1, $_ANDNOT_: null, $_ORNOT_: null };
const INV = { $_NOT_: 1, $_NAND_: 1, $_NOR_: 1, $_XNOR_: 1, $_NMUX_: 1, $_AOI3_: 1, $_OAI3_: 1, $_AOI4_: 1, $_OAI4_: 1 };
function podem(net, fault, limit = 200) {
  const sv = scanView(net), isPI = new Map(sv.pis.map((p, i) => [p.net, i]));
  const assign = new Map(); let backtracks = 0;
  const site = fault.gate < 0 ? fault.net : fault.net;
  const status = () => {
    const [g, f] = sim3(net, assign, fault);
    for (const o of sv.pos) if (g[o.net] !== 2 && f[o.net] !== 2 && g[o.net] !== f[o.net]) return { ok: true, g, f };
    // fault activated?
    const act = fault.gate < 0 ? g[site] : g[fault.net];
    if (act === fault.val) return { dead: true };
    // D-frontier: gates with an error on an input and X on the output
    const front = [];
    for (const gt of net.order) {
      const err = gt.ins.some((x, k) => { const fv = (fault.g === gt && fault.pin === k) ? fault.val : f[x]; return g[x] !== 2 && fv !== 2 && g[x] !== fv; });
      if (err && (g[gt.out] === 2 || f[gt.out] === 2)) front.push(gt);
    }
    if (act !== 2 && !front.length) return { dead: true };
    return { g, f, act, front };
  };
  function objective(st) {
    if (st.act === 2) return [site, 1 - fault.val];
    for (const gt of st.front) {
      const c = CTRL[gt.type];
      for (let k = 0; k < gt.ins.length; k++) { const x = gt.ins[k]; if (st.g[x] === 2) {
        let want = c === undefined || c === null ? 0 : 1 - c;
        if (gt.type === '$_ANDNOT_') want = k === 0 ? 1 : 0; if (gt.type === '$_ORNOT_') want = k === 0 ? 0 : 1;
        if (gt.type === '$_MUX_' || gt.type === '$_NMUX_') { // select towards the erroneous data input
          const errA = st.g[gt.ins[0]] !== st.f[gt.ins[0]] && st.g[gt.ins[0]] !== 2 && st.f[gt.ins[0]] !== 2;
          if (k === 2) want = errA ? 0 : 1; else continue; }
        return [x, want]; } }
    }
    return null;
  }
  function backtrace(n, val, g) {
    for (let guard = 0; guard < 100000; guard++) {
      if (isPI.has(n)) return [n, val];
      const d = net.driver[n]; if (d < 0) return null;
      const gt = net.gates[d];
      if (INV[gt.type]) val = 1 - val;
      const xs = gt.ins.filter(x => g[x] === 2 && x > 1);
      if (!xs.length) return null;
      n = xs[0];
      if (gt.type === '$_ANDNOT_' && n === gt.ins[1]) val = 1 - val;
      if (gt.type === '$_ORNOT_' && n === gt.ins[1]) val = 1 - val;
    }
    return null;
  }
  function rec() {
    const st = status();
    if (st.ok) return true;
    if (st.dead) return false;
    const obj = objective(st); if (!obj) return false;
    const bt = backtrace(obj[0], obj[1], st.g); if (!bt) return false;
    const [pi, v] = bt;
    for (const tryV of [v, 1 - v]) {
      assign.set(pi, tryV);
      if (rec()) return true;
      if (++backtracks > limit) { assign.delete(pi); return false; }
    }
    assign.delete(pi);
    return false;
  }
  const ok = rec();
  if (!ok) return { found: false, aborted: backtracks > limit, backtracks };
  const cube = sv.pis.map(p => assign.has(p.net) ? assign.get(p.net) : 2);
  return { found: true, cube, backtracks };
}
function atpg(net, opts = {}) {
  const faults = faultList(net), sv = scanView(net);
  let rng = opts.seed || 0x9e3779b9;
  const rnd = () => { rng ^= rng << 13; rng >>>= 0; rng ^= rng >>> 17; rng ^= rng << 5; rng >>>= 0; return rng & 1; };
  const patterns = [], status = new Array(faults.length).fill('undetected'); // detected | redundant | aborted
  // phase 1: random patterns until they stop paying
  const randN = opts.random === undefined ? 64 : opts.random;
  if (randN) { const rp = Array.from({ length: randN }, () => Uint8Array.from(sv.pis, rnd)); const r = faultSim(net, faults, rp);
    const useful = new Set(); r.detected.forEach((p, f) => { if (p >= 0) { status[f] = 'detected'; useful.add(p); } });
    [...useful].sort((a, b) => a - b).forEach(p => patterns.push(rp[p])); }
  // phase 2: PODEM on what is left
  let tried = 0;
  for (let f = 0; f < faults.length; f++) {
    if (status[f] !== 'undetected') continue;
    tried++;
    const r = podem(net, faults[f], opts.backtracks || 100);
    if (!r.found) { status[f] = r.aborted ? 'aborted' : 'redundant'; continue; }
    const pt = Uint8Array.from(r.cube, x => x === 2 ? rnd() : x);
    patterns.push(pt);
    const rest = []; faults.forEach((x, k) => { if (status[k] === 'undetected') rest.push(k); });
    const fs = faultSim(net, rest.map(k => faults[k]), [pt]);
    fs.detected.forEach((p, i) => { if (p >= 0) status[rest[i]] = 'detected'; });
    if (status[f] !== 'detected') status[f] = 'aborted';
  }
  // reverse-order compaction
  const before = patterns.length;
  const keep = [], left = new Set(faults.map((_, k) => k).filter(k => status[k] === 'detected'));
  for (let p = patterns.length - 1; p >= 0 && left.size; p--) {
    const ids = [...left], r = faultSim(net, ids.map(k => faults[k]), [patterns[p]]);
    let any = false; r.detected.forEach((d, i) => { if (d >= 0) { left.delete(ids[i]); any = true; } });
    if (any) keep.push(patterns[p]);
  }
  keep.reverse();
  const fin = faultSim(net, faults, keep);
  fin.detected.forEach((d, k) => { status[k] = d >= 0 ? 'detected' : (status[k] === 'detected' ? 'aborted' : status[k]); });
  const n = (s) => status.filter(x => x === s).length;
  const det = n('detected'), red = n('redundant');
  return { faults, status, patterns: keep, before, pis: sv.pis, pos: sv.pos, podemRuns: tried,
           detected: det, redundant: red, aborted: n('aborted'), undetected: n('undetected'),
           faultCoverage: det / faults.length, testCoverage: det / Math.max(1, faults.length - red) };
}

/* ---------- scan planning ---------- */
function scanPlan(net, chains, patterns, shiftMHz = 50) {
  const F = net.dffs.length, L = Math.ceil(F / Math.max(1, chains));
  const order = net.dffs.map(f => net.names[f.q]).sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  const list = Array.from({ length: chains }, (_, c) => order.slice(c * L, (c + 1) * L));
  const cycles = (patterns + 1) * L + patterns; // shift in/out overlapped, one capture per pattern
  return { flops: F, chains: list, length: L, cycles, timeUs: cycles / shiftMHz, extraPins: 2 * chains + 1, muxes: F };
}

/* ---------- logic BIST ---------- */
const PRIM = { 2: [2, 1], 3: [3, 2], 4: [4, 3], 5: [5, 3], 6: [6, 5], 7: [7, 6], 8: [8, 6, 5, 4], 9: [9, 5], 10: [10, 7], 11: [11, 9], 12: [12, 6, 4, 1], 13: [13, 4, 3, 1], 14: [14, 5, 3, 1], 15: [15, 14], 16: [16, 15, 13, 4], 17: [17, 14], 18: [18, 11], 19: [19, 6, 2, 1], 20: [20, 17], 21: [21, 19], 22: [22, 21], 23: [23, 18], 24: [24, 23, 22, 17], 25: [25, 22], 26: [26, 6, 2, 1], 27: [27, 5, 2, 1], 28: [28, 25], 29: [29, 27], 30: [30, 6, 4, 1], 31: [31, 28], 32: [32, 22, 2, 1] };
function lfsr(width, seed) { // Fibonacci LFSR, maximal length taps from PRIM
  const taps = PRIM[Math.min(32, Math.max(2, width))]; let s = (seed >>> 0) || 1; const w = Math.min(32, Math.max(2, width));
  const mask = w === 32 ? ONE : ((1 << w) - 1) >>> 0;
  return () => { let b = 0; for (const t of taps) b ^= (s >>> (t - 1)) & 1; s = (((s << 1) | b) & mask) >>> 0; return s; };
}
function lbist(net, count, opts = {}) {
  const sv = scanView(net), faults = faultList(net), width = Math.min(32, Math.max(sv.pis.length, opts.width || 16));
  const next = lfsr(width, opts.seed || 1), pats = [];
  for (let k = 0; k < count; k++) { let pt = new Uint8Array(sv.pis.length), w = 0; for (let i = 0; i < sv.pis.length; i++) { if (i % width === 0) w = next(); pt[i] = (w >>> (i % width)) & 1; } pats.push(pt); }
  const r = faultSim(net, faults, pats);
  const curve = []; const step = Math.max(1, Math.floor(count / 40));
  const sorted = [...r.detected].filter(x => x >= 0).sort((a, b) => a - b);
  for (let n = step, j = 0; n <= count; n += step) { while (j < sorted.length && sorted[j] < n) j++; curve.push([n, j / faults.length]); }
  // MISR over the good responses (width = number of scan-view outputs, capped at 32)
  const good = new Uint32Array(net.N), mw = Math.min(32, Math.max(2, sv.pos.length)), mt = PRIM[mw]; let misr = 0;
  for (const pt of pats) { good.fill(0); sv.pis.forEach((p, i) => { good[p.net] = pt[i] ? 1 : 0; }); evalComb(net, good);
    let fb = 0; for (const t of mt) fb ^= (misr >>> (t - 1)) & 1;
    let resp = 0; sv.pos.forEach((o, i) => { resp ^= (good[o.net] & 1) << (i % mw); });
    misr = ((((misr << 1) | fb) ^ resp) & (mw === 32 ? ONE : (1 << mw) - 1)) >>> 0; }
  const hard = faults.filter((_, k) => r.detected[k] < 0).slice(0, 30).map(f => f.name);
  const det = r.detected.filter(x => x >= 0).length;
  return { patterns: count, width, coverage: det / faults.length, detected: det, total: faults.length, curve, misr, misrWidth: mw, aliasing: Math.pow(2, -mw), resistant: hard };
}

/* ---------- memory BIST ---------- */
const MARCH = {
  'MATS+': '{b(w0); u(r0,w1); d(r1,w0)}',
  'March X': '{b(w0); u(r0,w1); d(r1,w0); b(r0)}',
  'March Y': '{b(w0); u(r0,w1,r1); d(r1,w0,r0); b(r0)}',
  'March C-': '{b(w0); u(r0,w1); u(r1,w0); d(r0,w1); d(r1,w0); b(r0)}',
  'March B': '{b(w0); u(r0,w1,r1,w0,r0,w1); u(r1,w0,w1); d(r1,w0,w1,w0); d(r0,w1,w0)}',
  'March C- + retention': '{b(w0); u(r0,w1); b(del); u(r1,w0); b(del); d(r0,w1); d(r1,w0); b(r0)}',
  'March SS': '{b(w0); u(r0,r0,w0,r0,w1); u(r1,r1,w1,r1,w0); d(r0,r0,w0,r0,w1); d(r1,r1,w1,r1,w0); b(r0)}',
};
function parseMarch(s) {
  const els = [...s.matchAll(/([bud⇕⇑⇓])\s*\(([^)]*)\)/g)].map(m => ({ dir: { b: 'u', u: 'u', d: 'd', '⇕': 'u', '⇑': 'u', '⇓': 'd' }[m[1]], any: m[1] === 'b' || m[1] === '⇕', ops: m[2].split(',').map(x => x.trim()).filter(Boolean) }));
  if (!els.length) throw new Error('write March elements like u(r0,w1)');
  for (const e of els) for (const o of e.ops) if (!/^([rw][01]|del)$/.test(o)) throw new Error('bad operation ' + o);
  return els;
}
function memFaults(words) { // a representative fault set for a 1-bit-wide memory of `words` cells
  const F = [], pick = (k) => (k * 7 + 3) % words;
  for (let k = 0; k < 4; k++) { F.push({ kind: 'SAF0', c: pick(k) }); F.push({ kind: 'SAF1', c: pick(k + 4) }); }
  for (let k = 0; k < 4; k++) { F.push({ kind: 'TF up', c: pick(k + 8) }); F.push({ kind: 'TF down', c: pick(k + 12) }); }
  const pairs = [[1, 5], [6, 2], [3, 9], [10, 4]].map(([a, v]) => [a % words, v % words]).filter(([a, v]) => a !== v);
  for (const [a, v] of pairs) for (const t of ['CFin up', 'CFin down', 'CFid up->0', 'CFid up->1', 'CFid down->0', 'CFid down->1', 'CFst 0->0', 'CFst 1->1']) F.push({ kind: t, a, v, c: v });
  F.push({ kind: 'AF no cell', c: pick(20) }); F.push({ kind: 'AF two cells', c: pick(21), c2: pick(22) }); F.push({ kind: 'AF shared cell', c: pick(23), c2: pick(24) });
  F.push({ kind: 'SOF', c: pick(25) }); F.push({ kind: 'DRF', c: pick(26) });
  return F;
}
function runMarch(els, words, f) { // returns { detected, firstFail }
  const mem = new Uint8Array(words).fill(0); let fails = 0, first = null, tick = 0;
  const addr = (a) => { if (!f) return [a];
    if (f.kind === 'AF no cell' && a === f.c) return [];
    if (f.kind === 'AF two cells' && a === f.c) return [f.c, f.c2];
    if (f.kind === 'AF shared cell' && a === f.c2) return [f.c];
    return [a]; };
  const write = (c, d) => {
    if (!f) { mem[c] = d; return; }
    const old = mem[c];
    if (f.kind === 'SAF0' && c === f.c) d = 0; if (f.kind === 'SAF1' && c === f.c) d = 1;
    if (f.kind === 'TF up' && c === f.c && old === 0 && d === 1) d = 0; if (f.kind === 'TF down' && c === f.c && old === 1 && d === 0) d = 1;
    if (f.kind === 'SOF' && c === f.c) return;
    mem[c] = d;
    if (f.a === c && old !== d) { const up = d === 1;
      if (f.kind === 'CFin up' && up) mem[f.v] ^= 1; if (f.kind === 'CFin down' && !up) mem[f.v] ^= 1;
      if (f.kind === 'CFid up->0' && up) mem[f.v] = 0; if (f.kind === 'CFid up->1' && up) mem[f.v] = 1;
      if (f.kind === 'CFid down->0' && !up) mem[f.v] = 0; if (f.kind === 'CFid down->1' && !up) mem[f.v] = 1; }
    if (f.kind === 'CFst 0->0' && c === f.v && mem[f.a] === 0) mem[f.v] = 0;
    if (f.kind === 'CFst 1->1' && c === f.v && mem[f.a] === 1) mem[f.v] = 1;
  };
  let lastRead = -1;
  const read = (cs) => { if (!cs.length) return 2; let v = cs.map(c => mem[c]);
    if (f && f.kind === 'SOF' && cs[0] === f.c) return lastRead < 0 ? 0 : lastRead; // stuck-open: sense amp keeps the previous value
    const r = v.length > 1 ? (v[0] & v[1]) : v[0]; lastRead = r; return r; };
  els.forEach((e, ei) => {
    const seq = e.dir === 'd' ? Array.from({ length: words }, (_, i) => words - 1 - i) : Array.from({ length: words }, (_, i) => i);
    for (const a of seq) for (const op of e.ops) {
      const cs = addr(a), d = +op[1];
      if (op === 'del') { if (f && f.kind === 'DRF' && a === f.c) mem[f.c] = 0; tick++; continue; }
      if (op[0] === 'w') cs.forEach(c => write(c, d));
      else { let r = read(cs); if (r === 2) r = 1 - d; if (r !== d) { fails++; if (!first) first = { element: ei, addr: a, op }; } }
      tick++;
    }
  });
  return { detected: fails > 0, first, fails, ops: tick };
}
function mbist(marchText, words) {
  const els = parseMarch(marchText), F = memFaults(words), ops = runMarch(els, words, null);
  if (ops.fails) throw new Error('the algorithm fails on a fault-free memory: every read must expect the value last written');
  const rows = F.map(f => ({ ...f, ...runMarch(els, words, f) }));
  const kinds = {}; for (const r of rows) { const k = r.kind.replace(/ \d.*$/, ''); (kinds[k] = kinds[k] || [0, 0]); kinds[k][1]++; if (r.detected) kinds[k][0]++; }
  const n = els.reduce((s, e) => s + e.ops.length, 0);
  return { complexity: `${n}N`, ops: ops.ops, rows, kinds, coverage: rows.filter(r => r.detected).length / rows.length };
}

/* ---------- diagnosis ---------- */
function diagnose(net, atpgRes, hiddenIndex) {
  const faults = atpgRes.faults, pats = atpgRes.patterns;
  const r = faultSim(net, faults, pats, { signature: true });
  const observed = new Set(r.signatures[hiddenIndex]);
  const cands = faults.map((f, k) => { const s = r.signatures[k]; let match = 0; for (const x of s) if (observed.has(x)) match++;
    const extra = s.length - match, miss = observed.size - match; return { k, name: f.name, match, extra, miss, score: match / Math.max(1, observed.size + extra) }; });
  cands.sort((a, b) => b.score - a.score || a.extra - b.extra);
  const log = [...observed].slice(0, 60).map(x => ({ pattern: Math.floor(x / 4096), out: atpgRes.pos[x % 4096].name }));
  const top = cands.filter(c => c.score > 0).slice(0, 8);
  const tie = cands.filter(c => c.score === (top[0] || {}).score && c.extra === (top[0] || {}).extra).length;
  return { failing: observed.size, log, candidates: top, equivalentClass: tie, hidden: faults[hiddenIndex].name, rank: cands.findIndex(c => c.k === hiddenIndex) + 1 };
}

return { build, stats, simulate, vcd, parseSdc, sta, faultList, faultSim, podem, atpg, scanView, scanPlan, lbist, lfsr, mbist, MARCH, parseMarch, diagnose, DELAY, CELLNAME, FF };
})();
if (typeof module !== 'undefined') module.exports = WB;
