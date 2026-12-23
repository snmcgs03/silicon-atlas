// GET /api/me : who is signed in (or {user:null}).  DELETE /api/me : erase the account and everything stored with it.
import { currentUser, requireUser, json, setCookie } from '../../server/lib.js';
export async function onRequestGet({ request, env }) {
  const configured = { accounts: !!(env.DB && env.GITHUB_CLIENT_ID && env.GITHUB_CLIENT_SECRET), gds: !!(env.DB && env.GH_DISPATCH_TOKEN && env.RUNNER_SECRET) };
  const user = await currentUser(env, request).catch(() => null);
  return json({ user: user ? { id: user.id, login: user.login, name: user.name, avatar: user.avatar, public: !!user.public } : null, configured });
}
export async function onRequestDelete({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  const id = user.id;
  await env.DB.batch([
    env.DB.prepare('DELETE FROM job_files WHERE job_id IN (SELECT id FROM jobs WHERE user_id = ?)').bind(id),
    env.DB.prepare('DELETE FROM jobs WHERE user_id = ?').bind(id),
    env.DB.prepare('DELETE FROM progress WHERE user_id = ?').bind(id),
    env.DB.prepare('DELETE FROM sessions WHERE user_id = ?').bind(id),
    env.DB.prepare('DELETE FROM users WHERE id = ?').bind(id),
  ]);
  return json({ ok: true, erased: true }, 200, { 'set-cookie': setCookie('sa_sid', '', 0) });
}
