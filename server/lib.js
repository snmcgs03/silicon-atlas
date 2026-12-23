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
  const row = await env.DB.prepare('SELECT u.id, u.provider, u.email, u.name, u.avatar, u.designation, u.consent FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.hash = ? AND s.expires > ?')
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
export const safeNext = (n) => (typeof n === 'string' && /^\/(?!\/)[\w\-./?=&#%]*$/.test(n) && !n.startsWith('/api/') ? n : '/');
// the profile a reader must complete before using the site
export const profileDone = (u) => !!(u && u.consent && u.name);
export const isAdmin = (env, u) => !!(u && u.email && (env.ADMIN_EMAILS || '').toLowerCase().split(',').map((x) => x.trim()).filter(Boolean).includes(String(u.email).toLowerCase()));
// sign-in is compulsory when Google sign-in and the database are configured (REQUIRE_SIGNIN=0 switches it off)
export const gateOn = (env) => !!(env.DB && (env.GOOGLE_CLIENT_ID || env.GITHUB_CLIENT_ID) && env.REQUIRE_SIGNIN !== '0');
export const GOOGLE_AUTH = (env) => env.GOOGLE_AUTH_URL || 'https://accounts.google.com/o/oauth2/v2/auth';
export const GOOGLE_TOKEN = (env) => env.GOOGLE_TOKEN_URL || 'https://oauth2.googleapis.com/token';
// one session for a user id, as a Set-Cookie value
export async function startSession(env, userId) {
  const sid = randomId(32), t = now();
  await env.DB.prepare('DELETE FROM sessions WHERE user_id = ? AND expires < ?').bind(userId, t).run();
  await env.DB.prepare('INSERT INTO sessions (hash, user_id, expires) VALUES (?, ?, ?)').bind(await sha256(sid), userId, t + SESSION_DAYS * 86400).run();
  return setCookie('sa_sid', sid, SESSION_DAYS * 86400);
}
// insert or update a reader by provider id; returns the row id
export async function upsertUser(env, provider, sub, fields) {
  const t = now();
  await env.DB.prepare('INSERT INTO users (provider, sub, email, name, avatar, created, seen) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(provider, sub) DO UPDATE SET email = excluded.email, avatar = excluded.avatar, seen = excluded.seen, name = COALESCE(users.name, excluded.name)')
    .bind(provider, String(sub), fields.email || null, fields.name ? String(fields.name).slice(0, 80) : null, fields.avatar ? String(fields.avatar).slice(0, 300) : null, t, t).run();
  const row = await env.DB.prepare('SELECT id FROM users WHERE provider = ? AND sub = ?').bind(provider, String(sub)).first();
  return row.id;
}
