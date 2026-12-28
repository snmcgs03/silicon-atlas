// Every request passes here. When sign-in is configured (Google or GitHub client id + D1 database, and
// REQUIRE_SIGNIN is not "0"), the whole site needs a signed-in reader with a completed profile; the sign-in,
// welcome and privacy pages, the API (which checks its own access) and a few files those pages need stay open.
// Without that configuration the site is served exactly as before.
import { currentUser, gateOn, profileDone, setCookie } from '../server/lib.js';
const OPEN = [/^\/login(\.html)?$/, /^\/privacy(\.html)?$/, /^\/api\//, /^\/robots\.txt$/, /^\/404(\.html)?$/, /^\/assets\/brand\//, /^\/cert(\.html)?$/, /^\/favicon/];
const PROFILE = /^\/welcome(\.html)?$/;
const redirect = (to, extra) => { const h = new Headers({ location: to, 'cache-control': 'no-store' }); if (extra) h.append('set-cookie', extra); return new Response(null, { status: 302, headers: h }); };
export async function onRequest({ request, env, next }) {
  if (!gateOn(env)) return next();
  const url = new URL(request.url), path = url.pathname;
  if (OPEN.some((r) => r.test(path))) return next();
  const user = await currentUser(env, request).catch(() => null);
  const want = encodeURIComponent(path + url.search);
  if (!user) return redirect('/login?next=' + want);
  if (!profileDone(user) && !PROFILE.test(path)) return redirect('/welcome?next=' + want);
  // count one active day per reader (a cookie avoids a database write on every request)
  const day = new Date().toISOString().slice(0, 10);
  const seen = (request.headers.get('cookie') || '').includes('sa_day=' + day);
  if (!seen) await env.DB.batch([
    env.DB.prepare('INSERT OR IGNORE INTO activity (user_id, day) VALUES (?, ?)').bind(user.id, day),
    env.DB.prepare('UPDATE users SET seen = ? WHERE id = ?').bind(Math.floor(Date.now() / 1000), user.id),
  ]).catch(() => {});
  const res = await next();
  const out = new Response(res.body, res);
  out.headers.set('cache-control', 'private, no-cache');
  if (!seen) out.headers.append('set-cookie', setCookie('sa_day', day, 2 * 86400));
  return out;
}
