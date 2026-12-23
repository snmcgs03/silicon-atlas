// GET /api/u/<login> : a public proof-of-skill profile, only if its owner switched it on. Counts only.
import { json, fail } from '../../../server/lib.js';
const count = (o) => (o && typeof o === 'object' ? Object.keys(o).length : 0);
export async function onRequestGet({ params, env }) {
  if (!env.DB) return fail(503, 'Profiles are not set up on this site yet.');
  const login = String(params.login || '').slice(0, 39);
  const u = await env.DB.prepare('SELECT id, login, name, avatar, public, created FROM users WHERE login = ? COLLATE NOCASE').bind(login).first();
  if (!u || !u.public) return fail(404, 'No public profile with that name.');
  const row = await env.DB.prepare('SELECT data, updated FROM progress WHERE user_id = ?').bind(u.id).first();
  const d = row ? JSON.parse(row.data) : {};
  const lab = d['sa-lab'] || {}, read = d['atlas.read'] || {}, iv = d['atlas.iv'] || {}, days = d['atlas.days'] || {};
  const jobs = await env.DB.prepare("SELECT COUNT(*) AS n FROM jobs WHERE user_id = ? AND status = 'done'").bind(u.id).first();
  return json({ login: u.login, name: u.name, avatar: u.avatar, since: u.created, updated: row ? row.updated : null,
    solved: Object.keys(lab).filter((k) => lab[k]), read: Object.keys(read), interviews: count(iv), activeDays: count(days), layouts: jobs ? jobs.n : 0 });
}
