// GET  /api/admin/reports?status=open|fixed|declined|all : reported mistakes, newest first (owner only).
// POST /api/admin/reports { id, status } : mark one fixed, declined or open again.
import { requireUser, isAdmin, json, fail } from '../../../server/lib.js';
const STATUS = ['open', 'fixed', 'declined'];
const iso = (t) => (t ? new Date(t * 1000).toISOString().slice(0, 10) : '');
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  if (!isAdmin(env, user)) return fail(403, 'Only the site owner can see this.');
  const s = new URL(request.url).searchParams.get('status') || 'open';
  const where = STATUS.includes(s) ? 'WHERE r.status = ?' : 'WHERE ? = ?';
  const args = STATUS.includes(s) ? [s] : ['all', 'all'];
  const rows = (await env.DB.prepare(`SELECT r.id, r.page, r.anchor, r.kind, r.quote, r.body, r.status, r.created, u.name, u.email FROM reports r JOIN users u ON u.id = r.user_id ${where} ORDER BY r.created DESC LIMIT 1000`).bind(...args).all()).results || [];
  const counts = (await env.DB.prepare('SELECT status AS k, COUNT(*) AS n FROM reports GROUP BY status').all()).results || [];
  return json({ reports: rows.map((r) => ({ ...r, created: iso(r.created) })), counts });
}
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  if (!isAdmin(env, user)) return fail(403, 'Only the site owner can do this.');
  let b; try { b = await request.json(); } catch { return fail(400, 'Send JSON.'); }
  if (!Number.isInteger(b.id) || !STATUS.includes(b.status)) return fail(400, 'Send an id and a status.');
  const r = await env.DB.prepare('UPDATE reports SET status = ? WHERE id = ?').bind(b.status, b.id).run();
  return json({ ok: true, changed: (r.meta && r.meta.changes) || 0 });
}
