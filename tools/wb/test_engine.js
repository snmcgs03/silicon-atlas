// Tests for book/wb/engine.js and every Workbench example (book/wb/presets.js).
// Run: bash tools/wb/run_tests.sh   (needs yosys or yowasp-yosys, and node)
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const ROOT = path.resolve(__dirname, '../..'), WB = require(path.join(ROOT, 'book/wb/engine.js'));
const P = new Function(fs.readFileSync(path.join(ROOT, 'book/wb/presets.js'), 'utf8') + '; return {WB_PRESETS, WB_SPICE};')();
const YOSYS = process.env.YOSYS || 'yosys', TMP = fs.mkdtempSync(path.join(ROOT, 'build/wb-'));
const SCRIPT = 'read_verilog -sv a.v; hierarchy -top top; synth -flatten -noabc -top top; async2sync; dfflegalize -cell $_DFF_P_ 01 -cell $_DFF_N_ 01; opt_clean -purge; setundef -undriven -zero; write_json net.json';
function netOf(src) { fs.writeFileSync(path.join(TMP, 'a.v'), src); execFileSync(YOSYS, ['-q', '-p', SCRIPT], { cwd: TMP }); return WB.build(JSON.parse(fs.readFileSync(path.join(TMP, 'net.json'))), 'top'); }
let pass = 0, fail = 0; const ok = (c, m) => { if (c) pass++; else { fail++; console.log('FAIL', m); } };
for (const [name, p] of Object.entries(P.WB_PRESETS)) {
  const net = netOf(p.A), sim = WB.simulate(net, p.stim);
  ok(sim.checks.length > 0 && sim.checks.every(c => c.ok), `${name}: stimulus checks ${sim.checks.filter(c => !c.ok).map(c => c.sig + '@' + c.cycle + ' got ' + c.got).join(', ')}`);
  const a = WB.atpg(net), re = WB.faultSim(net, a.faults, a.patterns);
  ok(re.detected.filter(x => x >= 0).length === a.detected, `${name}: ATPG pattern set re-detects what it claims`);
  ok(a.testCoverage > 0.98, `${name}: test coverage ${a.testCoverage}`);
  // a planted bug must be caught by the example's stimulus: flip one output bit of a gate
  const st = WB.sta(net, WB.parseSdc(p.sdc)); ok(st.endpoints > 0 && isFinite(st.wns), `${name}: STA endpoints`);
  console.log(`${name}: ${WB.stats(net).cells} cells, ${sim.checks.length} checks, ATPG ${(100 * a.testCoverage).toFixed(2)}% with ${a.patterns.length} patterns, ${a.redundant} redundant, Fmax ${st.fmax.toFixed(0)} MHz`);
}
// redundancy example: ATPG must prove at least one redundant fault
{ const net = netOf(P.WB_PRESETS['Redundant logic (ATPG finds it)'].A), a = WB.atpg(net); ok(a.redundant >= 1, 'redundant fault proved'); }
// an adder netlist mutated (stuck-at) is caught by the simulation checks of the ALU example
{ const p = P.WB_PRESETS['8-bit ALU (combinational)'], net = netOf(p.A.replace('y = a + b', 'y = a | b')); const sim = WB.simulate(net, p.stim); ok(sim.checks.some(c => !c.ok), 'mutant ALU fails its checks'); }
// STA: pipelining shortens the critical path
{ const p = P.WB_PRESETS['Pipelining a multiplier chain'], one = p.A.replace(/always @\(posedge clk\) begin[\s\S]*?\n  end/, 'always @(posedge clk) y <= a * b * c;');
  const a = WB.sta(netOf(p.A), WB.parseSdc(p.sdc)), b = WB.sta(netOf(one), WB.parseSdc(p.sdc));
  ok(a.fmax > b.fmax * 1.3, `pipeline register raises Fmax (${a.fmax.toFixed(0)} vs ${b.fmax.toFixed(0)} MHz)`); }
// March tests: textbook results
const M = (k) => WB.mbist(WB.MARCH[k], 16).kinds;
ok(M('MATS+')['TF down'][0] === 0, 'MATS+ misses down transitions'); ok(M('March C-')['TF down'][0] === 4, 'March C- finds every transition fault');
ok(M('March C-').CFst[0] === 8 && M('March C-')['CFid up->1'][0] === 4, 'March C- finds idempotent and state coupling faults');
ok(M('March C-').DRF[0] === 0 && M('March C- + retention').DRF[0] === 1, 'retention needs a pause element');
ok(M('March Y').SOF[0] === 1 && M('March C-').SOF[0] === 0, 'stuck-open needs a read right after a write (March Y)');
// LFSR period is maximal
for (const w of [4, 5, 8, 12, 16]) { const n = WB.lfsr(w, 1), s0 = n(); let k = 1; while (n() !== s0 && k < 70000) k++; ok(k === (1 << w) - 1, `LFSR width ${w} period ${k}`); }
// diagnosis ranks the injected fault first (or inside its equivalence class)
{ const net = netOf(P.WB_PRESETS['8-bit ALU (combinational)'].A), a = WB.atpg(net); let good = 0, n = 0;
  for (let k = 0; k < a.faults.length; k += 37) if (a.status[k] === 'detected') { n++; const d = WB.diagnose(net, a, k); if (d.rank <= d.equivalentClass) good++; }
  ok(good === n, `diagnosis: ${good}/${n} injected faults ranked first or tied in their class`); }
fs.rmSync(TMP, { recursive: true });
const line = `workbench ${pass} passed ${fail} failed`;
fs.writeFileSync(path.join(ROOT, 'build/wb_tests.txt'), line + '\n'); console.log(line); process.exit(fail ? 1 : 0);
