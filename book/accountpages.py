"""Sign-in, welcome (one-screen profile), privacy and owner pages. Imported by sitepages.build."""
import html
E = html.escape

EMBLEM = ('<svg class="loginmark" viewBox="0 0 200 200" aria-hidden="true"><defs><linearGradient id="lgG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff1c9"/><stop offset=".45" stop-color="#e9b45a"/>'
          '<stop offset=".55" stop-color="#c98a2e"/><stop offset="1" stop-color="#f3cf86"/></linearGradient><linearGradient id="lgD" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffe7a8"/>'
          '<stop offset=".5" stop-color="#d79a3c"/><stop offset="1" stop-color="#8a5a1c"/></linearGradient></defs><path d="M78 186A88 88 0 1 1 122 186Z" fill="#0f1a30" stroke="url(#lgD)" stroke-width="5"/>'
          '<circle cx="100" cy="100" r="70" fill="none" stroke="url(#lgD)" stroke-width="1.6" stroke-opacity=".7"/><g transform="translate(100 100) scale(1.24) translate(-48.4 -50)" fill="none" stroke="url(#lgG)" stroke-width="6.4" stroke-linecap="round" stroke-linejoin="round">'
          '<path d="M38.6 39C37.2 35 33.9 32.5 29.8 32.5C25 32.5 21.8 35.4 21.8 39.5C21.8 44.6 26.8 46.1 30.3 47.3C34.8 48.8 39.4 50.8 39.4 57C39.4 62 35.6 67.5 30 67.5C25.8 67.5 22.4 65.4 20.8 62"/>'
          '<path d="M46 67.5V32.5L60 67.5V32.5L68 53L76 32.5V67.5"/></g></svg>')

CSS = """<style>
.authwrap{min-height:calc(100vh - 64px);display:grid;place-items:center;padding:48px 16px}
.authcard{width:min(460px,100%);background:var(--surface);border:1px solid var(--rule);border-radius:20px;box-shadow:var(--shadow);padding:34px 32px;text-align:center}
.authcard h1{font:800 26px/1.2 var(--display);margin:10px 0 6px;color:var(--ink)}.authcard p{color:var(--muted);margin:8px 0}
.loginmark{width:96px;height:96px}
.gbtn{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;margin:22px 0 10px;padding:12px 16px;border-radius:12px;border:1px solid var(--rule);background:#fff;color:#1f1f1f;font:600 15px/1 var(--body);text-decoration:none}
[hidden]{display:none!important}.gbtn:hover{box-shadow:0 2px 10px rgba(0,0,0,.12)}.gbtn svg{width:18px;height:18px}.authsmall{font-size:13px;color:var(--muted)}
.wform{text-align:left;display:grid;gap:14px;margin-top:18px}.wform label{display:grid;gap:6px;font-weight:600;color:var(--ink)}
.wform input[type=text],.wform select{padding:10px 12px;border:1px solid var(--rule);border-radius:10px;font:15px var(--body);background:var(--bg);color:var(--ink)}
.wform .chk{display:flex;gap:10px;align-items:flex-start;font-weight:400;color:var(--muted);font-size:14px}.wform .chk input{margin-top:3px}
.wform button{padding:12px;border-radius:12px;border:0;font:700 15px var(--body);cursor:pointer}.werr{color:var(--warn);min-height:1.2em;font-size:14px}
.adm{display:grid;gap:18px}.admtiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.admtiles div{background:var(--surface);border:1px solid var(--rule);border-radius:14px;padding:14px 16px}.admtiles b{display:block;font:800 28px var(--display);color:var(--ink)}.admtiles span{color:var(--muted);font-size:13px}
.admbars{display:flex;align-items:flex-end;gap:3px;height:120px;padding:8px 0}.admbars i{flex:1;background:var(--accent);border-radius:3px 3px 0 0;min-height:2px}
.admt{width:100%;border-collapse:collapse;font-size:14px}.admt td,.admt th{padding:7px 8px;border-bottom:1px solid var(--rule-2);text-align:left}
</style>"""

GOOGLE_G = ('<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34.1 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/>'
            '<path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34.1 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>'
            '<path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/>'
            '<path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>')

LOGIN_JS = r"""(function(){const q=new URLSearchParams(location.search),n=q.get('next')||'/';const safe=/^\/(?!\/)/.test(n)?n:'/';const $=id=>document.getElementById(id);
$('gbtn').href='/api/auth/google/login?next='+encodeURIComponent(safe);$('ghbtn').href='/api/auth/login?next='+encodeURIComponent(safe);
fetch('/api/me').then(r=>r.json()).then(j=>{const c=j.configured||{};if(j.user&&j.user.profileDone){location.replace(safe);return;}
if(!c.google)$('gbtn').hidden=true;if(c.github)$('ghbtn').hidden=false;
if(!c.accounts)$('lmsg').innerHTML='Sign-in is not switched on for this copy of the site; <a href="index.html">open the book</a>.';})
.catch(()=>{$('lmsg').innerHTML='Sign-in needs the site\'s server; <a href="index.html">open the book</a>.';});})();"""

WELCOME_JS = r"""(function(){const q=new URLSearchParams(location.search),n=q.get('next')||'/',safe=/^\/(?!\/)/.test(n)&&!n.startsWith('/welcome')?n:'/';const $=id=>document.getElementById(id);
fetch('/api/me').then(r=>r.json()).then(j=>{const u=j.user;if(!u){location.replace('/login?next='+encodeURIComponent(safe));return;}
if(u.profileDone&&!q.get('edit')){location.replace(safe);return;}$('wname').value=u.name||'';$('wdes').value=u.designation||'';$('wmail').textContent='Signed in as '+(u.email||'');
if(u.profileDone){$('wh').textContent='Your details';$('wchkl').hidden=true;$('wchk').checked=true;}}).catch(()=>{$('werr').textContent='The site\'s server is not reachable.';});
$('wf').onsubmit=async e=>{e.preventDefault();$('werr').textContent='';if(!$('wchk').checked){$('werr').textContent='Please tick the box to continue.';return;}
const r=await fetch('/api/profile',{method:'POST',headers:{'x-atlas':'1','content-type':'application/json'},body:JSON.stringify({name:$('wname').value,designation:$('wdes').value||null,consent:true})});
const j=await r.json().catch(()=>({}));if(!r.ok){$('werr').textContent=j.error||'Could not save.';return;}location.replace(safe);};})();"""

ADMIN_JS = r"""(function(){const host=document.getElementById('adm'),esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const DES={student:'Student',fresher:'Fresher',engineer:'Engineer',lead:'Senior / Lead',manager:'Manager',teacher:'Teacher',other:'Other','not given':'Not given'};
const get=p=>fetch(p).then(r=>r.json().then(j=>{if(!r.ok)throw new Error(j.error||r.status);return j;}));
Promise.all([get('/api/admin/stats'),get('/api/admin/users')]).then(([s,u])=>{
const max=Math.max(1,...s.activePerDay.map(x=>x.n));const t=(a,b)=>`<div><b>${a}</b><span>${b}</span></div>`;
host.innerHTML=`<div class="admtiles">${t(s.users,'readers signed up')}${t(s.newLast30,'new in 30 days')}${t(s.activeToday,'active today')}${t(s.active7,'active in 7 days')}${t(s.active30,'active in 30 days')}${t(s.layouts,'layouts run')}</div>
<section class="mecard"><div class="meh"><h3>Active readers per day</h3><span>last 30 days</span></div><div class="admbars">${s.activePerDay.map(x=>`<i title="${esc(x.k)}: ${x.n}" style="height:${100*x.n/max}%"></i>`).join('')||'<p>No activity yet.</p>'}</div></section>
<section class="mecard"><div class="meh"><h3>By designation</h3></div><table class="admt">${s.byDesignation.map(x=>`<tr><td>${esc(DES[x.k]||x.k)}</td><td>${x.n}</td></tr>`).join('')}</table></section>
<section class="mecard"><div class="meh"><h3>Readers</h3><span>${u.readers.length} shown, newest first</span></div><div class="lbtns"><a class="btn-gold" href="/api/admin/users?csv=1">Download CSV</a></div>
<div class="tw"><table class="admt"><tr><th>Name</th><th>E-mail</th><th>Designation</th><th>Joined</th><th>Last seen</th><th>Active days</th></tr>${u.readers.map(r=>`<tr><td>${esc(r.name)}</td><td>${esc(r.email)}</td><td>${esc(DES[r.designation]||'')}</td><td>${esc(r.created)}</td><td>${esc(r.seen)}</td><td>${r.days}</td></tr>`).join('')}</table></div></section>`;
}).catch(e=>{host.innerHTML='<p>'+esc(e.message||'Not available.')+'</p>';});})();"""

PRIVACY_ROWS = [("Name", "From Google, editable by you", "Shown on your account; counting readers"),
                ("E-mail address", "From Google (verified)", "Identifying your account; the owner's reader list"),
                ("Profile picture address", "From Google", "Shown in the top bar"),
                ("Designation (optional)", "You choose it", "Counting readers by designation"),
                ("Days you opened the site", "Recorded once a day", "Counting active readers"),
                ("Your progress and layout jobs", "Saved by the pages you use", "Syncing across devices; running layouts"),
                ("Consent time, sign-up and last-seen dates", "Recorded automatically", "Record of your consent; counting readers")]


def pages(ctx, topbar, phero, footer):
    page, css = ctx["page"], ctx["css"]
    login = (topbar("") + f'''<main class="authwrap"><div class="authcard">{EMBLEM}
<h1>Sign in to Silicon Atlas</h1><p>Free. Sign in once and your reading, problems and interview practice follow you to every device.</p>
<a class="gbtn" id="gbtn" href="/api/auth/google/login">{GOOGLE_G}<span>Continue with Google</span></a>
<a class="gbtn" id="ghbtn" href="/api/auth/login" hidden><span>Continue with GitHub</span></a>
<p class="authsmall">We keep only your name and e-mail (and a designation if you choose one). <a href="/privacy">Privacy notice</a>.</p>
<p class="authsmall" id="lmsg"></p></div></main>''' + footer())
    welcome = (topbar("") + f'''<main class="authwrap"><div class="authcard">{EMBLEM}
<h1 id="wh">Welcome to Silicon Atlas</h1><p>One quick step, then you are in.</p>
<form class="wform" id="wf"><label>Your name<input type="text" id="wname" maxlength="80" autocomplete="name" required></label>
<label>You are (optional)<select id="wdes"><option value="">Prefer not to say</option><option value="student">Student</option><option value="fresher">Fresher</option><option value="engineer">Engineer</option>
<option value="lead">Senior / Lead</option><option value="manager">Manager</option><option value="teacher">Teacher</option><option value="other">Other</option></select></label>
<label class="chk" id="wchkl"><input type="checkbox" id="wchk"><span>I agree that Silicon Atlas keeps my name, e-mail and the choice above to run my account and count readers, as described in the <a href="/privacy" target="_blank">privacy notice</a>. I can delete my account at any time.</span></label>
<div class="werr" id="werr"></div><button class="btn-gold" type="submit">Continue</button></form>
<p class="authsmall" id="wmail"></p></div></main>''' + footer())
    trs = "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td><td>{E(c)}</td></tr>" for a, b, c in PRIVACY_ROWS)
    privacy = (topbar("") + phero("Privacy", "What we keep,", "and why", "Silicon Atlas asks for as little as it can. This page lists all of it.")
               + f'''<main class="band"><div class="band-in"><div class="tw"><table class="tight"><tr><th>What</th><th>Where it comes from</th><th>Used for</th></tr>{trs}</table></div>
<h3>Never collected</h3><ul><li>Passwords (Google handles sign-in) and Google access tokens.</li><li>Contacts, files, location or anything else from your Google account: only name, e-mail and picture are requested.</li><li>Advertising or tracking cookies. The only cookies are the sign-in session and a once-a-day marker.</li></ul>
<h3>Who can see it</h3><p>Only the site owner, Shashank Nadig M, sees the reader list. It is not sold, shared or used for advertising.</p>
<h3>Where it is stored</h3><p>In a Cloudflare D1 database used only by this site. Sign-in sessions are stored as one-way hashes.</p>
<h3>Your choices</h3><ul><li>Change your name or designation: My Atlas, Account, Edit.</li><li>Delete everything: My Atlas, Account, Delete my account and data. It is erased at once.</li><li>Questions: open an issue at <a href="https://github.com/snmcgs03/silicon-atlas/issues">github.com/snmcgs03/silicon-atlas/issues</a>.</li></ul>
<p class="small">Last updated: 23 December 2026.</p></div></main>''' + footer())
    admin = (topbar("") + phero("Owner", "Readers", "dashboard", "Counts and the reader list. Visible only to the e-mail addresses set as owner.")
             + '<main class="band"><div class="band-in adm" id="adm"><p>Loading&#8230;</p></div></main>' + footer())
    return {
        "login.html": page("Silicon Atlas · Sign in", "Sign in to Silicon Atlas, the executable chip-design book.", CSS + login, css, LOGIN_JS, "login.html"),
        "welcome.html": page("Silicon Atlas · Welcome", "Finish signing in to Silicon Atlas.", CSS + welcome, css, WELCOME_JS, "welcome.html"),
        "privacy.html": page("Silicon Atlas · Privacy", "What Silicon Atlas keeps about readers and why.", privacy, css, "", "privacy.html"),
        "admin.html": page("Silicon Atlas · Readers", "Owner dashboard.", CSS + admin, css, ADMIN_JS, "admin.html"),
    }
