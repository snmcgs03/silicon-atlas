// GET /api/auth/google/login?next=/vol1.html : start "Sign in with Google" (OpenID Connect, code flow with PKCE).
// Asks only for openid, email and profile.
import { randomId, setCookie, fail, safeNext, GOOGLE_AUTH } from '../../../../server/lib.js';
const b64url = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
export async function onRequestGet({ request, env }) {
  if (!env.GOOGLE_CLIENT_ID) return fail(503, 'Google sign-in is not set up on this site yet (GOOGLE_CLIENT_ID missing).');
  const url = new URL(request.url), state = randomId(24), nonce = randomId(24), verifier = randomId(48);
  const challenge = b64url(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier)));
  const go = new URL(GOOGLE_AUTH(env));
  for (const [k, v] of Object.entries({ client_id: env.GOOGLE_CLIENT_ID, redirect_uri: `${url.origin}/api/auth/google/callback`, response_type: 'code',
    scope: 'openid email profile', state, nonce, code_challenge: challenge, code_challenge_method: 'S256', prompt: 'select_account' })) go.searchParams.set(k, v);
  const h = new Headers({ location: go.toString(), 'cache-control': 'no-store' });
  h.append('set-cookie', setCookie('sa_state', state, 600));
  h.append('set-cookie', setCookie('sa_nonce', nonce, 600));
  h.append('set-cookie', setCookie('sa_pkce', verifier, 600));
  h.append('set-cookie', setCookie('sa_next', encodeURIComponent(safeNext(url.searchParams.get('next'))), 600));
  return new Response(null, { status: 302, headers: h });
}
