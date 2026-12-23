// The GitHub Actions runner talks to these two endpoints with Authorization: Bearer <RUNNER_SECRET>.
// GET  /api/gds/runner/<id> : the design to build (marks the job running).
// POST /api/gds/runner/<id> : multipart results: status, metrics (JSON), log (text) and files.
import { json, fail, now } from '../../../../server/lib.js';
import { runnerAuth, FILES, LIMITS } from '../../../../server/gds.js';
export async function onRequestGet({ request, env, params }) {
  if (!env.DB || !runnerAuth(env, request)) return fail(401, 'Runner not authorised.');
  const j = await env.DB.prepare('SELECT id, top, period, utilization, source, status FROM jobs WHERE id = ?').bind(params.id).first();
  if (!j) return fail(404, 'No such job.');
  if (j.status !== 'queued' && j.status !== 'running') return fail(409, `Job is ${j.status}.`);
  await env.DB.prepare("UPDATE jobs SET status = 'running', started = ? WHERE id = ?").bind(now(), j.id).run();
  return json({ id: j.id, top: j.top, period: j.period, utilization: j.utilization, source: j.source });
}
export async function onRequestPost({ request, env, params }) {
  if (!env.DB || !runnerAuth(env, request)) return fail(401, 'Runner not authorised.');
  const j = await env.DB.prepare('SELECT id, status FROM jobs WHERE id = ?').bind(params.id).first();
  if (!j) return fail(404, 'No such job.');
  if (j.status !== 'running' && j.status !== 'queued') return fail(409, `Job is ${j.status}.`);
  const form = await request.formData();
  const status = form.get('status') === 'done' ? 'done' : 'failed';
  let metrics = null; try { metrics = JSON.stringify(JSON.parse(String(form.get('metrics') || 'null'))).slice(0, 60000); } catch (e) { metrics = null; }
  const log = String(form.get('log') || '').slice(-20000);
  const stmts = [env.DB.prepare('UPDATE jobs SET status = ?, metrics = ?, log = ?, finished = ? WHERE id = ?').bind(status, metrics, log, now(), j.id)];
  const skipped = [];
  for (const [name, type] of Object.entries(FILES)) {
    const f = form.get(name);
    if (!f || typeof f === 'string') continue;
    const buf = await f.arrayBuffer();
    if (buf.byteLength > LIMITS.fileBytes) { skipped.push(name); continue; }
    stmts.push(env.DB.prepare('INSERT OR REPLACE INTO job_files (job_id, name, type, data) VALUES (?, ?, ?, ?)').bind(j.id, name, type, buf));
  }
  await env.DB.batch(stmts);
  return json({ ok: true, status, skipped });
}
