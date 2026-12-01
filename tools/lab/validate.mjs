// Run the Silicon Lab grading jobs with the same WebAssembly Yosys the browser uses.
// usage: node tools/lab/validate.mjs <jobs.json> <results.json>
import { readFileSync, writeFileSync } from 'node:fs';
const { runYosys } = await import(process.env.YOWASP || '@yowasp/yosys');
const dec = new TextDecoder();
const strip = (s) => s.replace(/\x1b\[[0-9;]*m/g, '');

export function verdict(log) {
  if (/SAT (proof|temporal induction proof) finished - no model found: SUCCESS/.test(log) ||
      /SAT proof finished - no model found/.test(log)) return 'pass';
  if (/model found: FAIL|proof did fail/.test(log)) return 'fail';
  return 'error';
}
async function run(files, script) {
  let log = '';
  const io = { stdout: (b) => { if (b) log += dec.decode(b); }, stderr: (b) => { if (b) log += dec.decode(b); } };
  try { await runYosys(['-s', 'run.ys'], { ...files, 'run.ys': script }, io); } catch (e) { log += `\n[exit ${e.code ?? e}]`; }
  return strip(log);
}
const [, , inp, outp] = process.argv;
const set = JSON.parse(readFileSync(inp, 'utf8'));
const res = [];
for (const c of set) {
  const user = { [c.file]: Buffer.from(c.src, 'base64').toString() };
  const got = [];
  let tail = '';
  for (const j of c.jobs) {
    const files = { ...user };
    for (const [k, v] of Object.entries(j.files)) files[k] = Buffer.from(v, 'base64').toString();
    const t0 = Date.now(); const log = await run(files, j.script); process.stderr.write(`  [${c.id} ${j.label}: ${Date.now() - t0} ms]\n`);
    const v = verdict(log); got.push(v);
    if (v === 'error') tail = log.split('\n').filter((l) => /ERROR|Warning|error/.test(l)).slice(-4).join(' | ');
  }
  let cells = null;
  if (c.stat) {
    const log = await run(user, c.stat);
    const blk = log.slice(log.lastIndexOf('==='));
    const m = blk.match(/(\d+)\s+cells/) || blk.match(/Number of cells:\s+(\d+)/);
    cells = m ? +m[1] : null;
  }
  res.push({ id: c.id, what: c.what, got, expect: c.expect, cells, tail });
  process.stderr.write(`${c.id}/${c.what}: ${got.join(',')}${cells != null ? ' cells=' + cells : ''}${tail ? '  ' + tail : ''}\n`);
}
writeFileSync(outp, JSON.stringify(res, null, 1));
