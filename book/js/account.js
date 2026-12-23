/* Silicon Atlas accounts: optional "Sign in with GitHub" that keeps progress in sync across devices.
   Without signing in nothing changes: progress stays in this browser. Signed in, the site stores your GitHub
   id, login, name and avatar plus the progress keys below; no e-mail, no password, no GitHub token.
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
  function button() {
    const bar = document.querySelector('.topbar'); if (!bar || bar.querySelector('.acct')) return;
    const el = document.createElement(me ? 'a' : 'a'); el.className = 'acct';
    const next = encodeURIComponent(location.pathname + location.search + location.hash);
    if (me) { el.href = 'me.html'; el.title = 'Signed in as ' + me.login + ' (progress synced)';
      el.innerHTML = (me.avatar ? `<img src="${esc(me.avatar)}&s=48" alt="" width="24" height="24">` : '') + `<span>${esc(me.login)}</span>`; }
    else { el.href = '/api/auth/login?next=' + next; el.title = 'Sign in with GitHub to keep your progress on every device';
      el.innerHTML = '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.6 0 0 3.6 0 8c0 3.5 2.3 6.5 5.5 7.6.4.1.5-.2.5-.4v-1.4c-2.2.5-2.7-1-2.7-1-.4-.9-.9-1.2-.9-1.2-.7-.5.1-.5.1-.5.8.1 1.2.8 1.2.8.7 1.3 1.9.9 2.4.7.1-.5.3-.9.5-1.1-1.8-.2-3.6-.9-3.6-4 0-.9.3-1.6.8-2.1-.1-.2-.4-1 .1-2.1 0 0 .7-.2 2.2.8.6-.2 1.3-.3 2-.3s1.4.1 2 .3c1.5-1 2.2-.8 2.2-.8.4 1.1.2 1.9.1 2.1.5.6.8 1.3.8 2.1 0 3.1-1.9 3.7-3.6 3.9.3.3.6.8.6 1.5v2.2c0 .2.1.5.6.4C13.7 14.5 16 11.5 16 8c0-4.4-3.6-8-8-8z"/></svg><span>Sign in</span>'; }
    const before = bar.querySelector('.tstart'); bar.insertBefore(el, before);
  }
  function accountCard(cfg) {
    const host = document.getElementById('account'); if (!host) return;
    if (!cfg || !cfg.accounts) { host.innerHTML = '<p class="small">Accounts are not switched on for this copy of the site, so progress stays in this browser. Use Export and Import below to move it.</p>'; return; }
    if (!me) { host.innerHTML = `<p>Sign in with GitHub to keep this progress on every device and to share a public proof-of-skill profile. Optional: everything works without it.</p>
      <div class="lbtns"><a class="btn-gold" href="/api/auth/login?next=%2Fme.html">Sign in with GitHub</a></div>
      <p class="small">Stored if you sign in: your GitHub id, login, name and avatar, and the progress on this page. Never stored: e-mail, password, GitHub token. Delete it all here at any time.</p>`; return; }
    const url = location.origin + '/profile.html?u=' + encodeURIComponent(me.login);
    host.innerHTML = `<div class="acrow">${me.avatar ? `<img src="${esc(me.avatar)}&s=96" alt="" width="48" height="48">` : ''}<div><b>${esc(me.name || me.login)}</b><span>@${esc(me.login)} &#183; progress synced</span></div></div>
      <label class="acsw"><input type="checkbox" id="acpub"${me.public ? ' checked' : ''}> Public profile: show my solved problems, lessons read and layouts at <a href="${esc(url)}" target="_blank" rel="noopener">${esc(url.replace(/^https?:\/\//, ''))}</a></label>
      <div class="lbtns"><button class="btn-ghost2" id="acsync">Sync now</button><button class="btn-ghost2" id="acout">Sign out</button><button class="btn-ghost2" id="acdel">Delete my account and data</button></div><p class="small" id="acmsg"></p>`;
    const msg = (t) => { document.getElementById('acmsg').textContent = t; };
    document.getElementById('acpub').onchange = async (e) => { try { await api('/api/settings', { method: 'POST', headers: W, body: JSON.stringify({ public: e.target.checked }) }); msg(e.target.checked ? 'Your profile is public.' : 'Your profile is private.'); } catch (x) { msg('Could not save: ' + x.message); } };
    document.getElementById('acsync').onclick = async () => { await sync(); msg('Synced.'); };
    document.getElementById('acout').onclick = async () => { await push(); try { await api('/api/auth/logout', { method: 'POST', headers: W }); } catch (x) {} location.reload(); };
    document.getElementById('acdel').onclick = async () => {
      if (!confirm('Delete your Silicon Atlas account? This erases your saved progress, layout jobs and profile on the server. Progress in this browser stays.')) return;
      try { await api('/api/me', { method: 'DELETE', headers: W }); location.reload(); } catch (x) { msg('Could not delete: ' + x.message); } };
  }
  async function init() {
    let cfg = null;
    try { const r = await api('/api/me'); me = r.user; cfg = r.configured; } catch (e) { accountCard(null); return; }
    window.atlasAccount = { user: me, configured: cfg };
    document.dispatchEvent(new CustomEvent('atlas:account', { detail: window.atlasAccount }));
    if (cfg && cfg.accounts) button();
    accountCard(cfg);
    if (me) { await sync(); setInterval(push, 60000); document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') push(); }); }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
