// POST /api/report : a signed-in reader reports a mistake in a chapter.
// Body: { page: "vol25.html", anchor: "xlscrc", kind: "typo|wrong|unclear|broken|other", quote?: "...", body: "..." }
import { requireUser, profileDone, json, fail, now } from '../../server/lib.js';
const KINDS = ['typo', 'wrong', 'unclear', 'broken', 'other'];
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  if (!profileDone(user)) return fail(403, 'Finish your profile first.');
  let b; try { b = await request.json(); } catch { return fail(400, 'Send JSON.'); }
  const page = String(b.page || ''), anchor = String(b.anchor || ''), kind = String(b.kind || ''), body = String(b.body || '').trim(), quote = b.quote ? String(b.quote).trim().slice(0, 300) : null;
  if (!/^[a-z0-9_-]{1,40}\.html$/.test(page)) return fail(400, 'Unknown page.');
  if (!/^[A-Za-z0-9_-]{1,60}$/.test(anchor)) return fail(400, 'Unknown chapter.');
  if (!KINDS.includes(kind)) return fail(400, 'Pick what kind of mistake it is.');
  if (body.length < 5) return fail(400, 'Say in a few words what is wrong.');
  if (body.length > 2000) return fail(400, 'Keep it under 2000 characters.');
  const day = now() - 86400;
  const n = (await env.DB.prepare('SELECT COUNT(*) AS n FROM reports WHERE user_id = ? AND created > ?').bind(user.id, day).first()).n;
  if (n >= 20) return fail(429, 'That is 20 reports today; thank you. Please send more tomorrow.');
  const r = await env.DB.prepare('INSERT INTO reports (user_id, page, anchor, kind, quote, body, created) VALUES (?, ?, ?, ?, ?, ?, ?)').bind(user.id, page, anchor, kind, quote, body, now()).run();
  return json({ ok: true, id: r.meta && r.meta.last_row_id });
}
