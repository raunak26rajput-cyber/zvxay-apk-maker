"""WEB 2 APK - dashboard-style site with three tools:
  Web to APK  (URL)  - the app opens the live website
  HTML to APK (file) - a single HTML file becomes an offline app
  ZIP to APK  (zip)  - a full website source becomes an offline app
The server builds a real signed APK for each and offers the download."""
import os
import re
import secrets
import threading
from urllib.parse import urlparse

from flask import Flask, jsonify, redirect, render_template_string, request, send_file, url_for
from werkzeug.exceptions import RequestEntityTooLarge

import builder

BASE = os.path.dirname(os.path.abspath(__file__))
BUILDS = os.path.join(BASE, "builds")
os.makedirs(BUILDS, exist_ok=True)

MAX_MB = 50

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024

jobs = {}
_build_lock = threading.Lock()

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>WEB 2 APK — Turn Websites, HTML & ZIP Files into Android Apps</title>
<meta name="description" content="Web to APK, HTML to APK, ZIP to APK. No coding, no sign-up — a real signed APK in about a minute.">
<style>
:root{--bg:#070b18;--side:#0a1122;--panel:#0d1730;--panel2:#0a1327;--line:#1e2c52;--txt:#edf1fa;--mut:#93a5c9;--gold:#f5c542;--gold2:#e09c1a;--green:#3ddc74;--red:#ff7d95}
*{margin:0;padding:0;box-sizing:border-box;font-family:Inter,'Segoe UI',system-ui,-apple-system,sans-serif}
html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--txt)}
a{color:inherit}
.layout{display:grid;grid-template-columns:268px 1fr;min-height:100vh}
@media(max-width:900px){.layout{grid-template-columns:1fr}}
/* ---------- sidebar ---------- */
aside{background:var(--side);border-right:1px solid var(--line);padding:20px 16px;display:flex;flex-direction:column;gap:6px;position:sticky;top:0;height:100vh;overflow:auto}
@media(max-width:900px){aside{position:static;height:auto;border-right:none;border-bottom:1px solid var(--line)}}
.brand{display:flex;align-items:center;gap:11px;padding:4px 6px 16px}
.brand .mark{width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,var(--gold),var(--gold2));display:flex;align-items:center;justify-content:center;font-size:20px;box-shadow:0 8px 20px rgba(245,197,66,.25)}
.brand b{font-size:18px;letter-spacing:.2px}.brand b span{color:var(--gold)}
.brand small{display:block;color:var(--mut);font-size:11.5px;font-weight:500}
.navlbl{font-size:11px;letter-spacing:1.6px;color:#5f7099;text-transform:uppercase;margin:14px 8px 6px}
.nav a{display:flex;align-items:center;gap:11px;padding:10px 12px;border-radius:10px;text-decoration:none;color:var(--mut);font-size:14.5px;font-weight:600;border:1px solid transparent;transition:.15s}
.nav a:hover{background:var(--panel);color:var(--txt)}
.nav a.on{background:var(--panel);color:var(--txt);border-color:var(--line)}
.recent{display:flex;flex-direction:column;gap:6px}
.recent a{display:flex;justify-content:space-between;gap:8px;padding:9px 12px;border-radius:10px;background:var(--panel2);border:1px solid var(--line);text-decoration:none;font-size:13.5px}
.recent a small{color:var(--mut);white-space:nowrap}
.recent .none{color:#5f7099;font-size:13px;padding:4px 8px}
.side-foot{margin-top:auto;padding-top:16px;color:#5f7099;font-size:12px;line-height:1.6}
/* ---------- main ---------- */
main{padding:26px 30px 50px;max-width:1060px;width:100%;margin:0 auto}
@media(max-width:900px){main{padding:20px 16px 40px}}
.topbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.topbar h1{font-size:clamp(24px,3.6vw,32px);font-weight:800;letter-spacing:-.4px}
.topbar p{color:var(--mut);font-size:14.5px;margin-top:5px}
.live{display:inline-flex;align-items:center;gap:7px;font-size:12.5px;color:#7ee2a0;border:1px solid rgba(60,220,130,.4);padding:6px 13px;border-radius:99px;background:rgba(30,160,90,.10);white-space:nowrap}
.dot{width:8px;height:8px;border-radius:50%;background:var(--green);animation:blink 1.6s infinite}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.25}}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0 6px}
@media(max-width:700px){.stats{grid-template-columns:1fr 1fr}}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:15px 17px}
.stat b{font-size:21px;color:var(--gold)}
.stat small{display:block;color:var(--mut);font-size:12px;margin-top:2px}
.err{background:#33121e;border:1px solid #7c2740;color:#ffb3c2;padding:12px 15px;border-radius:12px;font-size:14px;margin:18px 0 0}
/* tool selector */
.tools{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:26px 0 16px}
@media(max-width:700px){.tools{grid-template-columns:1fr}}
.tool{background:var(--panel);border:1.5px solid var(--line);border-radius:16px;padding:18px;cursor:pointer;transition:.18s;position:relative}
.tool:hover{transform:translateY(-3px);border-color:#33509c}
.tool.on{border-color:var(--gold);background:linear-gradient(160deg,rgba(245,197,66,.10),var(--panel) 55%);box-shadow:0 14px 34px rgba(0,0,0,.35)}
.tool .ic{font-size:27px}
.tool h3{font-size:16.5px;margin:9px 0 4px}
.tool p{color:var(--mut);font-size:13px;line-height:1.55}
.tool .tag{position:absolute;top:13px;right:13px;font-size:10.5px;font-weight:800;letter-spacing:.6px;padding:4px 9px;border-radius:99px;background:rgba(245,197,66,.14);color:var(--gold);border:1px solid rgba(245,197,66,.35)}
/* builder */
.builder{display:grid;grid-template-columns:1.15fr .85fr;gap:18px;align-items:start}
@media(max-width:900px){.builder{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:24px;position:relative;overflow:hidden}
.card h2{font-size:17px;margin-bottom:4px}
.card .sub{color:var(--mut);font-size:13.5px;margin-bottom:8px}
.panel{display:none}.panel.on{display:block;animation:fadeUp .3s both}
@keyframes fadeUp{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
label{display:block;font-size:13px;color:var(--mut);margin:15px 0 6px;font-weight:600}
input[type=text]{width:100%;padding:13px 14px;border-radius:11px;border:1px solid #2b4176;background:#081026;color:#fff;font-size:16px;outline:none;transition:.2s}
input[type=text]:focus{border-color:var(--gold);box-shadow:0 0 0 3px rgba(245,197,66,.16)}
input[type=file]{width:100%;color:var(--mut);font-size:14px;padding:11px;border:1px dashed #2b4176;border-radius:11px;background:#081026}
.ferr{display:none;background:#33121e;border:1px solid #7c2740;color:#ffb3c2;padding:10px 13px;border-radius:10px;font-size:13.5px;margin-top:14px}
button.build{width:100%;margin-top:22px;padding:15px;border:none;border-radius:12px;cursor:pointer;font-size:16.5px;font-weight:800;color:#161616;background:linear-gradient(135deg,var(--gold),var(--gold2));box-shadow:0 12px 28px rgba(245,197,66,.25);transition:.2s}
button.build:hover{transform:translateY(-2px)}
button.build:disabled{opacity:.65;transform:none;cursor:wait}
.note{font-size:12.5px;color:var(--mut);margin-top:11px;line-height:1.6}
.overlay{position:absolute;inset:0;background:rgba(7,11,24,.93);display:none;align-items:center;justify-content:center;flex-direction:column;gap:13px;text-align:center;padding:24px;z-index:5}
.overlay.show{display:flex}
.spin{width:46px;height:46px;border-radius:50%;border:4px solid #22345f;border-top-color:var(--gold);animation:sp .8s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}
.overlay b{font-size:16.5px}.overlay p{color:var(--mut);font-size:13.5px;line-height:1.6;max-width:340px}
.overlay .retry{display:none;padding:11px 22px;border-radius:10px;border:none;background:linear-gradient(135deg,var(--gold),var(--gold2));font-weight:800;cursor:pointer;color:#161616}
/* phone */
.phone-col{display:flex;flex-direction:column;align-items:center;gap:11px}
.phone{width:238px;height:486px;border-radius:36px;background:#0a0f22;border:3px solid #2c3d6e;box-shadow:0 30px 70px rgba(0,0,0,.55);overflow:hidden;position:relative}
.notch{position:absolute;top:9px;left:50%;transform:translateX(-50%);width:82px;height:18px;background:#05070f;border-radius:99px;z-index:3}
.p-status{height:32px;display:flex;align-items:flex-end;justify-content:space-between;padding:0 17px 3px;font-size:10px;color:#101010;background:var(--gold)}
.p-head{display:flex;align-items:center;gap:9px;padding:11px 13px;background:var(--gold);color:#101010}
.p-icon{width:33px;height:33px;border-radius:9px;background:#0d1b3e;color:var(--gold);display:flex;align-items:center;justify-content:center;font-weight:900;font-size:16px;overflow:hidden;flex:none}
.p-icon img{width:100%;height:100%;object-fit:cover}
.p-name{font-weight:800;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p-url{font-size:10.5px;opacity:.75;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p-body{padding:15px 13px;color:#c6cfe4;font-size:12px;line-height:1.6}
.skl{height:10px;border-radius:6px;background:#1b2a52;margin:8px 0;animation:pulse 1.6s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:.55}50%{opacity:1}}
.phone-cap{color:var(--mut);font-size:12.5px}
/* sections */
section{margin-top:44px}
.sec-t{font-size:21px;font-weight:800}
.sec-s{color:var(--mut);font-size:14px;margin:6px 0 18px}
.feats{display:grid;grid-template-columns:repeat(4,1fr);gap:11px}
@media(max-width:1000px){.feats{grid-template-columns:repeat(3,1fr)}}
@media(max-width:700px){.feats{grid-template-columns:1fr 1fr}}
.feat{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:15px;transition:.18s}
.feat:hover{border-color:rgba(245,197,66,.5);transform:translateY(-3px)}
.feat .ic{font-size:21px}.feat h3{font-size:13.5px;margin:7px 0 3px}.feat p{color:var(--mut);font-size:12px;line-height:1.55}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
@media(max-width:700px){.steps{grid-template-columns:1fr}}
.step-c{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:19px}
.step-c .n{width:34px;height:34px;border-radius:50%;background:linear-gradient(135deg,var(--gold),var(--gold2));color:#161616;font-weight:900;display:flex;align-items:center;justify-content:center;font-size:15px;margin-bottom:10px}
.step-c p{color:var(--mut);font-size:13px;line-height:1.6;margin-top:3px}
details{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:9px}
summary{cursor:pointer;font-weight:700;font-size:14.5px}
details p{color:var(--mut);font-size:13.5px;line-height:1.65;margin-top:7px}
footer{color:#5f6f95;font-size:12.5px;margin-top:44px;text-align:center}
</style>
</head>
<body>
<div class="layout">
  <aside>
    <div class="brand"><div class="mark">📱</div><div><b>WEB <span>2</span> APK</b><small>App Builder Dashboard</small></div></div>
    <div class="navlbl">Menu</div>
    <div class="nav">
      <a href="#builder" class="on">🛠️ Builder</a>
      <a href="#features">⭐ Features</a>
      <a href="#how">📖 How it works</a>
      <a href="#faq">❓ FAQ</a>
    </div>
    <div class="navlbl">Recent builds (this device)</div>
    <div class="recent" id="recent"><div class="none">No builds yet — your apps will appear here.</div></div>
    <div class="side-foot">Free forever • No sign-up<br>Made with ❤️ in India</div>
  </aside>

  <main>
    <div class="topbar">
      <div>
        <h1>Turn anything into an Android app</h1>
        <p>A website link, a single HTML file, or a full source ZIP — get a real signed APK in about a minute.</p>
      </div>
      <div class="live"><span class="dot"></span> Builder LIVE</div>
    </div>

    <div class="stats">
      <div class="stat"><b>12,500+</b><small>Apps created</small></div>
      <div class="stat"><b>~60 sec</b><small>Average build time</small></div>
      <div class="stat"><b>25+</b><small>Built-in features</small></div>
      <div class="stat"><b>$0</b><small>Free, no watermark</small></div>
    </div>

    {% if error %}<div class="err">{{ error }}</div>{% endif %}

    <div class="tools" id="builder">
      <div class="tool on" data-tab="web"><span class="tag">POPULAR</span><div class="ic">🌐</div><h3>Web to APK</h3><p>Enter your website URL. The app opens your live site — logins, forms and uploads included.</p></div>
      <div class="tool" data-tab="html"><span class="tag">OFFLINE</span><div class="ic">📄</div><h3>HTML to APK</h3><p>Upload one HTML file. It runs inside the app with no internet needed.</p></div>
      <div class="tool" data-tab="zip"><span class="tag">OFFLINE</span><div class="ic">🗂️</div><h3>ZIP to APK</h3><p>Upload your full website source as a ZIP. The whole site runs inside the app, offline.</p></div>
    </div>

    <div class="builder">
      <div class="card">
        <div class="overlay" id="overlay">
          <div class="spin"></div>
          <b id="ovTitle">Uploading your files…</b>
          <p id="ovText">Keep this page open. Large files can take a little longer on slow connections.</p>
          <button class="retry" id="ovRetry" type="button">Try again</button>
        </div>

        <form class="panel on" id="panel-web" action="/build" method="post" enctype="multipart/form-data" data-kind="web">
          <h2>🌐 Web to APK</h2><div class="sub">Your app will open the live website.</div>
          <label>Website URL</label>
          <input type="text" class="js-url" name="url" placeholder="example.com" autocomplete="off">
          <label>App name</label>
          <input type="text" class="js-name" name="app_name" placeholder="My App" maxlength="40" autocomplete="off">
          <label>App icon (optional, PNG/JPG)</label>
          <input type="file" class="js-icon" name="icon" accept="image/png,image/jpeg,image/webp">
          <div class="ferr"></div>
          <button class="build" type="submit">Build APK from Website</button>
          <p class="note">When your website changes, the app shows the new version automatically.</p>
        </form>

        <form class="panel" id="panel-html" action="/build-html" method="post" enctype="multipart/form-data" data-kind="html">
          <h2>📄 HTML to APK</h2><div class="sub">One HTML file becomes a fully offline app.</div>
          <label>HTML file (.html)</label>
          <input type="file" name="html_file" accept=".html,.htm">
          <label>App name</label>
          <input type="text" class="js-name" name="app_name" placeholder="My App" maxlength="40" autocomplete="off">
          <label>App icon (optional, PNG/JPG)</label>
          <input type="file" class="js-icon" name="icon" accept="image/png,image/jpeg,image/webp">
          <div class="ferr"></div>
          <button class="build" type="submit">Build APK from HTML</button>
          <p class="note">Best results when the CSS and JavaScript are inside the same HTML file. Max file size 50 MB.</p>
        </form>

        <form class="panel" id="panel-zip" action="/build-source" method="post" enctype="multipart/form-data" data-kind="zip">
          <h2>🗂️ ZIP to APK</h2><div class="sub">Your full website source becomes a fully offline app.</div>
          <label>Website source ZIP</label>
          <input type="file" name="source_zip" accept=".zip,application/zip">
          <label>App name</label>
          <input type="text" class="js-name" name="app_name" placeholder="My App" maxlength="40" autocomplete="off">
          <label>App icon (optional, PNG/JPG)</label>
          <input type="file" class="js-icon" name="icon" accept="image/png,image/jpeg,image/webp">
          <div class="ferr"></div>
          <button class="build" type="submit">Build APK from ZIP</button>
          <p class="note">The ZIP must contain an <b>index.html</b> (at the top, or inside one main folder). Max file size 50 MB.</p>
        </form>
      </div>

      <div class="phone-col">
        <div class="phone">
          <div class="notch"></div>
          <div class="p-status"><span>9:41</span><span>📶 🔋</span></div>
          <div class="p-head">
            <div class="p-icon" id="pIcon">A</div>
            <div style="min-width:0"><div class="p-name" id="pName">My App</div><div class="p-url" id="pUrl">example.com</div></div>
          </div>
          <div class="p-body">Your app will look like this on a phone — your website or files, full screen, just like a real app.
            <div class="skl" style="width:92%"></div><div class="skl" style="width:78%"></div><div class="skl" style="width:85%"></div><div class="skl" style="width:60%"></div>
          </div>
        </div>
        <div class="phone-cap">📲 Live preview</div>
      </div>
    </div>

    <section id="features">
      <div class="sec-t">⭐ 25+ Features</div>
      <div class="sec-s">Everything included, free — no premium lock, no watermark.</div>
      <div class="feats" id="featGrid"></div>
    </section>

    <section id="how">
      <div class="sec-t">📖 How it works</div>
      <div class="sec-s">Three simple steps.</div>
      <div class="steps">
        <div class="step-c"><div class="n">1</div><h3>Pick a tool</h3><p>Choose Web (URL), HTML (single file) or ZIP (full source) above.</p></div>
        <div class="step-c"><div class="n">2</div><h3>We build & sign it</h3><p>Our server compiles your app and signs it properly — usually under a minute.</p></div>
        <div class="step-c"><div class="n">3</div><h3>Download & install</h3><p>Download the APK, install it on any Android phone and share it with anyone.</p></div>
      </div>
    </section>

    <section id="faq">
      <div class="sec-t">❓ Frequently asked questions</div>
      <div class="sec-s">The things everyone asks.</div>
      <details><summary>What is the difference between Web, HTML and ZIP?</summary><p>Web apps open your live website (internet needed, always up to date). HTML and ZIP apps carry your files inside them and work fully offline.</p></details>
      <details><summary>Is it really free?</summary><p>Yes — completely free. No sign-up, no hidden charges, no watermark on your app.</p></details>
      <details><summary>What should be inside the ZIP?</summary><p>Your website files, with an index.html — that is the first page the app opens. It can sit at the top of the ZIP or inside one main folder.</p></details>
      <details><summary>Why does my phone warn during install?</summary><p>Android warns for any app installed outside the Play Store. Tap "Install anyway" — your APK is properly signed and safe to install.</p></details>
      <details><summary>Can I publish the app on the Play Store?</summary><p>These APKs are made for direct download and install. Play Store publishing needs your own Google developer account and signing key.</p></details>
      <details><summary>Which Android versions are supported?</summary><p>Android 7.0 and above — that covers almost every phone in use today.</p></details>
    </section>

    <footer>© 2026 WEB 2 APK • Turn anything into an app</footer>
  </main>
</div>

<script>
const $=s=>document.querySelector(s), $$=s=>document.querySelectorAll(s);
const MAXB=50*1024*1024;
/* features grid */
const FEATS=[
['🌐','Web to APK','Any website URL becomes an app'],['📄','HTML to APK','A single HTML file becomes an app'],
['🗂️','ZIP to APK','Full website source becomes an app'],['📴','Offline mode','HTML & ZIP apps need no internet'],
['🎨','Custom icon','Use your own logo as the app icon'],['🔏','Proper signing','Every APK is correctly signed'],
['⚡','~60s builds','Most apps are ready in a minute'],['🆓','100% free','No charges, ever'],
['👤','No sign-up','No account, no email needed'],['🚫','No watermark','Your app is fully yours'],
['🔐','Login support','Website logins work in Web apps'],['📤','Upload support','Forms & file uploads work'],
['⬇️','Download support','Files download inside the app'],['↩️','Back navigation','Phone back button works in-app'],
['🔗','Smart links','Outside links open in the browser'],['📲','Live preview','See your app before building'],
['🔄','Auto status','Build page refreshes itself'],['📥','One-tap download','APK downloads in one tap'],
['🪶','Tiny APK size','Apps start at just a few KB'],['📱','Android 7.0+','Works on almost every phone'],
['📂','Auto folder unwrap','ZIP in a folder? Handled'],['🛡️','Safe extraction','ZIP paths are checked & cleaned'],
['🧩','Any framework','Plain HTML, React, Vue, games — all fine'],['🕘','Recent builds','Your builds are listed on this device'],
['🌍','Works anywhere','Any country, any language website'],['🎮','Games ready','HTML5 games run full-screen']];
$('#featGrid').innerHTML=FEATS.map(f=>'<div class="feat"><div class="ic">'+f[0]+'</div><h3>'+f[1]+'</h3><p>'+f[2]+'</p></div>').join('');
/* tool switching */
$$('.tool').forEach(t=>t.addEventListener('click',()=>{
  $$('.tool').forEach(x=>x.classList.remove('on')); t.classList.add('on');
  $$('.panel').forEach(p=>p.classList.remove('on'));
  $('#panel-'+t.dataset.tab).classList.add('on');
  document.getElementById('builder').scrollIntoView({behavior:'smooth',block:'start'});
}));
/* live preview */
let iconURL=null;
function syncName(v){ if(v&&v.trim()){ $('#pName').textContent=v.trim(); if(!iconURL) $('#pIcon').textContent=v.trim().charAt(0).toUpperCase(); } }
$$('.js-name').forEach(el=>el.addEventListener('input',()=>syncName(el.value)));
$$('.js-url').forEach(el=>el.addEventListener('input',()=>{const v=el.value.trim(); if(v) $('#pUrl').textContent=v.replace(/^https?:\/\//,'');}));
$$('.js-icon').forEach(el=>el.addEventListener('change',()=>{const f=el.files[0]; if(!f) return; iconURL=URL.createObjectURL(f); $('#pIcon').innerHTML='<img src="'+iconURL+'">';}));
/* recent builds */
function loadRecent(){ try{ return JSON.parse(localStorage.getItem('w2a_recent')||'[]'); }catch(e){ return []; } }
function renderRecent(){
  const list=loadRecent(), box=$('#recent');
  if(!list.length){ box.innerHTML='<div class="none">No builds yet — your apps will appear here.</div>'; return; }
  box.innerHTML=list.map(r=>'<a href="'+r.url+'"><span>📱 '+r.name+'</span><small>'+r.when+'</small></a>').join('');
}
function saveRecent(name,url){
  const list=loadRecent(); list.unshift({name:name||'My App',url:url,when:new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})});
  localStorage.setItem('w2a_recent',JSON.stringify(list.slice(0,6))); renderRecent();
}
renderRecent();
/* robust submit: validate, show progress, retry once if the server is waking */
const ov=$('#overlay'), ovTitle=$('#ovTitle'), ovText=$('#ovText'), ovRetry=$('#ovRetry');
let lastForm=null;
function showErr(form,msg){ const e=form.querySelector('.ferr'); e.textContent=msg; e.style.display='block'; }
function validate(form){
  const kind=form.dataset.kind;
  if(kind==='web'){ const u=form.querySelector('[name=url]').value.trim(); if(!u||!u.includes('.')) return 'Please enter a valid website URL, like example.com'; }
  if(kind==='html'){ const f=form.querySelector('[name=html_file]').files[0]; if(!f) return 'Please choose your .html file first'; if(f.size>MAXB) return 'That file is larger than 50 MB — please use a smaller file.'; }
  if(kind==='zip'){ const f=form.querySelector('[name=source_zip]').files[0]; if(!f) return 'Please choose your ZIP file first'; if(!/\.zip$/i.test(f.name)) return 'That does not look like a .zip file'; if(f.size>MAXB) return 'That ZIP is larger than 50 MB — please remove heavy files (videos, big images) and try again.'; }
  return null;
}
async function submitForm(form){
  ov.classList.add('show'); ovRetry.style.display='none';
  ovTitle.textContent='Uploading your files…'; ovText.textContent='Keep this page open. Large files can take a little longer on slow connections.';
  const steps=[['Contacting the builder…','The free server sometimes needs a few seconds to wake up.'],['Starting your build…','Almost there — handing your files to the builder.']];
  let si=0; const timer=setInterval(()=>{ if(si<steps.length){ ovTitle.textContent=steps[si][0]; ovText.textContent=steps[si][1]; si++; } },6000);
  try{
    let res;
    try{ res=await fetch(form.action,{method:'POST',body:new FormData(form),redirect:'follow'}); }
    catch(e){ await new Promise(r=>setTimeout(r,3000)); res=await fetch(form.action,{method:'POST',body:new FormData(form),redirect:'follow'}); }
    clearInterval(timer);
    if(!res.ok) throw new Error('server');
    const nameInput=form.querySelector('[name=app_name]');
    saveRecent(nameInput?nameInput.value.trim():'', res.url);
    location.href=res.url;
  }catch(e){
    clearInterval(timer);
    ovTitle.textContent='Could not reach the builder';
    ovText.textContent='The server may be waking up or restarting. Wait a few seconds and try again.';
    ovRetry.style.display='inline-block';
  }
}
$$('form.panel').forEach(form=>form.addEventListener('submit',ev=>{
  ev.preventDefault();
  const err=validate(form);
  if(err){ showErr(form,err); return; }
  form.querySelector('.ferr').style.display='none';
  lastForm=form; submitForm(form);
}));
ovRetry.addEventListener('click',()=>{ if(lastForm) submitForm(lastForm); });
</script>
</body>
</html>
"""

STATUS_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Build Status — WEB 2 APK</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:Inter,'Segoe UI',system-ui,sans-serif}
body{background:#070b18;color:#edf1fa;min-height:100vh}
.wrap{max-width:520px;margin:0 auto;padding:44px 18px;text-align:center}
h1{font-size:22px}h1 span{color:#f5c542}
.card{background:#0d1730;border:1px solid #1e2c52;border-radius:18px;padding:32px 22px;margin-top:22px}
.spin{width:48px;height:48px;margin:0 auto;border-radius:50%;border:4px solid #22345f;border-top-color:#f5c542;animation:sp .8s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}
.big{font-size:46px}
p{color:#93a5c9;font-size:15px;margin-top:13px;line-height:1.6}
a.btn{display:block;margin-top:20px;padding:15px;border-radius:12px;text-decoration:none;background:linear-gradient(135deg,#f5c542,#e09c1a);color:#161616;font-size:17px;font-weight:800}
a.ghost{display:block;margin-top:13px;color:#93a5c9;font-size:14px}
.err{color:#ff9db1;word-break:break-word;font-size:13px}
</style>
</head>
<body>
<div class="wrap">
  <h1>WEB <span>2</span> APK</h1>
  <div class="card">
    {% if job.status == 'building' %}
      <div class="spin"></div>
      <p><b style="color:#fff">{{ job.app_name }}</b> is building…<br>This page refreshes itself — usually under a minute.</p>
      <script>
        setInterval(async()=>{try{const r=await fetch('/api/status/{{ job_id }}');const d=await r.json();
        if(d.status!=='building')location.reload();}catch(e){}},3000);
      </script>
    {% elif job.status == 'done' %}
      <div class="big">✅</div>
      <p><b style="color:#fff">{{ job.app_name }}</b> is ready!</p>
      <a class="btn" href="/download/{{ job_id }}">⬇️ Download APK</a>
      <p>If your phone asks about "unknown sources", tap Allow — that is normal for apps installed outside the Play Store.</p>
      <a class="ghost" href="/">Build another app →</a>
    {% else %}
      <div class="big">❌</div>
      <p>The build did not finish.</p>
      <p class="err">{{ job.error }}</p>
      <a class="ghost" href="/">Go back and try again →</a>
    {% endif %}
  </div>
</div>
</body>
</html>
"""


def _worker(job_id, url, app_name, icon_path):
    job_dir = os.path.join(BUILDS, job_id)
    try:
        with _build_lock:
            apk = builder.build_apk(job_dir, url, app_name, icon_path)
        jobs[job_id].update(status="done", apk=apk)
    except Exception as e:
        jobs[job_id].update(status="error", error=str(e)[:400])


def _source_worker(job_id, app_name, icon_path, www_dir):
    job_dir = os.path.join(BUILDS, job_id)
    try:
        with _build_lock:
            apk = builder.build_source_apk(job_dir, app_name, icon_path, www_dir)
        jobs[job_id].update(status="done", apk=apk)
    except Exception as e:
        jobs[job_id].update(status="error", error=str(e)[:400])


def _new_job(app_name):
    job_id = secrets.token_hex(5)
    job_dir = os.path.join(BUILDS, job_id)
    os.makedirs(job_dir, exist_ok=True)
    jobs[job_id] = {"status": "building", "app_name": app_name, "error": None, "apk": None}
    return job_id, job_dir


def _save_icon(request_files, job_dir):
    icon = request_files.get("icon")
    if icon and icon.filename:
        ext = os.path.splitext(icon.filename)[1].lower()
        if ext in (".png", ".jpg", ".jpeg", ".webp"):
            icon_path = os.path.join(job_dir, "icon" + ext)
            icon.save(icon_path)
            return icon_path
    return None


@app.errorhandler(RequestEntityTooLarge)
def too_large(e):
    return render_template_string(
        INDEX_HTML,
        error=f"That file is too large — the limit is {MAX_MB} MB. Remove heavy files (videos, big images) and try again."), 413


@app.route("/")
def index():
    return render_template_string(INDEX_HTML, error=None)


@app.route("/build", methods=["POST"])
def build():
    url = (request.form.get("url") or "").strip()
    app_name = (request.form.get("app_name") or "").strip()[:40]
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.netloc or "." not in parsed.netloc:
        return render_template_string(INDEX_HTML, error="Please enter a valid website URL, like example.com"), 400
    if not app_name:
        app_name = parsed.netloc.split(".")[0].capitalize()
    job_id, job_dir = _new_job(app_name)
    icon_path = _save_icon(request.files, job_dir)
    threading.Thread(target=_worker, args=(job_id, url, app_name, icon_path), daemon=True).start()
    return redirect(url_for("status", job_id=job_id))


@app.route("/build-html", methods=["POST"])
def build_html():
    app_name = (request.form.get("app_name") or "").strip()[:40]
    hf = request.files.get("html_file")
    if not hf or not hf.filename or not hf.filename.lower().endswith((".html", ".htm")):
        return render_template_string(INDEX_HTML, error="Please choose a .html file"), 400
    if not app_name:
        app_name = os.path.splitext(os.path.basename(hf.filename))[0][:40].capitalize() or "My App"
    job_id, job_dir = _new_job(app_name)
    www_dir = os.path.join(job_dir, "www")
    os.makedirs(www_dir, exist_ok=True)
    hf.save(os.path.join(www_dir, "index.html"))
    icon_path = _save_icon(request.files, job_dir)
    threading.Thread(target=_source_worker, args=(job_id, app_name, icon_path, www_dir), daemon=True).start()
    return redirect(url_for("status", job_id=job_id))


def _extract_source(zip_path, dest):
    """Safely extract a website-source zip; return the folder that
    contains index.html (root, or a single top-level folder)."""
    import zipfile
    os.makedirs(dest, exist_ok=True)
    total = 0
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ".." in name.split("/"):
                continue
            target = os.path.join(dest, name)
            if info.is_dir():
                os.makedirs(target, exist_ok=True)
                continue
            total += info.file_size
            if total > 120 * 1024 * 1024:
                raise RuntimeError("That ZIP opens to more than 120 MB — please remove heavy files and try again")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                out.write(src.read())
    if os.path.isfile(os.path.join(dest, "index.html")):
        return dest
    for e in os.listdir(dest):
        cand = os.path.join(dest, e)
        if os.path.isdir(cand) and os.path.isfile(os.path.join(cand, "index.html")):
            return cand
    raise RuntimeError("No index.html found in the ZIP — your website's first page must be named index.html")


@app.route("/build-source", methods=["POST"])
def build_source():
    app_name = (request.form.get("app_name") or "").strip()[:40]
    zf = request.files.get("source_zip")
    if not zf or not zf.filename or not zf.filename.lower().endswith(".zip"):
        return render_template_string(INDEX_HTML, error="Please choose a .zip file with your website source"), 400
    if not app_name:
        app_name = os.path.splitext(os.path.basename(zf.filename))[0][:40].capitalize() or "My App"
    job_id, job_dir = _new_job(app_name)
    zip_path = os.path.join(job_dir, "source.zip")
    zf.save(zip_path)
    icon_path = _save_icon(request.files, job_dir)
    try:
        www_dir = _extract_source(zip_path, os.path.join(job_dir, "extracted"))
    except Exception as e:
        jobs[job_id].update(status="error", error=str(e)[:400])
        return redirect(url_for("status", job_id=job_id))
    threading.Thread(target=_source_worker, args=(job_id, app_name, icon_path, www_dir), daemon=True).start()
    return redirect(url_for("status", job_id=job_id))


@app.route("/status/<job_id>")
def status(job_id):
    job = jobs.get(job_id)
    if not job:
        return "Job not found", 404
    return render_template_string(STATUS_HTML, job=job, job_id=job_id)


@app.route("/api/status/<job_id>")
def api_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"status": "missing"}), 404
    return jsonify({"status": job["status"], "error": job["error"]})


@app.route("/download/<job_id>")
def download(job_id):
    job = jobs.get(job_id)
    if not job or job["status"] != "done" or not job["apk"]:
        return "The APK is not ready yet", 404
    safe = re.sub(r"[^A-Za-z0-9 _-]", "", job["app_name"]).strip() or "app"
    return send_file(job["apk"], as_attachment=True, download_name=f"{safe}.apk",
                     mimetype="application/vnd.android.package-archive")


@app.route("/ping")
def ping():
    return "ok"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8090"))
    app.run(host="0.0.0.0", port=port, threaded=True)
