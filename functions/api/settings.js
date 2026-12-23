// POST /api/settings {public: true|false} : show or hide the public profile.
import { requireUser, json, fail } from '../../server/lib.js';
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  let b; try { b = await request.json(); } catch (e) { return fail(400, 'Not JSON.'); }
  if (typeof b.public !== 'boolean') return fail(400, 'Send {"public": true} or {"public": false}.');
  await env.DB.prepare('UPDATE users SET public = ? WHERE id = ?').bind(b.public ? 1 : 0, user.id).run();
  return json({ ok: true, public: b.public });
}
