// GET /api/gds/jobs : my recent jobs.  POST /api/gds/jobs {top, verilog, period, utilization} : start one.
import { requireUser, json, fail, now, randomId, GH_API } from '../../../server/lib.js';
import { LIMITS, checkSource, expireStale } from '../../../server/gds.js';
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  await expireStale(env);
  const r = await env.DB.prepare('SELECT id, top, period, utilization, status, created, finished FROM jobs WHERE user_id = ? ORDER BY created DESC LIMIT 20').bind(user.id).all();
  const used = await env.DB.prepare('SELECT COUNT(*) AS n FROM jobs WHERE user_id = ? AND created > ?').bind(user.id, now() - 86400).first();
  return json({ jobs: r.results || [], left: Math.max(0, LIMITS.perDay - (used ? used.n : 0)), perDay: LIMITS.perDay });
}
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  if (!env.GH_DISPATCH_TOKEN || !env.RUNNER_SECRET) return fail(503, 'Layout jobs are not set up on this site yet.');
  let b; try { b = await request.json(); } catch (e) { return fail(400, 'Not JSON.'); }
  const top = String(b.top || '').trim(), src = String(b.verilog || ''), period = Number(b.period), util = Math.round(Number(b.utilization || 40));
  const bad = checkSource(top, src); if (bad) return fail(400, bad);
  if (!(period >= 2 && period <= 100)) return fail(400, 'Clock period must be between 2 and 100 ns (SKY130).');
  if (!(util >= 10 && util <= 70)) return fail(400, 'Core utilisation must be between 10 and 70 %.');
  await expireStale(env);
  const t = now();
  const mine = await env.DB.prepare("SELECT COUNT(*) AS n, SUM(status IN ('queued','running')) AS active FROM jobs WHERE user_id = ? AND created > ?").bind(user.id, t - 86400).first();
  if (mine && mine.active > 0) return fail(429, 'You already have a layout job running; wait for it to finish.');
  if (mine && mine.n >= LIMITS.perDay) return fail(429, `Daily limit reached (${LIMITS.perDay} layout jobs per day). Try again tomorrow.`);
  const all = await env.DB.prepare("SELECT COUNT(*) AS n FROM jobs WHERE status IN ('queued','running')").first();
  if (all && all.n >= LIMITS.globalActive) return fail(429, 'The layout queue is full right now; try again in a few minutes.');
  const id = randomId(12);
  await env.DB.prepare("INSERT INTO jobs (id, user_id, top, period, utilization, source, status, created) VALUES (?, ?, ?, ?, ?, ?, 'queued', ?)")
    .bind(id, user.id, top, period, util, src, t).run();
  const repo = env.GDS_REPO || 'snmcgs03/silicon-atlas';
  const r = await fetch(`${GH_API(env)}/repos/${repo}/actions/workflows/gds.yml/dispatches`, {
    method: 'POST', headers: { authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, accept: 'application/vnd.github+json', 'user-agent': 'silicon-atlas', 'content-type': 'application/json' },
    body: JSON.stringify({ ref: env.GDS_REF || 'main', inputs: { job: id, api: new URL(request.url).origin } }),
  }).catch((e) => ({ ok: false, status: 0, text: async () => String(e) }));
  if (!r.ok) {
    const why = (await r.text()).slice(0, 300);
    await env.DB.prepare("UPDATE jobs SET status = 'failed', log = ?, finished = ? WHERE id = ?").bind(`Could not start the runner (GitHub said ${r.status}): ${why}`, now(), id).run();
    return fail(502, 'Could not start the layout runner. The site owner has been told in the job log.');
  }
  return json({ id, status: 'queued' }, 201);
}
