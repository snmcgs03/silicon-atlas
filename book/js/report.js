/* Silicon Atlas: "Report a mistake" at the end of every chapter.
   Signed in: the report goes to the owner's dashboard (/api/report). Offline or not signed in: a prefilled GitHub issue. */
(function () {
  if (!/^\/vol\d+(\.html)?$/.test(location.pathname)) return;
  const page = location.pathname.replace(/^\//, '').replace(/(\.html)?$/, '.html');
  const GH = 'https://github.com/snmcgs03/silicon-atlas/issues/new';
  let me = null;
  fetch('/api/me').then((r) => (r.ok ? r.json() : null)).then((j) => { me = j && j.user && j.user.profileDone ? j.user : null; if (typeof showRatings === 'function') showRatings(); }).catch(() => {});
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const css = document.createElement('style');
  css.textContent = `.rpbtn{display:inline-flex;gap:6px;align-items:center;margin:18px 0 4px;padding:6px 12px;border:1px solid var(--rule,#ccd);border-radius:999px;background:transparent;color:var(--muted,#667);font:600 12px var(--body,system-ui);cursor:pointer}
.rpbtn:hover{color:var(--accent,#6b4ce6);border-color:var(--accent,#6b4ce6)}
.rpdlg{border:none;border-radius:16px;padding:0;max-width:520px;width:calc(100% - 32px);box-shadow:0 20px 60px rgba(0,0,0,.35);background:var(--paper,#fff);color:var(--ink,#111)}
.rpdlg form{padding:20px 22px;display:grid;gap:10px}.rpdlg h3{margin:0;font-size:18px}.rpdlg small{color:var(--muted,#667)}
.rpdlg select,.rpdlg textarea{font:14px var(--body,system-ui);padding:8px 10px;border:1px solid var(--rule,#ccd);border-radius:10px;background:transparent;color:inherit}
.rpdlg textarea{min-height:110px;resize:vertical}.rpdlg blockquote{margin:0;padding:6px 10px;border-left:3px solid var(--accent,#6b4ce6);font-size:13px;max-height:80px;overflow:auto}
.rpdlg .rprow{display:flex;gap:8px;justify-content:flex-end}.rpdlg button{padding:8px 14px;border-radius:999px;border:1px solid var(--rule,#ccd);background:transparent;color:inherit;font:600 13px var(--body,system-ui);cursor:pointer}
.rprate{display:inline-flex;gap:6px;align-items:center;margin:18px 0 4px 10px;font:600 12px var(--body,system-ui);color:var(--muted,#667)}.rprate button{padding:5px 10px;border:1px solid var(--rule,#ccd);border-radius:999px;background:transparent;color:inherit;cursor:pointer;font:inherit}.rprate button.on{border-color:var(--accent,#6b4ce6);color:var(--accent,#6b4ce6);background:rgba(107,76,230,.08)}
.rpdlg button.go{background:var(--accent,#6b4ce6);border-color:transparent;color:#fff}.rpdlg .rperr{color:#d33;font-size:13px;min-height:1em}`;
  document.head.appendChild(css);
  const dlg = document.createElement('dialog'); dlg.className = 'rpdlg';
  dlg.innerHTML = `<form method="dialog" id="rpf"><h3>Report a mistake</h3><small id="rpwhere"></small><blockquote id="rpq" hidden></blockquote>
<select id="rpk"><option value="wrong">Something is wrong (a fact, a number, code)</option><option value="typo">Typo or grammar</option><option value="unclear">Hard to understand</option><option value="broken">A link, figure or listing is broken</option><option value="other">Something else</option></select>
<textarea id="rpb" maxlength="2000" placeholder="What is wrong, and what should it say?"></textarea><div class="rperr" id="rpe"></div>
<div class="rprow"><button value="cancel" type="button" id="rpc">Cancel</button><button class="go" type="submit" id="rps">Send</button></div></form>`;
  document.body.appendChild(dlg);
  const $ = (id) => document.getElementById(id);
  const toast = (t) => { const d = document.createElement('div'); d.textContent = t;
    d.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:99;padding:10px 16px;border-radius:12px;background:#14203a;color:#fff;font:600 13px system-ui;box-shadow:0 8px 30px rgba(0,0,0,.3);max-width:90vw';
    document.body.appendChild(d); setTimeout(() => d.remove(), 4500); };
  let anchor = '', title = '', quote = '';
  $('rpc').onclick = () => dlg.close();
  $('rpf').onsubmit = async (e) => {
    e.preventDefault(); const body = $('rpb').value.trim(), kind = $('rpk').value; $('rpe').textContent = '';
    if (body.length < 5) { $('rpe').textContent = 'Say in a few words what is wrong.'; return; }
    if (!me) {   // no account here: open a prefilled GitHub issue instead
      const t = `[${page}#${anchor}] ${kind}: ${title}`.slice(0, 120);
      const b = `Chapter: ${location.origin}/${page.replace('.html', '')}#${anchor}\nKind: ${kind}\n${quote ? '\nSelected text:\n> ' + quote.replace(/\n/g, '\n> ') + '\n' : ''}\n${body}`;
      window.open(`${GH}?title=${encodeURIComponent(t)}&body=${encodeURIComponent(b)}`, '_blank', 'noopener'); dlg.close(); return;
    }
    $('rps').disabled = true;
    try {
      const r = await fetch('/api/report', { method: 'POST', headers: { 'x-atlas': '1', 'content-type': 'application/json' }, body: JSON.stringify({ page, anchor, kind, quote: quote || null, body }) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) { $('rpe').textContent = j.error || 'Could not send.'; return; }
      dlg.close(); toast('Thank you. Your report reached the author; fixes are listed in the changelog.');
    } finally { const s = $('rps'); if (s) s.disabled = false; }
  };
  for (const sec of document.querySelectorAll('section.ch[id]')) {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'rpbtn'; b.innerHTML = '&#9873; Report a mistake in this chapter';
    b.onclick = () => {
      anchor = sec.id; const h = sec.querySelector('h2'); title = anchor; if (h) { const c = h.cloneNode(true); c.querySelectorAll('.num').forEach((n) => n.remove()); title = c.textContent.trim() || anchor; }
      const sel = String(window.getSelection ? window.getSelection() : '').trim(); quote = sel && sec.contains(window.getSelection().anchorNode) ? sel.slice(0, 300) : '';
      $('rpwhere').textContent = `Chapter: ${title}` + (me ? '' : ' · opens a GitHub issue (sign in on the site to send it directly)');
      $('rpq').hidden = !quote; $('rpq').innerHTML = quote ? esc(quote) : ''; $('rpb').value = ''; $('rpe').textContent = '';
      if (typeof dlg.showModal === 'function') dlg.showModal(); else dlg.setAttribute('open', '');
      setTimeout(() => $('rpb').focus(), 30);
    };
    sec.appendChild(b);
    // "Was this chapter clear?" (signed-in readers; hidden without an account)
    const r = document.createElement('span'); r.className = 'rprate'; r.hidden = true; r.dataset.anchor = sec.id;
    r.innerHTML = 'Was this chapter clear? <button type="button" data-v="1">&#128077; Yes</button><button type="button" data-v="-1">&#128078; Not really</button>';
    r.onclick = async (e) => {
      const btn = e.target.closest('button'); if (!btn || !me) return;
      const v = btn.classList.contains('on') ? 0 : +btn.dataset.v;
      const res = await fetch('/api/rate', { method: 'POST', headers: { 'x-atlas': '1', 'content-type': 'application/json' }, body: JSON.stringify({ page, anchor: sec.id, value: v }) }).catch(() => null);
      if (!res || !res.ok) { toast('Could not save the rating.'); return; }
      r.querySelectorAll('button').forEach((x) => x.classList.toggle('on', v !== 0 && +x.dataset.v === v));
      if (v === -1) toast('Thanks. Use "Report a mistake" to say what was unclear, if you can.');
    };
    sec.appendChild(r);
  }
  // show the rating buttons once we know the reader is signed in, with their earlier choices
  const showRatings = () => { if (!me) return;
    fetch('/api/rate?page=' + encodeURIComponent(page)).then((x) => (x.ok ? x.json() : null)).then((j) => {
      document.querySelectorAll('.rprate').forEach((el) => { el.hidden = false; const v = j && j.ratings ? j.ratings[el.dataset.anchor] : 0;
        el.querySelectorAll('button').forEach((x) => x.classList.toggle('on', +x.dataset.v === v)); }); }).catch(() => {}); };
})();
