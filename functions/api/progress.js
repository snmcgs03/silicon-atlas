// GET /api/progress : the saved progress.  PUT /api/progress : replace it (the page merges first).
import { requireUser, json, fail, now } from '../../server/lib.js';
const MAX = 256 * 1024;
const KEYS = ['atlas.read', 'atlas.days', 'atlas.iv', 'atlas.mock', 'sa-lab', 'sa-lab-code'];
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  const row = await env.DB.prepare('SELECT data, updated FROM progress WHERE user_id = ?').bind(user.id).first();
  return json({ data: row ? JSON.parse(row.data) : {}, updated: row ? row.updated : null });
}
export async function onRequestPut({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  const text = await request.text();
  if (text.length > MAX) return fail(413, 'Progress is larger than 256 KB.');
  let data; try { data = JSON.parse(text); } catch (e) { return fail(400, 'Not JSON.'); }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return fail(400, 'Expected an object.');
  const clean = {}; for (const k of KEYS) if (data[k] !== undefined && data[k] !== null) clean[k] = data[k];
  const t = now();
  await env.DB.prepare('INSERT INTO progress (user_id, data, updated) VALUES (?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET data = excluded.data, updated = excluded.updated')
    .bind(user.id, JSON.stringify(clean), t).run();
  return json({ ok: true, updated: t });
}
