const B = 'http://127.0.0.1:8788'; let jar = {}; let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; console.log('FAIL', m); } };
const ck = () => Object.entries(jar).map(([k, v]) => `${k}=${v}`).join('; ');
async function req(path, opt = {}) {
  const h = { cookie: ck(), ...(opt.headers || {}) };
  const r = await fetch(B + path, { redirect: 'manual', ...opt, headers: h });
  for (const c of r.headers.getSetCookie()) { const [kv] = c.split(';'); const [k, v] = kv.split('='); if (/Max-Age=0/.test(c)) delete jar[k]; else jar[k] = v; }
  return r;
}
const W = { 'x-atlas': '1', 'content-type': 'application/json', origin: B };
// login
let r = await req('/api/auth/login?next=/me.html'); ok(r.status === 302, 'login redirect');
const loc = new URL(r.headers.get('location')); ok(loc.pathname === '/login/oauth/authorize' && !loc.searchParams.get('scope'), 'authorize url, no scope');
r = await req(`/api/auth/callback?code=abc&state=WRONG`); ok(r.status === 400, 'bad state refused');
r = await req(`/api/auth/callback?code=abc&state=${loc.searchParams.get('state')}`); ok(r.status === 302 && r.headers.get('location') === '/me.html', 'callback -> next');
ok(!!jar.sa_sid, 'session cookie set');
let me = await (await req('/api/me')).json(); ok(me.user && me.user.login === 'snmcgs03' && me.user.public === false, 'me');
// progress
r = await req('/api/progress', { method: 'PUT', headers: { 'content-type': 'application/json' }, body: '{}' }); ok(r.status === 403, 'CSRF: missing header refused');
r = await req('/api/progress', { method: 'PUT', headers: { ...W, origin: 'https://evil.example' }, body: '{}' }); ok(r.status === 403, 'CSRF: foreign origin refused');
r = await req('/api/progress', { method: 'PUT', headers: W, body: JSON.stringify({ 'sa-lab': { mux4: 1, fifo4: 1 }, 'atlas.read': { 'vol0.html#mosfet': 1 }, junk: 1 }) }); ok(r.status === 200, 'progress put');
let pg = await (await req('/api/progress')).json(); ok(pg.data['sa-lab'].fifo4 === 1 && pg.data.junk === undefined, 'progress get, unknown keys dropped');
r = await req('/api/u/snmcgs03'); ok(r.status === 404, 'profile hidden by default');
r = await req('/api/settings', { method: 'POST', headers: W, body: '{"public":true}' }); ok(r.status === 200, 'make public');
let pr = await (await req('/api/u/SNMCGS03')).json(); ok(pr.solved.length === 2 && pr.read.length === 1, 'public profile counts');
// layout jobs
r = await req('/api/gds/jobs', { method: 'POST', headers: W, body: JSON.stringify({ top: 'x', verilog: 'module y; endmodule', period: 10 }) }); ok(r.status === 400, 'wrong top refused');
r = await req('/api/gds/jobs', { method: 'POST', headers: W, body: JSON.stringify({ top: 'x', verilog: '`include "/etc/passwd"\nmodule x; endmodule', period: 10 }) }); ok(r.status === 400, 'include refused');
const src = 'module mac(input clk, input [7:0] a, b, output reg [15:0] y); always @(posedge clk) y <= y + a*b; endmodule';
r = await req('/api/gds/jobs', { method: 'POST', headers: W, body: JSON.stringify({ top: 'mac', verilog: src, period: 10, utilization: 40 }) }); ok(r.status === 201, 'job created');
const { id } = await r.json();
r = await req('/api/gds/jobs', { method: 'POST', headers: W, body: JSON.stringify({ top: 'mac', verilog: src, period: 10 }) }); ok(r.status === 429, 'one active job per user');
const mock = await (await fetch('http://127.0.0.1:8790/_log')).json(); ok(mock.some((l) => l.includes('/actions/workflows/gds.yml/dispatches') && l.includes(id)), 'workflow dispatched with job id');
// runner
r = await fetch(`${B}/api/gds/runner/${id}`); ok(r.status === 401, 'runner needs secret');
r = await fetch(`${B}/api/gds/runner/${id}`, { headers: { authorization: 'Bearer wrong-secret-12345' } }); ok(r.status === 401, 'runner wrong secret');
r = await fetch(`${B}/api/gds/runner/${id}`, { headers: { authorization: 'Bearer runner-secret-123' } }); const job = await r.json(); ok(job.source === src && job.top === 'mac', 'runner gets source');
const fd = new FormData(); fd.set('status', 'done'); fd.set('metrics', JSON.stringify({ area_um2: 1234.5, wns_ns: 1.2, cells: 321 })); fd.set('log', 'flow ok');
fd.set('layout.png', new Blob([new Uint8Array([137, 80, 78, 71, 1, 2, 3])], { type: 'image/png' }), 'layout.png');
fd.set('final.gds.gz', new Blob([new Uint8Array(1000)]), 'final.gds.gz'); fd.set('evil.sh', new Blob(['rm -rf /']), 'evil.sh');
r = await fetch(`${B}/api/gds/runner/${id}`, { method: 'POST', headers: { authorization: 'Bearer runner-secret-123' }, body: fd }); ok(r.status === 200, 'runner posts results');
let st = await (await req(`/api/gds/jobs/${id}`)).json(); ok(st.status === 'done' && st.metrics.cells === 321 && st.files.length === 2, 'job done, 2 allowed files');
r = await req(`/api/gds/files/${id}/layout.png`); const png = new Uint8Array(await r.arrayBuffer()); ok(r.status === 200 && png[0] === 137 && png.length === 7, 'png download');
let list = await (await req('/api/gds/jobs')).json(); ok(list.jobs.length === 1 && list.left === 4, 'job list and daily quota');
pr = await (await req('/api/u/snmcgs03')).json(); ok(pr.layouts === 1, 'profile counts layouts');
// someone else cannot read it
const saved = jar; jar = {}; r = await req(`/api/gds/jobs/${id}`); ok(r.status === 401, 'anonymous cannot read job'); jar = saved;
// logout + login again then delete account
r = await req('/api/auth/logout', { method: 'POST', headers: W }); ok(r.status === 200 && !jar.sa_sid, 'logout');
me = await (await req('/api/me')).json(); ok(me.user === null, 'signed out');
r = await req('/api/auth/login'); const st2 = new URL(r.headers.get('location')).searchParams.get('state');
await req(`/api/auth/callback?code=abc&state=${st2}`);
r = await req('/api/me', { method: 'DELETE', headers: W }); ok(r.status === 200, 'account erased');
r = await req('/api/u/snmcgs03'); ok(r.status === 404, 'profile gone after erase');
console.log(`api ${pass} passed ${fail} failed`);
