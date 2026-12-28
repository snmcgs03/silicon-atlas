// GET /api/cert/<id> : public verification of a certificate (anyone with the link; no sign-in needed).
import { json, fail } from '../../../server/lib.js';
import { ROUTES } from '../../../server/routes_data.js';
export async function onRequestGet({ params, env }) {
  if (!env.DB) return fail(503, 'Not available.');
  const id = String(params.id || '');
  if (!/^[A-Za-z0-9_-]{6,20}$/.test(id)) return fail(404, 'No such certificate.');
  const c = await env.DB.prepare('SELECT id, route, name, lessons, labs, issued FROM certs WHERE id = ?').bind(id).first();
  if (!c) return fail(404, 'No such certificate.');
  const r = ROUTES[c.route] || { name: c.route, lessons: [], labs: [] };
  return json({ id: c.id, name: c.name, route: c.route, routeName: r.name, lessons: c.lessons, lessonsTotal: r.lessons.length, labs: c.labs, labsTotal: r.labs.length,
    issued: new Date(c.issued * 1000).toISOString().slice(0, 10) }, 200, { 'cache-control': 'public, max-age=300' });
}
