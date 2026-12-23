// GET /api/auth/callback : GitHub sends the user back here. The access token is used once to read
// the public profile (id, login, name, avatar) and then thrown away; it is never stored.
import { cookies, randomId, sha256, setCookie, now, fail, GH_WEB, GH_API, SESSION_DAYS, safeNext } from '../../../server/lib.js';
export async function onRequestGet({ request, env }) {
  if (!env.DB || !env.GITHUB_CLIENT_ID || !env.GITHUB_CLIENT_SECRET) return fail(503, 'Sign-in is not set up on this site yet.');
  const url = new URL(request.url), c = cookies(request);
  const code = url.searchParams.get('code'), state = url.searchParams.get('state');
  if (!code || !state || state !== c.sa_state) return fail(400, 'Sign-in expired or was started elsewhere. Try again.');
  const tok = await fetch(new URL('/login/oauth/access_token', GH_WEB(env)), {
    method: 'POST', headers: { accept: 'application/json', 'content-type': 'application/json' },
    body: JSON.stringify({ client_id: env.GITHUB_CLIENT_ID, client_secret: env.GITHUB_CLIENT_SECRET, code, redirect_uri: `${url.origin}/api/auth/callback` }),
  }).then((r) => r.json()).catch(() => ({}));
  if (!tok.access_token) return fail(400, 'GitHub did not confirm the sign-in.');
  const gh = await fetch(new URL('/user', GH_API(env)), { headers: { authorization: `Bearer ${tok.access_token}`, accept: 'application/vnd.github+json', 'user-agent': 'silicon-atlas' } })
    .then((r) => r.json()).catch(() => ({}));
  if (!gh.id || !gh.login) return fail(400, 'Could not read the GitHub profile.');
  const t = now();
  await env.DB.prepare('INSERT INTO users (id, login, name, avatar, created, seen) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET login = excluded.login, name = excluded.name, avatar = excluded.avatar, seen = excluded.seen')
    .bind(gh.id, String(gh.login).slice(0, 39), gh.name ? String(gh.name).slice(0, 80) : null, gh.avatar_url ? String(gh.avatar_url).slice(0, 300) : null, t, t).run();
  const sid = randomId(32);
  await env.DB.prepare('DELETE FROM sessions WHERE user_id = ? AND expires < ?').bind(gh.id, t).run();
  await env.DB.prepare('INSERT INTO sessions (hash, user_id, expires) VALUES (?, ?, ?)').bind(await sha256(sid), gh.id, t + SESSION_DAYS * 86400).run();
  const h = new Headers({ location: safeNext(decodeURIComponent(c.sa_next || '')), 'cache-control': 'no-store' });
  h.append('set-cookie', setCookie('sa_sid', sid, SESSION_DAYS * 86400));
  h.append('set-cookie', setCookie('sa_state', '', 0));
  h.append('set-cookie', setCookie('sa_next', '', 0));
  return new Response(null, { status: 302, headers: h });
}
