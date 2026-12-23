// A fake Google (OAuth authorize + token) and GitHub (workflow dispatch) for tools/api/test_api.mjs.
import http from 'http';
const log = []; let next = { nonce: '', email: 'user@example.com', name: 'Test Reader', aud: 'gid', verified: true, sub: '111' };
const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
http.createServer(async (req, res) => {
  let body = ''; for await (const c of req) body += c;
  log.push(req.method + ' ' + req.url + ' ' + body.slice(0, 300));
  res.setHeader('content-type', 'application/json');
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/_set') { next = { ...next, ...JSON.parse(body) }; return res.end('{}'); }
  if (u.pathname === '/token') {
    const f = new URLSearchParams(body);
    if (f.get('client_secret') !== 'gsecret' || !f.get('code_verifier') || f.get('grant_type') !== 'authorization_code') { res.statusCode = 400; return res.end('{"error":"invalid_grant"}'); }
    const claims = { iss: 'https://accounts.google.com', aud: next.aud, sub: next.sub, email: next.email, email_verified: next.verified, name: next.name, picture: 'https://lh3.googleusercontent.com/a/x', nonce: next.nonce, exp: Math.floor(Date.now() / 1000) + 600 };
    return res.end(JSON.stringify({ access_token: 'ya29.test', id_token: b64({ alg: 'RS256' }) + '.' + b64(claims) + '.sig' }));
  }
  if (req.url.includes('/dispatches')) { res.statusCode = 204; return res.end(); }
  if (u.pathname === '/_log') return res.end(JSON.stringify(log));
  res.statusCode = 404; res.end('{}');
}).listen(8790);
