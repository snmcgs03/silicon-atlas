// GET  /api/cert            : this reader's certificates.
// POST /api/cert { route }  : issue (or return) the certificate for a route, when at least 80% of the route's
//                             lessons are read and 80% of its problems proved, according to the synced progress.
import { requireUser, profileDone, json, fail, now, randomId } from '../../../server/lib.js';
import { ROUTES } from '../../../server/routes_data.js';
const NEED = 0.8;
function score(route, data) {
  const read = (data && data['atlas.read']) || {}, lab = (data && data['sa-lab']) || {};
  const lessons = route.lessons.filter((k) => read[k]).length, labs = route.labs.filter((k) => lab[k]).length;
  return { lessons, lessonsTotal: route.lessons.length, labs, labsTotal: route.labs.length,
    ok: lessons >= Math.ceil(NEED * route.lessons.length) && labs >= Math.ceil(NEED * route.labs.length) };
}
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  const rows = (await env.DB.prepare('SELECT id, route, issued FROM certs WHERE user_id = ? ORDER BY issued').bind(user.id).all()).results || [];
  return json({ certs: rows.map((r) => ({ ...r, routeName: (ROUTES[r.route] || {}).name || r.route, issued: new Date(r.issued * 1000).toISOString().slice(0, 10) })) });
}
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  if (!profileDone(user)) return fail(403, 'Finish your profile first.');
  let b; try { b = await request.json(); } catch { return fail(400, 'Send JSON.'); }
  const route = ROUTES[String(b.route || '')];
  if (!route) return fail(400, 'Unknown route.');
  const have = await env.DB.prepare('SELECT id FROM certs WHERE user_id = ? AND route = ?').bind(user.id, b.route).first();
  if (have) return json({ ok: true, id: have.id, url: '/cert?id=' + have.id });
  const row = await env.DB.prepare('SELECT data FROM progress WHERE user_id = ?').bind(user.id).first();
  const s = score(route, row ? JSON.parse(row.data) : {});
  if (!s.ok) return json({ ok: false, ...s, need: NEED, error: 'Not yet: read at least 80% of the lessons and prove at least 80% of the problems on this route.' }, 400);
  const id = randomId(9);
  await env.DB.prepare('INSERT INTO certs (id, user_id, route, name, lessons, labs, issued) VALUES (?, ?, ?, ?, ?, ?, ?)').bind(id, user.id, b.route, user.name, s.lessons, s.labs, now()).run();
  return json({ ok: true, id, url: '/cert?id=' + id, ...s });
}
