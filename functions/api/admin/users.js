// GET /api/admin/users        : the reader list as JSON (newest first, up to 5000) for the owner.
// GET /api/admin/users?csv=1  : the same as a CSV download.
import { requireUser, isAdmin, json, fail } from '../../../server/lib.js';
const iso = (t) => (t ? new Date(t * 1000).toISOString().slice(0, 10) : '');
const cell = (v) => { const s = v === null || v === undefined ? '' : String(v); return /[",\n\r]/.test(s) || /^[=+\-@]/.test(s) ? '"' + s.replace(/^([=+\-@])/, "'$1").replace(/"/g, '""') + '"' : s; };
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  if (!isAdmin(env, user)) return fail(403, 'Only the site owner can see this.');
  const rows = (await env.DB.prepare('SELECT u.id, u.name, u.email, u.designation, u.provider, u.created, u.seen, (SELECT COUNT(*) FROM activity a WHERE a.user_id = u.id) AS days FROM users u WHERE u.consent IS NOT NULL ORDER BY u.created DESC LIMIT 5000').all()).results || [];
  if (new URL(request.url).searchParams.get('csv')) {
    const lines = ['name,email,designation,signed_in_with,joined,last_seen,active_days'].concat(rows.map((r) => [r.name, r.email, r.designation, r.provider, iso(r.created), iso(r.seen), r.days].map(cell).join(',')));
    return new Response(lines.join('\r\n') + '\r\n', { headers: { 'content-type': 'text/csv; charset=utf-8', 'content-disposition': 'attachment; filename="silicon-atlas-readers.csv"', 'cache-control': 'no-store' } });
  }
  return json({ readers: rows.map((r) => ({ ...r, created: iso(r.created), seen: iso(r.seen) })) });
}
