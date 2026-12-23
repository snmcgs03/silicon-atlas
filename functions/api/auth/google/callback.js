// GET /api/auth/google/callback : Google sends the reader back here. The code is exchanged directly with
// Google's token endpoint over TLS (with the client secret and the PKCE verifier); the ID token's claims are
// checked (issuer, audience, expiry, nonce, verified e-mail). Tokens are used once and never stored.
import { cookies, setCookie, now, fail, safeNext, GOOGLE_TOKEN, upsertUser, startSession, profileDone, currentUser } from '../../../../server/lib.js';
function claims(jwt) {
  const p = String(jwt || '').split('.')[1]; if (!p) return null;
  try { return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(p.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((p.length + 3) % 4)), (c) => c.charCodeAt(0)))); } catch (e) { return null; }
}
export async function onRequestGet({ request, env }) {
  if (!env.DB || !env.GOOGLE_CLIENT_ID || !env.GOOGLE_CLIENT_SECRET) return fail(503, 'Google sign-in is not set up on this site yet.');
  const url = new URL(request.url), c = cookies(request);
  const code = url.searchParams.get('code'), state = url.searchParams.get('state');
  if (url.searchParams.get('error')) return fail(400, 'Google sign-in was cancelled.');
  if (!code || !state || state !== c.sa_state || !c.sa_pkce) return fail(400, 'Sign-in expired or was started elsewhere. Try again.');
  const tok = await fetch(GOOGLE_TOKEN(env), { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ code, client_id: env.GOOGLE_CLIENT_ID, client_secret: env.GOOGLE_CLIENT_SECRET, redirect_uri: `${url.origin}/api/auth/google/callback`, grant_type: 'authorization_code', code_verifier: c.sa_pkce }) })
    .then((r) => r.json()).catch(() => ({}));
  const id = claims(tok.id_token);
  const okIss = id && (id.iss === 'https://accounts.google.com' || id.iss === 'accounts.google.com');
  if (!id || !okIss || id.aud !== env.GOOGLE_CLIENT_ID || !(id.exp > now()) || id.nonce !== c.sa_nonce || !id.sub) return fail(400, 'Google did not confirm the sign-in.');
  if (!id.email || id.email_verified !== true) return fail(400, 'Your Google account has no verified e-mail address.');
  const userId = await upsertUser(env, 'google', id.sub, { email: String(id.email).slice(0, 254), name: id.name, avatar: id.picture });
  const h = new Headers({ 'cache-control': 'no-store' });
  h.append('set-cookie', await startSession(env, userId));
  for (const k of ['sa_state', 'sa_nonce', 'sa_pkce', 'sa_next']) h.append('set-cookie', setCookie(k, '', 0));
  const row = await env.DB.prepare('SELECT name, consent FROM users WHERE id = ?').bind(userId).first();
  const next = safeNext(decodeURIComponent(c.sa_next || ''));
  h.set('location', profileDone(row) ? next : '/welcome?next=' + encodeURIComponent(next));
  return new Response(null, { status: 302, headers: h });
}
