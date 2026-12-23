// RTL-to-layout jobs: the browser submits, a GitHub Actions run (.github/workflows/gds.yml) does the work
// with OpenROAD on SKY130 and posts the results back. Limits keep the free runners free for everyone.
export const LIMITS = { sourceBytes: 24 * 1024, perDay: 5, globalActive: 12, timeoutMin: 40, fileBytes: 1900 * 1024 };
export const FILES = { 'layout.png': 'image/png', 'final.gds.gz': 'application/gzip', 'final.def.gz': 'application/gzip',
  'netlist.v': 'text/plain', 'timing.rpt': 'text/plain', 'area.rpt': 'text/plain', 'power.rpt': 'text/plain', 'drc.rpt': 'text/plain', 'flow.log': 'text/plain' };
export function checkSource(top, src) {
  if (!/^[A-Za-z_][A-Za-z0-9_]{0,40}$/.test(top || '')) return 'Top module name: letters, digits and _ only.';
  if (typeof src !== 'string' || !src.trim()) return 'The design is empty.';
  if (new TextEncoder().encode(src).length > LIMITS.sourceBytes) return 'The design is larger than 24 KB; layout jobs are for small blocks.';
  if (!new RegExp(`\\bmodule\\s+${top}\\b`).test(src)) return `No module named ${top} in the design.`;
  if (/`include|\$readmem|\$fopen|\$fread|\$system/.test(src)) return 'Includes and file or system tasks are not allowed in layout jobs.';
  return null;
}
export function sameSecret(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length || !b) return false;
  let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0;
}
export const runnerAuth = (env, request) => sameSecret((request.headers.get('authorization') || '').replace(/^Bearer\s+/i, ''), env.RUNNER_SECRET || '');
export async function expireStale(env) {
  const t = Math.floor(Date.now() / 1000) - LIMITS.timeoutMin * 60;
  await env.DB.prepare("UPDATE jobs SET status = 'failed', log = COALESCE(log, '') || 'Timed out: no result from the runner within 40 minutes.', finished = ? WHERE status IN ('queued','running') AND created < ?")
    .bind(Math.floor(Date.now() / 1000), t).run();
}
