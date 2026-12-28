// GET /api/me : who is signed in (or {user:null}) and what is configured.
// DELETE /api/me : erase the account and everything stored with it.
import { currentUser, requireUser, json, setCookie, profileDone, isAdmin, gateOn } from '../../server/lib.js';
export async function onRequestGet({ request, env }) {
  const configured = { google: !!(env.DB && env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET), github: !!(env.DB && env.GITHUB_CLIENT_ID && env.GITHUB_CLIENT_SECRET),
    gds: !!(env.DB && env.GH_DISPATCH_TOKEN && env.RUNNER_SECRET), required: gateOn(env) };
  configured.accounts = configured.google || configured.github;
  const u = await currentUser(env, request).catch(() => null);
  return json({ user: u ? { id: u.id, provider: u.provider, email: u.email, name: u.name, avatar: u.avatar, designation: u.designation,
    profileDone: profileDone(u), admin: isAdmin(env, u) } : null, configured });
}
export async function onRequestDelete({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  const id = user.id;
  // tables added in later releases: a database set up before them may not have them yet
  for (const t of ['reports', 'ratings', 'board', 'certs']) await env.DB.prepare(`DELETE FROM ${t} WHERE user_id = ?`).bind(id).run().catch(() => {});
  await env.DB.batch([
    env.DB.prepare('DELETE FROM job_files WHERE job_id IN (SELECT id FROM jobs WHERE user_id = ?)').bind(id),
    env.DB.prepare('DELETE FROM jobs WHERE user_id = ?').bind(id),
    env.DB.prepare('DELETE FROM progress WHERE user_id = ?').bind(id),
    env.DB.prepare('DELETE FROM activity WHERE user_id = ?').bind(id),
    env.DB.prepare('DELETE FROM sessions WHERE user_id = ?').bind(id),
    env.DB.prepare('DELETE FROM users WHERE id = ?').bind(id),
  ]);
  return json({ ok: true, erased: true }, 200, { 'set-cookie': setCookie('sa_sid', '', 0) });
}
