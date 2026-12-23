// Shared helpers for the Silicon Atlas API (Cloudflare Pages Functions + D1).
export const json = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...headers } });
export const fail = (status, error) => json({ error }, status);
export const now = () => Math.floor(Date.now() / 1000);
const b64url = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
export const randomId = (n = 32) => b64url(crypto.getRandomValues(new Uint8Array(n)));
export async function sha256(text) {
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, '0')).join('');
}
export function cookies(request) {
  const out = {};
  for (const part of (request.headers.get('cookie') || '').split(';')) { const i = part.indexOf('='); if (i > 0) out[part.slice(0, i).trim()] = part.slice(i + 1).trim(); }
  return out;
}
export const setCookie = (name, value, maxAge) => `${name}=${value}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`;
export const SESSION_DAYS = 30;
export async function currentUser(env, request) {
  if (!env.DB) return null;
  const sid = cookies(request).sa_sid;
  if (!sid || sid.length > 100) return null;
  const row = await env.DB.prepare('SELECT u.id, u.login, u.name, u.avatar, u.public FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.hash = ? AND s.expires > ?')
    .bind(await sha256(sid), now()).first();
  return row || null;
}
// state-changing requests: same-origin only (CSRF), plus a custom header a cross-site form cannot set
export function sameOrigin(request) {
  const origin = request.headers.get('origin'), url = new URL(request.url);
  if (request.headers.get('x-atlas') !== '1') return false;
  return !origin || origin === url.origin;
}
export async function requireUser(env, request, write = false) {
  if (!env.DB) return { error: fail(503, 'Accounts are not set up on this site yet (no D1 database bound as DB).') };
  if (write && !sameOrigin(request)) return { error: fail(403, 'Cross-site request refused.') };
  const user = await currentUser(env, request);
  if (!user) return { error: fail(401, 'Sign in first.') };
  return { user };
}
export const GH_WEB = (env) => env.GH_WEB_BASE || 'https://github.com';
export const GH_API = (env) => env.GH_API_BASE || 'https://api.github.com';
export const safeNext = (n) => (typeof n === 'string' && /^\/(?!\/)[\w\-./?=&#%]*$/.test(n) ? n : '/me.html');
