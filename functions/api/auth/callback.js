// GET /api/auth/callback : GitHub sends the user back here. The access token is used once to read
// the public profile (id, name, avatar) and then thrown away; it is never stored.
import { cookies, setCookie, fail, GH_WEB, GH_API, safeNext, upsertUser, startSession, profileDone } from '../../../server/lib.js';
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
  const userId = await upsertUser(env, 'github', gh.id, { name: gh.name || gh.login, avatar: gh.avatar_url });
  const h = new Headers({ 'cache-control': 'no-store' });
  h.append('set-cookie', await startSession(env, userId));
  h.append('set-cookie', setCookie('sa_state', '', 0));
  h.append('set-cookie', setCookie('sa_next', '', 0));
  const row = await env.DB.prepare('SELECT name, consent FROM users WHERE id = ?').bind(userId).first();
  const next = safeNext(decodeURIComponent(c.sa_next || ''));
  h.set('location', profileDone(row) ? next : '/welcome?next=' + encodeURIComponent(next));
  return new Response(null, { status: 302, headers: h });
}
