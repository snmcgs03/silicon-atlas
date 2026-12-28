// End-to-end test of the Silicon Atlas back end: compulsory Google sign-in, one-screen profile, progress,
// owner dashboard, layout jobs and account deletion. Runs against `wrangler pages dev` and tools/api/mock.mjs.
import { ROUTES } from './server/routes_data.js';
const B = 'http://127.0.0.1:8788', M = 'http://127.0.0.1:8790';
let jar = {}; let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; console.log('FAIL', m); } };
const ck = () => Object.entries(jar).map(([k, v]) => `${k}=${v}`).join('; ');
async function req(path, opt = {}) {
  const h = { cookie: ck(), ...(opt.headers || {}) };
  const r = await fetch(B + path, { redirect: 'manual', ...opt, headers: h });
  for (const c of r.headers.getSetCookie()) { const [kv] = c.split(';'); const i = kv.indexOf('='); const k = kv.slice(0, i), v = kv.slice(i + 1); if (/Max-Age=0/.test(c)) delete jar[k]; else jar[k] = v; }
  return r;
}
const W = { 'x-atlas': '1', 'content-type': 'application/json', origin: B };
const setMock = (o) => fetch(M + '/_set', { method: 'POST', body: JSON.stringify(o) });
async function signIn(next, who) {
  let r = await req('/api/auth/google/login?next=' + encodeURIComponent(next));
  const loc = new URL(r.headers.get('location'));
  await setMock({ nonce: loc.searchParams.get('nonce'), ...who });
  return [loc, await req(`/api/auth/google/callback?code=c1&state=${loc.searchParams.get('state')}`)];
}

// the gate
let r = await req('/vol1.html'); ok(r.status === 302 && r.headers.get('location') === '/login?next=%2Fvol1.html', 'anonymous reader sent to sign-in');
r = await req('/'); ok(r.status === 302 && r.headers.get('location').startsWith('/login'), 'home page gated');
r = await req('/login.html'); ok(r.status === 200 || r.status === 308, 'sign-in page open');
r = await req('/privacy'); ok(r.status === 200 || r.status === 308, 'privacy page open');
r = await req('/api/health'); const health = await r.json(); ok(health.schema && health.googleLogin && health.signInRequired && health.ownerSet, 'health shows configuration');

// Google sign-in
r = await req('/api/auth/google/login?next=%2Fvol1.html'); const loc = new URL(r.headers.get('location'));
ok(r.status === 302 && loc.pathname === '/auth' && loc.searchParams.get('scope') === 'openid email profile' && loc.searchParams.get('code_challenge_method') === 'S256', 'authorize URL: minimal scopes, PKCE');
r = await req('/api/auth/google/callback?code=c1&state=WRONG'); ok(r.status === 400, 'bad state refused');
await setMock({ nonce: 'not-the-nonce' });
r = await req(`/api/auth/google/callback?code=c1&state=${loc.searchParams.get('state')}`); ok(r.status === 400 && !jar.sa_sid, 'wrong nonce refused');
let [, cb] = await signIn('/vol1.html', { aud: 'someone-else' }); ok(cb.status === 400 && !jar.sa_sid, 'wrong audience refused');
[, cb] = await signIn('/vol1.html', { aud: 'gid', verified: false }); ok(cb.status === 400 && !jar.sa_sid, 'unverified e-mail refused');
[, cb] = await signIn('/vol1.html', { verified: true, email: 'user@example.com', sub: '111', name: 'Test Reader' });
ok(cb.status === 302 && cb.headers.get('location') === '/welcome?next=%2Fvol1.html' && !!jar.sa_sid, 'first sign-in goes to welcome');
r = await req('/vol1.html'); ok(r.status === 302 && r.headers.get('location').startsWith('/welcome'), 'site waits for the profile');
let me = await (await req('/api/me')).json(); ok(me.user && me.user.email === 'user@example.com' && me.user.name === 'Test Reader' && !me.user.profileDone && !me.user.admin, 'me before profile');

// one-screen profile
r = await req('/api/profile', { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' }); ok(r.status === 403, 'CSRF: missing header refused');
r = await req('/api/profile', { method: 'POST', headers: W, body: JSON.stringify({ name: 'Test Reader' }) }); ok(r.status === 400, 'consent required');
r = await req('/api/profile', { method: 'POST', headers: W, body: JSON.stringify({ name: 'Test Reader', designation: 'king', consent: true }) }); ok(r.status === 400, 'unknown designation refused');
r = await req('/api/profile', { method: 'POST', headers: W, body: JSON.stringify({ name: '=HYPERLINK("x")', designation: 'student', consent: true }) }); ok(r.status === 200, 'profile saved');
r = await req('/vol1'); ok(r.status === 200 && !!jar.sa_day, 'signed-in reader reads; active day counted');
me = await (await req('/api/me')).json(); ok(me.user.profileDone && me.user.designation === 'student', 'me after profile');

// progress
r = await req('/api/progress', { method: 'PUT', headers: { ...W, origin: 'https://evil.example' }, body: '{}' }); ok(r.status === 403, 'CSRF: foreign origin refused');
r = await req('/api/progress', { method: 'PUT', headers: W, body: JSON.stringify({ 'sa-lab': { mux4: 1 }, junk: 1 }) }); ok(r.status === 200, 'progress put');
let pg = await (await req('/api/progress')).json(); ok(pg.data['sa-lab'].mux4 === 1 && pg.data.junk === undefined, 'progress get, unknown keys dropped');

// owner dashboard
r = await req('/api/admin/stats'); ok(r.status === 403, 'non-owner cannot see stats');
const reader = jar; jar = {};
[, cb] = await signIn('/', { email: 'owner@example.com', sub: '222', name: 'Owner' });
await req('/api/profile', { method: 'POST', headers: W, body: JSON.stringify({ name: 'Owner', consent: true }) });
await req('/');
const st = await (await req('/api/admin/stats')).json(); ok(st.users === 2 && st.activeToday === 2 && st.byDesignation.length === 2, 'owner sees counts');
r = await req('/api/admin/users?csv=1'); const csv = await r.text();
ok(r.headers.get('content-type').startsWith('text/csv') && csv.includes('user@example.com') && csv.includes('owner@example.com'), 'owner downloads CSV');
ok(csv.includes(`"'=HYPERLINK(""x"")"`), 'CSV formula injection neutralised');
const owner = jar; jar = reader;

// layout jobs
r = await req('/api/gds/jobs', { method: 'POST', headers: W, body: JSON.stringify({ top: 'x', verilog: '`include "/etc/passwd"\nmodule x; endmodule', period: 10 }) }); ok(r.status === 400, 'include refused');
const src = 'module mac(input clk, input [7:0] a, b, output reg [15:0] y); always @(posedge clk) y <= y + a*b; endmodule';
r = await req('/api/gds/jobs', { method: 'POST', headers: W, body: JSON.stringify({ top: 'mac', verilog: src, period: 10, utilization: 40 }) }); ok(r.status === 201, 'job created');
const { id } = await r.json();
const mock = await (await fetch(M + '/_log')).json(); ok(mock.some((l) => l.includes('/actions/workflows/gds.yml/dispatches') && l.includes(id)), 'workflow dispatched');
r = await fetch(`${B}/api/gds/runner/${id}`, { headers: { authorization: 'Bearer wrong-secret-12345' } }); ok(r.status === 401, 'runner wrong secret');
r = await fetch(`${B}/api/gds/runner/${id}`, { headers: { authorization: 'Bearer runner-secret-123' } }); const job = await r.json(); ok(job.source === src, 'runner gets source');
const fd = new FormData(); fd.set('status', 'done'); fd.set('metrics', JSON.stringify({ cells: 321 })); fd.set('log', 'ok');
fd.set('layout.png', new Blob([new Uint8Array([137, 80, 78, 71])], { type: 'image/png' }), 'layout.png'); fd.set('evil.sh', new Blob(['x']), 'evil.sh');
r = await fetch(`${B}/api/gds/runner/${id}`, { method: 'POST', headers: { authorization: 'Bearer runner-secret-123' }, body: fd }); ok(r.status === 200, 'runner posts results');
const js = await (await req(`/api/gds/jobs/${id}`)).json(); ok(js.status === 'done' && js.files.length === 1, 'job done, only allowed files kept');
jar = owner; r = await req(`/api/gds/jobs/${id}`); ok(r.status === 404 || r.status === 403, 'another reader cannot read the job'); jar = reader;

// report a mistake
r = await req('/api/report', { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' }); ok(r.status === 403, 'report: CSRF header required');
r = await req('/api/report', { method: 'POST', headers: W, body: JSON.stringify({ page: '../etc', anchor: 'x', kind: 'typo', body: 'hello there' }) }); ok(r.status === 400, 'report: bad page refused');
r = await req('/api/report', { method: 'POST', headers: W, body: JSON.stringify({ page: 'vol25.html', anchor: 'xlscrc', kind: 'nonsense', body: 'hello there' }) }); ok(r.status === 400, 'report: bad kind refused');
r = await req('/api/report', { method: 'POST', headers: W, body: JSON.stringify({ page: 'vol25.html', anchor: 'xlscrc', kind: 'wrong', quote: '75 cells', body: 'Should be 74 cells?' }) }); ok(r.status === 200, 'report saved');
r = await req('/api/admin/reports'); ok(r.status === 403, 'report list is owner-only');
jar = owner; let rep = await (await req('/api/admin/reports')).json(); ok(rep.reports.length === 1 && rep.reports[0].email === 'user@example.com' && rep.reports[0].anchor === 'xlscrc', 'owner sees the report');
r = await req('/api/admin/reports', { method: 'POST', headers: W, body: JSON.stringify({ id: rep.reports[0].id, status: 'fixed' }) }); ok(r.status === 200, 'owner marks it fixed');
rep = await (await req('/api/admin/reports')).json(); ok(rep.reports.length === 0 && rep.counts.some((c) => c.k === 'fixed' && c.n === 1), 'fixed report leaves the open list'); jar = reader;

// chapter ratings
r = await req('/api/rate', { method: 'POST', headers: W, body: JSON.stringify({ page: 'vol28.html', anchor: 'analytic', value: 5 }) }); ok(r.status === 400, 'rating: bad value refused');
r = await req('/api/rate', { method: 'POST', headers: W, body: JSON.stringify({ page: 'vol28.html', anchor: 'analytic', value: -1 }) }); ok(r.status === 200, 'rating saved');
r = await req('/api/rate', { method: 'POST', headers: W, body: JSON.stringify({ page: 'vol28.html', anchor: 'analytic', value: 1 }) }); ok(r.status === 200, 'rating changed');
let rt = await (await req('/api/rate?page=vol28.html')).json(); ok(rt.ratings.analytic === 1, 'reader sees own rating');

// certificates
const RID = 'eda', RT = ROUTES[RID];
r = await req('/api/cert', { method: 'POST', headers: W, body: JSON.stringify({ route: 'nope' }) }); ok(r.status === 400, 'cert: unknown route refused');
r = await req('/api/cert', { method: 'POST', headers: W, body: JSON.stringify({ route: RID }) }); let cj = await r.json(); ok(r.status === 400 && cj.ok === false && cj.lessonsTotal === RT.lessons.length, 'cert refused before the route is done');
const readAll = Object.fromEntries(RT.lessons.map((k) => [k, 1])), labAll = Object.fromEntries(RT.labs.map((k) => [k, 1]));
await req('/api/progress', { method: 'PUT', headers: W, body: JSON.stringify({ 'atlas.read': readAll, 'sa-lab': { ...labAll, mux4: 1 } }) });
r = await req('/api/cert', { method: 'POST', headers: W, body: JSON.stringify({ route: RID }) }); cj = await r.json(); ok(r.status === 200 && cj.ok && /^\/cert\?id=/.test(cj.url), 'cert issued when the route is done');
r = await req('/api/cert', { method: 'POST', headers: W, body: JSON.stringify({ route: RID }) }); const cj2 = await r.json(); ok(cj2.id === cj.id, 'same cert returned again');
const pub = await fetch(`${B}/api/cert/${cj.id}`); const pj = await pub.json(); ok(pub.status === 200 && pj.name === '=HYPERLINK("x")' && pj.routeName === RT.name && pj.lessons === RT.lessons.length, 'cert verifiable without sign-in');
r = await fetch(`${B}/cert?id=${cj.id}`, { redirect: 'manual' }); ok(r.status === 200 || r.status === 308, 'cert page open without sign-in');
r = await fetch(`${B}/api/cert/doesnotexist`); ok(r.status === 404, 'unknown cert 404');
const certId = cj.id;

// leaderboard (opt-in)
let bd = await (await req('/api/board')).json(); ok(bd.board.length === 0 && bd.joined === false, 'board empty until someone joins');
r = await req('/api/board', { method: 'POST', headers: W, body: JSON.stringify({ on: 'yes' }) }); ok(r.status === 400, 'board: bad body refused');
r = await req('/api/board', { method: 'POST', headers: W, body: JSON.stringify({ on: true }) }); ok(r.status === 200, 'joined board');
bd = await (await req('/api/board')).json(); ok(bd.joined && bd.board.length === 1 && bd.board[0].me && bd.board[0].labs === RT.labs.length + 1 && bd.board[0].lessons === RT.lessons.length && bd.board[0].streak >= 1, 'board lists counts and streak');
ok(!('email' in bd.board[0]), 'board does not show e-mail');

// owner's chapter view
r = await req('/api/admin/chapters'); ok(r.status === 403, 'chapter view is owner-only');
jar = owner; const chv = await (await req('/api/admin/chapters')).json();
ok(chv.ratings.some((x) => x.anchor === 'analytic' && x.up === 1) && chv.reads.some((x) => x.k === RT.lessons[0] && x.n === 1), 'owner sees ratings and reads');
bd = await (await req('/api/board')).json(); ok(bd.board.length === 1 && !bd.board[0].me && !bd.joined, 'other readers see the board'); jar = reader;

// sign out, sign in again, delete
r = await req('/api/auth/logout', { method: 'POST', headers: W }); ok(r.status === 200 && !jar.sa_sid, 'logout');
r = await req('/vol1.html'); ok(r.status === 302, 'gated again after logout');
[, cb] = await signIn('/vol1.html', { email: 'user@example.com', sub: '111', name: 'Test Reader' }); ok(cb.headers.get('location') === '/vol1.html', 'returning reader skips welcome');
r = await req('/api/me', { method: 'DELETE', headers: W }); ok(r.status === 200, 'account erased');
jar = owner; const st2 = await (await req('/api/admin/stats')).json(); ok(st2.users === 1 && st2.layouts === 0, 'erased reader gone from counts and jobs');
const rep2 = await (await req('/api/admin/reports?status=all')).json(); ok(rep2.reports.length === 0, 'erased reader\'s reports gone');
r = await fetch(`${B}/api/cert/${certId}`); ok(r.status === 404, 'erased reader\'s certificate gone');
const bd2 = await (await req('/api/board')).json(); ok(bd2.board.length === 0, 'erased reader left the board');
const ch2 = await (await req('/api/admin/chapters')).json(); ok(ch2.ratings.length === 0, 'erased reader\'s ratings gone');
console.log(`api ${pass} passed ${fail} failed`);
