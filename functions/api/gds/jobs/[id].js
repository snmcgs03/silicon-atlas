// GET /api/gds/jobs/<id> : status, metrics, log and the list of result files (owner only).
import { requireUser, json, fail } from '../../../../server/lib.js';
import { expireStale } from '../../../../server/gds.js';
export async function onRequestGet({ request, env, params }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  await expireStale(env);
  const j = await env.DB.prepare('SELECT id, top, period, utilization, status, created, started, finished, metrics, log FROM jobs WHERE id = ? AND user_id = ?').bind(params.id, user.id).first();
  if (!j) return fail(404, 'No such job.');
  const f = await env.DB.prepare('SELECT name, type, length(data) AS size FROM job_files WHERE job_id = ?').bind(j.id).all();
  return json({ ...j, metrics: j.metrics ? JSON.parse(j.metrics) : null, files: f.results || [] });
}
