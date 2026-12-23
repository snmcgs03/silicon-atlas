// POST /api/auth/logout : end this session.
import { cookies, sha256, setCookie, json, sameOrigin, fail } from '../../../server/lib.js';
export async function onRequestPost({ request, env }) {
  if (!sameOrigin(request)) return fail(403, 'Cross-site request refused.');
  const sid = cookies(request).sa_sid;
  if (sid && env.DB) await env.DB.prepare('DELETE FROM sessions WHERE hash = ?').bind(await sha256(sid)).run();
  return json({ ok: true }, 200, { 'set-cookie': setCookie('sa_sid', '', 0) });
}
