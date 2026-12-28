/* Silicon Atlas accounts: Google sign-in, progress synced across devices, and the reader's account card.
   Stored for a signed-in reader: Google id, e-mail, name, picture, an optional designation, consent time,
   the days they used the site, and the progress keys below. No password, no Google token (privacy.html).
   On a host without the API (GitHub Pages, a local file) this script does nothing. Apache-2.0. */
(function () {
  'use strict';
  if (!/^https?:$/.test(location.protocol)) return;
  const KEYS = ['atlas.read', 'atlas.days', 'atlas.iv', 'atlas.mock', 'sa-lab', 'sa-lab-code'];
  const W = { 'x-atlas': '1', 'content-type': 'application/json' };
  const g = (k) => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } };
  const p = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  function merge(a, b) { // union of two progress values; numbers take the larger, objects merge, b wins otherwise
    if (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b)) {
      const o = { ...a }; for (const k of Object.keys(b)) o[k] = k in a ? merge(a[k], b[k]) : b[k]; return o; }
    if (typeof a === 'number' && typeof b === 'number') return Math.max(a, b);
    return b === undefined || b === null ? a : b;
  }
  const local = () => { const o = {}; for (const k of KEYS) { const v = g(k); if (v !== null) o[k] = v; } return o; };
  let me = null, pushed = '';
  async function api(path, opt) { const r = await fetch(path, { credentials: 'same-origin', ...opt }); const ct = r.headers.get('content-type') || '';
    if (!ct.includes('json')) throw new Error('no api'); const j = await r.json(); if (!r.ok) throw new Error(j.error || r.status); return j; }
  async function sync() {
    if (!me) return;
    try {
      const remote = (await api('/api/progress')).data || {}, loc = local(), all = {};
      for (const k of KEYS) { const m = merge(remote[k], loc[k]); if (m !== undefined && m !== null) { all[k] = m; p(k, m); } }
      const s = JSON.stringify(all);
      if (s !== JSON.stringify(remote)) await api('/api/progress', { method: 'PUT', headers: W, body: s });
      pushed = s;
      document.dispatchEvent(new CustomEvent('atlas:synced'));
    } catch (e) { /* offline or not configured: keep working locally */ }
  }
  async function push() { if (!me) return; const s = JSON.stringify(local()); if (s === pushed) return;
    try { await api('/api/progress', { method: 'PUT', headers: W, body: s }); pushed = s; } catch (e) {} }
  const DES = { student: 'Student', fresher: 'Fresher', engineer: 'Engineer', lead: 'Senior / Lead', manager: 'Manager', teacher: 'Teacher', other: 'Other' };
  function button() {
    const bar = document.querySelector('.topbar'); if (!bar || bar.querySelector('.acct')) return;
    const el = document.createElement('a'); el.className = 'acct';
    if (me) { el.href = 'me.html'; el.title = 'Signed in as ' + (me.email || me.name) + ' (progress synced)';
      const first = String(me.name || me.email || '').split(' ')[0];
      el.innerHTML = (me.avatar ? `<img src="${esc(me.avatar)}" alt="" width="24" height="24" referrerpolicy="no-referrer">` : '') + `<span>${esc(first)}</span>`; }
    else { el.href = '/login?next=' + encodeURIComponent(location.pathname + location.search); el.title = 'Sign in to keep your progress on every device'; el.innerHTML = '<span>Sign in</span>'; }
    bar.insertBefore(el, bar.querySelector('.tstart'));
  }
  function accountCard(cfg) {
    const host = document.getElementById('account'); if (!host) return;
    if (!cfg || !cfg.accounts) { host.innerHTML = '<p class="small">Accounts are not switched on for this copy of the site, so progress stays in this browser. Use Export and Import below to move it.</p>'; return; }
    if (!me) { host.innerHTML = `<p>Sign in to keep this progress on every device.</p><div class="lbtns"><a class="btn-gold" href="/login?next=%2Fme.html">Sign in</a></div>`; return; }
    host.innerHTML = `<div class="acrow">${me.avatar ? `<img src="${esc(me.avatar)}" alt="" width="48" height="48" referrerpolicy="no-referrer">` : ''}<div><b>${esc(me.name || '')}</b><span>${esc(me.email || '')}${me.designation ? ' &#183; ' + esc(DES[me.designation] || me.designation) : ''} &#183; progress synced</span></div></div>
      <div class="lbtns"><a class="btn-ghost2" href="/welcome?edit=1&amp;next=%2Fme.html">Edit name and designation</a><button class="btn-ghost2" id="acsync">Sync now</button><button class="btn-ghost2" id="acout">Sign out</button><button class="btn-ghost2" id="acdel">Delete my account and data</button><a class="btn-ghost2" href="/board">Leaderboard</a><a class="btn-ghost2" href="/tracks">Certificates (on each route)</a>${me.admin ? '<a class="btn-gold" href="/admin">Readers dashboard</a>' : ''}</div>
      <p class="small">What is kept and why: <a href="/privacy">privacy notice</a>.</p><p class="small" id="acmsg"></p>`;
    const msg = (t) => { document.getElementById('acmsg').textContent = t; };
    document.getElementById('acsync').onclick = async () => { await sync(); msg('Synced.'); };
    document.getElementById('acout').onclick = async () => { await push(); try { await api('/api/auth/logout', { method: 'POST', headers: W }); } catch (x) {} location.href = '/login'; };
    document.getElementById('acdel').onclick = async () => {
      if (!confirm('Delete your Silicon Atlas account? This erases your name, e-mail, saved progress, layout jobs, reports, ratings, leaderboard entry and certificates on the server. Progress in this browser stays.')) return;
      try { await api('/api/me', { method: 'DELETE', headers: W }); location.href = '/login'; } catch (x) { msg('Could not delete: ' + x.message); } };
  }
  async function init() {
    let cfg = null;
    try { const r = await api('/api/me'); me = r.user; cfg = r.configured; } catch (e) { accountCard(null); return; }
    window.atlasAccount = { user: me, configured: cfg, sync };
    document.dispatchEvent(new CustomEvent('atlas:account', { detail: window.atlasAccount }));
    if (cfg && cfg.accounts) button();
    accountCard(cfg);
    if (me) { await sync(); setInterval(push, 60000); document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') push(); }); }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
