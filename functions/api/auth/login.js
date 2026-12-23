// GET /api/auth/login?next=/me.html : start "Sign in with GitHub". Asks for no scopes: public profile only.
import { randomId, setCookie, fail, GH_WEB, safeNext } from '../../../server/lib.js';
export async function onRequestGet({ request, env }) {
  if (!env.GITHUB_CLIENT_ID) return fail(503, 'Sign-in is not set up on this site yet (GITHUB_CLIENT_ID missing).');
  const url = new URL(request.url), state = randomId(24), next = safeNext(url.searchParams.get('next'));
  const go = new URL('/login/oauth/authorize', GH_WEB(env));
  go.searchParams.set('client_id', env.GITHUB_CLIENT_ID);
  go.searchParams.set('redirect_uri', `${url.origin}/api/auth/callback`);
  go.searchParams.set('state', state);
  go.searchParams.set('allow_signup', 'true');
  const h = new Headers({ location: go.toString(), 'cache-control': 'no-store' });
  h.append('set-cookie', setCookie('sa_state', state, 600));
  h.append('set-cookie', setCookie('sa_next', encodeURIComponent(next), 600));
  return new Response(null, { status: 302, headers: h });
}
