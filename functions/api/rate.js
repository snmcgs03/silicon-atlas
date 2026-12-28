// GET  /api/rate?page=vol28.html : this reader's ratings on one page, { anchor: 1 | -1 }.
// POST /api/rate { page, anchor, value: 1 | -1 | 0 } : "Was this chapter clear?" (0 removes the rating).
import { requireUser, profileDone, json, fail, now } from '../../server/lib.js';
const PAGE = /^[a-z0-9_-]{1,40}\.html$/, ANCHOR = /^[A-Za-z0-9_-]{1,60}$/;
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  const page = new URL(request.url).searchParams.get('page') || '';
  if (!PAGE.test(page)) return fail(400, 'Unknown page.');
  const rows = (await env.DB.prepare('SELECT anchor, value FROM ratings WHERE user_id = ? AND page = ?').bind(user.id, page).all()).results || [];
  return json({ ratings: Object.fromEntries(rows.map((r) => [r.anchor, r.value])) });
}
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  if (!profileDone(user)) return fail(403, 'Finish your profile first.');
  let b; try { b = await request.json(); } catch { return fail(400, 'Send JSON.'); }
  const page = String(b.page || ''), anchor = String(b.anchor || ''), value = b.value;
  if (!PAGE.test(page) || !ANCHOR.test(anchor)) return fail(400, 'Unknown chapter.');
  if (![1, -1, 0].includes(value)) return fail(400, 'value must be 1, -1 or 0.');
  if (value === 0) await env.DB.prepare('DELETE FROM ratings WHERE user_id = ? AND page = ? AND anchor = ?').bind(user.id, page, anchor).run();
  else await env.DB.prepare('INSERT INTO ratings (user_id, page, anchor, value, updated) VALUES (?, ?, ?, ?, ?) ON CONFLICT(user_id, page, anchor) DO UPDATE SET value = excluded.value, updated = excluded.updated')
    .bind(user.id, page, anchor, value, now()).run();
  return json({ ok: true });
}
