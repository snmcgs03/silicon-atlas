// GET  /api/board : the opt-in leaderboard (signed-in readers only): problems proved, lessons read, current streak.
// POST /api/board { on: true | false } : join or leave it. Only readers who joined are listed.
import { requireUser, profileDone, json, fail, now } from '../../server/lib.js';
function streak(days) {       // consecutive days ending today or yesterday (UTC)
  const set = new Set(days); let d = new Date(); d.setUTCHours(0, 0, 0, 0);
  const iso = (x) => x.toISOString().slice(0, 10);
  if (!set.has(iso(d))) d = new Date(d.getTime() - 86400000);
  let n = 0; while (set.has(iso(d))) { n++; d = new Date(d.getTime() - 86400000); }
  return n;
}
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  const rows = (await env.DB.prepare(`SELECT u.id, u.name, u.designation,
      COALESCE((SELECT COUNT(*) FROM json_each(p.data, '$."sa-lab"')), 0) AS labs,
      COALESCE((SELECT COUNT(*) FROM json_each(p.data, '$."atlas.read"')), 0) AS lessons
    FROM board b JOIN users u ON u.id = b.user_id LEFT JOIN progress p ON p.user_id = u.id
    WHERE u.consent IS NOT NULL ORDER BY labs DESC, lessons DESC, b.joined ASC LIMIT 100`).all()).results || [];
  const since = new Date(Date.now() - 400 * 86400000).toISOString().slice(0, 10);
  const out = [];
  for (const r of rows) {
    const days = ((await env.DB.prepare('SELECT day FROM activity WHERE user_id = ? AND day >= ?').bind(r.id, since).all()).results || []).map((x) => x.day);
    out.push({ name: r.name, designation: r.designation, labs: r.labs, lessons: r.lessons, streak: streak(days), me: r.id === user.id });
  }
  const joined = !!(await env.DB.prepare('SELECT 1 AS x FROM board WHERE user_id = ?').bind(user.id).first());
  return json({ board: out, joined });
}
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  if (!profileDone(user)) return fail(403, 'Finish your profile first.');
  let b; try { b = await request.json(); } catch { return fail(400, 'Send JSON.'); }
  if (typeof b.on !== 'boolean') return fail(400, 'Send { "on": true } or { "on": false }.');
  if (b.on) await env.DB.prepare('INSERT OR IGNORE INTO board (user_id, joined) VALUES (?, ?)').bind(user.id, now()).run();
  else await env.DB.prepare('DELETE FROM board WHERE user_id = ?').bind(user.id).run();
  return json({ ok: true, joined: b.on });
}
