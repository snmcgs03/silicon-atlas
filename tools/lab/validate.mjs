// Run the Proving Ground grading jobs with the same WebAssembly Yosys the browser uses.
// usage: node tools/lab/validate.mjs <jobs.json> <results.json>
// env: YOWASP = path to @yowasp/yosys/gen/bundle.js (default: resolve the package)
//      JOB_TIMEOUT_MS = give up on one Yosys run after this long (verdict 'timeout'); default 120000
import { readFileSync, writeFileSync } from 'node:fs';
import { Worker } from 'node:worker_threads';
const MOD = process.env.YOWASP || '@yowasp/yosys';
const LIMIT = +(process.env.JOB_TIMEOUT_MS || 120000);
const strip = (s) => s.replace(/\x1b\[[0-9;]*m/g, '');
const WORKER = `
import { parentPort, workerData } from 'node:worker_threads';
const { runYosys } = await import(workerData.mod);
const dec = new TextDecoder();
parentPort.on('message', async ({ files, script }) => {
  let log = '';
  const io = { stdout: (b) => { if (b) log += dec.decode(b); }, stderr: (b) => { if (b) log += dec.decode(b); } };
  try { await runYosys(['-s', 'run.ys'], { ...files, 'run.ys': script }, io); } catch (e) { log += '\\n[exit ' + (e.code ?? e) + ']'; }
  parentPort.postMessage(log);
});`;
let w = null;
function worker() { if (!w) w = new Worker(WORKER, { eval: true, workerData: { mod: MOD } }); return w; }
function run(files, script) {
  return new Promise((resolve) => {
    const wk = worker();
    const t = setTimeout(() => { wk.terminate(); w = null; resolve('[timeout]'); }, LIMIT);
    wk.once('message', (log) => { clearTimeout(t); resolve(strip(log)); });
    wk.postMessage({ files, script });
  });
}
export function verdict(log) {
  if (log === '[timeout]') return 'timeout';
  if (/no model found/.test(log)) return 'pass';
  if (/model found: FAIL|proof did fail/.test(log)) return 'fail';
  return 'error';
}
const [, , inp, outp] = process.argv;
const set = JSON.parse(readFileSync(inp, 'utf8'));
const res = [];
for (const c of set) {
  const user = { [c.file]: Buffer.from(c.src, 'base64').toString() };
  const got = [], ms = [];
  let tail = '';
  for (const j of c.jobs) {
    const files = { ...user };
    for (const [k, v] of Object.entries(j.files)) files[k] = Buffer.from(v, 'base64').toString();
    const t0 = Date.now(); const log = await run(files, j.script); ms.push(Date.now() - t0);
    const v = verdict(log); got.push(v);
    if (v === 'error') tail = log.split('\n').filter((l) => /ERROR/.test(l)).slice(-2).join(' | ');
    if (c.what === 'mutant' && v !== 'fail') break;
  }
  let cells = null;
  if (c.stat) {
    const log = await run(user, c.stat);
    const blk = log.slice(log.lastIndexOf('==='));
    const m = blk.match(/(\d+)\s+cells/) || blk.match(/Number of cells:\s+(\d+)/);
    cells = m ? +m[1] : null;
  }
  res.push({ id: c.id, what: c.what, got, expect: c.expect, cells, tail, ms });
  process.stderr.write(`${c.id}/${c.what}: ${got.join(',')} ${ms.join('/')}ms${cells != null ? ' cells=' + cells : ''}${tail ? '  ' + tail : ''}\n`);
}
writeFileSync(outp, JSON.stringify(res, null, 1));
process.exit(0);
