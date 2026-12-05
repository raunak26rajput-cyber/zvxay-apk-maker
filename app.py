"""ZVXAY APK Maker - Flask site with three tools:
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

import builder

BASE = os.path.dirname(os.path.abspath(__file__))
BUILDS = os.path.join(BASE, "builds")
os.makedirs(BUILDS, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # uploads up to 25 MB

jobs = {}
_build_lock = threading.Lock()

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>WEB 2 APK — Website, HTML aur ZIP se Android App Banao</title>
<meta name="description" content="Web to APK, HTML to APK, ZIP to APK — bina coding, bilkul free, asal signed APK.">
<style>
:root{--gold:#f5c542;--gold2:#e09c1a;--bg:#05081a;--card:rgba(15,26,56,.78);--line:rgba(96,128,220,.30);--txt:#eef1fa;--mut:#9fb0d0;--acc:#f5c542}
*{margin:0;padding:0;box-sizing:border-box;font-family:'Segoe UI',system-ui,-apple-system,sans-serif}
html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--txt);overflow-x:hidden}
.bgfx{position:fixed;inset:0;z-index:-3;background:
 radial-gradient(760px 460px at 12% -5%,rgba(59,98,255,.38),transparent 60%),
 radial-gradient(860px 540px at 92% 8%,rgba(245,197,66,.20),transparent 60%),
 radial-gradient(1000px 640px at 50% 115%,rgba(147,51,234,.24),transparent 62%),#05081a}
.grid{position:fixed;inset:0;z-index:-2;opacity:.16;background-image:linear-gradient(rgba(120,150,255,.25) 1px,transparent 1px),linear-gradient(90deg,rgba(120,150,255,.25) 1px,transparent 1px);background-size:44px 44px;mask-image:radial-gradient(ellipse 90% 60% at 50% 0%,#000 30%,transparent 75%)}
.blob{position:fixed;border-radius:50%;filter:blur(80px);opacity:.45;z-index:-1;animation:drift 15s ease-in-out infinite alternate}
.b1{width:360px;height:360px;background:#274bdb;top:-90px;left:-70px}.b2{width:320px;height:320px;background:#8a5a00;bottom:-100px;right:-50px;animation-delay:-6s}.b3{width:230px;height:230px;background:#5b21b6;top:48%;left:62%;animation-delay:-11s}
@keyframes drift{from{transform:translate(0,0) scale(1)}to{transform:translate(56px,40px) scale(1.14)}}
.wrap{max-width:1120px;margin:0 auto;padding:0 18px}
nav{position:sticky;top:0;z-index:50;display:flex;align-items:center;justify-content:space-between;padding:14px 18px;margin:0 -18px;background:rgba(5,8,26,.72);backdrop-filter:blur(14px);border-bottom:1px solid rgba(96,128,220,.18)}
.logo{font-weight:900;font-size:21px;letter-spacing:.3px}.logo span{color:var(--gold)}
.live{display:inline-flex;align-items:center;gap:7px;font-size:12.5px;color:#7ee2a0;border:1px solid rgba(60,220,130,.4);padding:5px 12px;border-radius:99px;background:rgba(30,160,90,.10)}
.dot{width:8px;height:8px;border-radius:50%;background:#3ddc74;animation:blink 1.6s infinite}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.25}}
.hero{text-align:center;padding:44px 0 6px}
.badge{display:inline-block;padding:7px 16px;border:1px solid var(--line);border-radius:99px;font-size:12.5px;color:var(--gold);background:rgba(245,197,66,.07);animation:fadeDown .7s both}
h1{font-size:clamp(34px,6.4vw,58px);line-height:1.1;margin:18px 0 12px;font-weight:900;letter-spacing:-.5px;animation:fadeDown .7s .07s both}
.grad{background:linear-gradient(92deg,var(--gold),#ffe98a 30%,#ff9d5c 55%,var(--gold) 85%);background-size:220% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shine 5s linear infinite}
@keyframes shine{to{background-position:220% 0}}
.hero p{color:var(--mut);font-size:clamp(15px,2.4vw,18px);max-width:640px;margin:0 auto;animation:fadeDown .7s .14s both}
@keyframes fadeDown{from{opacity:0;transform:translateY(-14px)}to{opacity:1;transform:none}}
.stats{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin:28px 0 4px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:15px;padding:13px 22px;min-width:132px;backdrop-filter:blur(8px)}
.stat b{font-size:22px;color:var(--gold);display:block}
.stat small{color:var(--mut);font-size:12px}
.marquee{overflow:hidden;margin:30px 0 4px;border-top:1px solid rgba(96,128,220,.2);border-bottom:1px solid rgba(96,128,220,.2);padding:11px 0;mask-image:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent)}
.mq{display:flex;gap:38px;white-space:nowrap;width:max-content;animation:mq 22s linear infinite;color:#7286ad;font-weight:800;letter-spacing:2.5px;font-size:13px}
@keyframes mq{to{transform:translateX(-50%)}}
.builder{display:grid;grid-template-columns:1.18fr .82fr;gap:24px;margin:26px 0 8px;align-items:start}
@media(max-width:860px){.builder{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:26px;backdrop-filter:blur(12px);box-shadow:0 30px 70px rgba(0,0,0,.5);position:relative}
.card::before{content:'';position:absolute;inset:0;border-radius:22px;padding:1px;background:linear-gradient(140deg,rgba(245,197,66,.65),transparent 35%,transparent 65%,rgba(96,128,220,.5));-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;pointer-events:none}
.tabs{display:flex;gap:8px;background:rgba(6,11,28,.85);border:1px solid #22345f;border-radius:14px;padding:6px;margin-bottom:20px}
.tab{flex:1;text-align:center;padding:12px 4px;border-radius:10px;cursor:pointer;font-weight:800;font-size:14.5px;color:var(--mut);transition:.2s;border:1px solid transparent}
.tab small{display:block;font-weight:600;font-size:11px;margin-top:2px;opacity:.85}
.tab.on{background:linear-gradient(135deg,var(--gold),var(--gold2));color:#161616;box-shadow:0 8px 22px rgba(245,197,66,.3)}
.panel{display:none}.panel.on{display:block;animation:fadeUp .35s both}
@keyframes fadeUp{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
label{display:block;font-size:13px;color:var(--mut);margin:15px 0 6px}
input[type=text]{width:100%;padding:13px 14px;border-radius:11px;border:1px solid #2b4176;background:rgba(7,13,30,.88);color:#fff;font-size:16px;outline:none;transition:.2s}
input[type=text]:focus{border-color:var(--acc);box-shadow:0 0 0 3px rgba(245,197,66,.18)}
input[type=file]{width:100%;color:var(--mut);font-size:14px}
.swatches{display:flex;gap:9px}.sw{width:32px;height:32px;border-radius:50%;cursor:pointer;border:2px solid transparent;transition:.15s}
.sw.on{border-color:#fff;transform:scale(1.14)}
button.build{width:100%;margin-top:24px;padding:16px;border:none;border-radius:13px;cursor:pointer;font-size:17px;font-weight:800;color:#161616;background:linear-gradient(135deg,var(--gold),var(--gold2));box-shadow:0 14px 32px rgba(245,197,66,.30);transition:.2s}
button.build:hover{transform:translateY(-2px);box-shadow:0 20px 42px rgba(245,197,66,.42)}
.err{background:#3d1420;border:1px solid #7c2740;color:#ffb3c2;padding:11px 14px;border-radius:10px;font-size:14px;margin-bottom:12px}
.note{font-size:12.5px;color:var(--mut);margin-top:10px;line-height:1.6}
.phone-col{display:flex;flex-direction:column;align-items:center;gap:12px;position:relative}
.phone{width:252px;height:514px;border-radius:38px;background:#0a0f22;border:3px solid #2c3d6e;box-shadow:0 34px 80px rgba(0,0,0,.65);overflow:hidden;position:relative;animation:floaty 5.5s ease-in-out infinite}
@keyframes floaty{0%,100%{transform:translateY(0)}50%{transform:translateY(-11px)}}
.notch{position:absolute;top:9px;left:50%;transform:translateX(-50%);width:86px;height:19px;background:#05070f;border-radius:99px;z-index:3}
.p-status{height:34px;display:flex;align-items:flex-end;justify-content:space-between;padding:0 18px 3px;font-size:10.5px;color:#101010;background:var(--acc);transition:background .25s}
.p-head{display:flex;align-items:center;gap:9px;padding:11px 13px;background:var(--acc);transition:background .25s;color:#101010}
.p-icon{width:34px;height:34px;border-radius:9px;background:#0d1b3e;color:var(--gold);display:flex;align-items:center;justify-content:center;font-weight:900;font-size:17px;overflow:hidden;flex:none}
.p-icon img{width:100%;height:100%;object-fit:cover}
.p-name{font-weight:800;font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p-url{font-size:11px;opacity:.75;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p-body{padding:16px 14px;color:#c6cfe4;font-size:12.5px;line-height:1.65}
.skl{height:11px;border-radius:6px;background:#1b2a52;margin:9px 0;animation:pulse 1.6s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:.55}50%{opacity:1}}
.chip{position:absolute;padding:8px 13px;border-radius:99px;font-size:12px;font-weight:700;background:rgba(13,24,54,.92);border:1px solid var(--line);backdrop-filter:blur(6px);animation:floaty 6s ease-in-out infinite;z-index:4}
.chip.c1{top:36px;left:-6px}.chip.c2{bottom:88px;right:-8px;animation-delay:-3s}
.phone-cap{color:var(--mut);font-size:12.5px}
section{padding:40px 0 4px}
.sec-t{font-size:25px;font-weight:900;text-align:center}
.sec-s{color:var(--mut);text-align:center;font-size:14.5px;margin:8px 0 24px}
.feats{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
@media(max-width:860px){.feats{grid-template-columns:1fr 1fr}}
@media(max-width:540px){.feats{grid-template-columns:1fr}}
.feat{background:var(--card);border:1px solid var(--line);border-radius:17px;padding:20px;transition:.25s}
.feat:hover{transform:translateY(-6px);border-color:rgba(245,197,66,.55);box-shadow:0 20px 44px rgba(0,0,0,.45)}
.feat .ic{font-size:26px}.feat h3{font-size:15.5px;margin:10px 0 5px}.feat p{color:var(--mut);font-size:13.5px;line-height:1.65}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
@media(max-width:860px){.steps{grid-template-columns:1fr}}
.step-c{background:var(--card);border:1px solid var(--line);border-radius:17px;padding:22px;text-align:center}
.step-c .n{width:40px;height:40px;margin:0 auto 11px;border-radius:50%;background:linear-gradient(135deg,var(--gold),var(--gold2));color:#161616;font-weight:900;display:flex;align-items:center;justify-content:center;font-size:17px}
.step-c p{color:var(--mut);font-size:13.5px;line-height:1.65;margin-top:4px}
.faq{max-width:730px;margin:0 auto}
details{background:var(--card);border:1px solid var(--line);border-radius:13px;padding:15px 17px;margin-bottom:10px}
summary{cursor:pointer;font-weight:700;font-size:15px}
details p{color:var(--mut);font-size:14px;line-height:1.65;margin-top:8px}
footer{text-align:center;color:#5f6f95;font-size:12.5px;padding:36px 0 28px}
.reveal{opacity:0;transform:translateY(24px);transition:.7s}
.reveal.in{opacity:1;transform:none}
</style>
</head>
<body>
<div class="bgfx"></div><div class="grid"></div><div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div>
<div class="wrap">
  <nav>
    <div class="logo">WEB <span>2</span> APK</div>
    <div class="live"><span class="dot"></span> Builder LIVE</div>
  </nav>

  <div class="hero">
    <span class="badge">✨ 100% FREE • NO CODING • ASAL SIGNED APK</span>
    <h1>Website se <span class="grad">Android App</span><br>banao, bina coding</h1>
    <p>Teen tareeqe, ek hi site — website ka link do, HTML file do, ya poora source ZIP do. Server tumhara asal APK bana kar dega.</p>
    <div class="stats">
      <div class="stat"><b data-count="12500">0</b><small>Apps banayi gayi</small></div>
      <div class="stat"><b data-count="60">0</b><small>Sirf second me taiyaar</small></div>
      <div class="stat"><b>3</b><small>Tools — Web • HTML • ZIP</small></div>
      <div class="stat"><b>₹0</b><small>Hamesha free</small></div>
    </div>
  </div>

  <div class="marquee"><div class="mq" id="mq"></div></div>

  <div class="builder" id="builder">
    <div class="card">
      <div class="tabs">
        <div class="tab on" data-tab="web">🌐 Web<small>URL se APK</small></div>
        <div class="tab" data-tab="html">📄 HTML<small>File se APK</small></div>
        <div class="tab" data-tab="zip">🗂️ ZIP<small>Source se APK</small></div>
      </div>
      {% if error %}<div class="err">{{ error }}</div>{% endif %}

      <form class="panel on" id="panel-web" action="/build" method="post" enctype="multipart/form-data">
        <label>Website ka URL</label>
        <input type="text" class="js-url" name="url" placeholder="example.com" autocomplete="off">
        <label>App ka naam</label>
        <input type="text" class="js-name" name="app_name" placeholder="My App" maxlength="40" autocomplete="off">
        <label>App icon (optional, PNG/JPG)</label>
        <input type="file" class="js-icon" name="icon" accept="image/png,image/jpeg,image/webp">
        <label>App ka theme rang (preview)</label>
        <div class="swatches" id="swatches"></div>
        <button class="build" type="submit">🌐 Web se APK Banao</button>
        <p class="note">App khulte hi tumhari live website khulegi — website badalte hi app bhi badal jayegi.</p>
      </form>

      <form class="panel" id="panel-html" action="/build-html" method="post" enctype="multipart/form-data">
        <label>HTML file (.html)</label>
        <input type="file" name="html_file" accept=".html,.htm" required>
        <label>App ka naam</label>
        <input type="text" class="js-name" name="app_name" placeholder="My App" maxlength="40" autocomplete="off">
        <label>App icon (optional, PNG/JPG)</label>
        <input type="file" class="js-icon" name="icon" accept="image/png,image/jpeg,image/webp">
        <button class="build" type="submit">📄 HTML se APK Banao</button>
        <p class="note">Ek hi HTML file app ke andar chalegi — <b>offline</b>, bina internet. CSS/JS usi file ke andar ho to sabse best chalega.</p>
      </form>

      <form class="panel" id="panel-zip" action="/build-source" method="post" enctype="multipart/form-data">
        <label>Website source ka ZIP</label>
        <input type="file" name="source_zip" accept=".zip" required>
        <label>App ka naam</label>
        <input type="text" class="js-name" name="app_name" placeholder="My App" maxlength="40" autocomplete="off">
        <label>App icon (optional, PNG/JPG)</label>
        <input type="file" class="js-icon" name="icon" accept="image/png,image/jpeg,image/webp">
        <button class="build" type="submit">🗂️ ZIP se APK Banao</button>
        <p class="note">ZIP ke andar <b>index.html</b> hona chahiye. Poori website app ke andar chalegi — <b>offline</b>, bina internet.</p>
      </form>
    </div>

    <div class="phone-col">
      <div class="chip c1">🔏 Signed APK</div>
      <div class="chip c2">📴 Offline Ready</div>
      <div class="phone">
        <div class="notch"></div>
        <div class="p-status" id="pStatus"><span>9:41</span><span>📶 🔋</span></div>
        <div class="p-head" id="pHead">
          <div class="p-icon" id="pIcon">A</div>
          <div style="min-width:0"><div class="p-name" id="pName">My App</div><div class="p-url" id="pUrl">example.com</div></div>
        </div>
        <div class="p-body">App khulte hi tumhari website aise khulegi — login, upload, sab kuch bilkul website ki tarah chalega.
          <div class="skl" style="width:92%"></div><div class="skl" style="width:78%"></div><div class="skl" style="width:85%"></div><div class="skl" style="width:60%"></div>
        </div>
      </div>
      <div class="phone-cap">📲 Live preview — jaisa phone par dikhega</div>
    </div>
  </div>

  <section class="reveal">
    <div class="sec-t">⭐ Premium Features</div>
    <div class="sec-s">Teeno tools, full power ke saath</div>
    <div class="feats">
      <div class="feat"><div class="ic">⚡</div><h3>Super Fast Build</h3><p>Ek minute ke andar tumhari signed APK taiyaar — koi queue, koi intezaar nahi.</p></div>
      <div class="feat"><div class="ic">📴</div><h3>Offline Apps</h3><p>HTML aur ZIP wali apps bina internet ke chalti hain — poora source app ke andar.</p></div>
      <div class="feat"><div class="ic">🔐</div><h3>Login + Upload Ready</h3><p>Web wali app me website ka login, form, upload — sab kuch kaam karta hai.</p></div>
      <div class="feat"><div class="ic">🎨</div><h3>Apna Icon</h3><p>Khud ka icon lagao — app bilkul tumhari brand jaisi lagegi.</p></div>
      <div class="feat"><div class="ic">🔏</div><h3>Proper Signing</h3><p>Har APK sahi tareeqe se sign hoti hai — phone par seedha install ho jati hai.</p></div>
      <div class="feat"><div class="ic">🆓</div><h3>Bilkul Free</h3><p>Koi sign-up nahi, koi charge nahi, koi watermark nahi. Bas banao aur le jao.</p></div>
    </div>
  </section>

  <section class="reveal">
    <div class="sec-t">🛠️ Kaise Kaam Karta Hai</div>
    <div class="sec-s">Sirf 3 step</div>
    <div class="steps">
      <div class="step-c"><div class="n">1</div><h3>Choose Karo</h3><p>Upar se apna tareeqa chuno — Web (URL), HTML (file) ya ZIP (source).</p></div>
      <div class="step-c"><div class="n">2</div><h3>Hum Banayenge</h3><p>Server tumhari app taiyaar karke sign karta hai — sirf kuch second.</p></div>
      <div class="step-c"><div class="n">3</div><h3>Download Karo</h3><p>APK download karke phone me install karo aur duniya ko de do.</p></div>
    </div>
  </section>

  <section class="reveal">
    <div class="sec-t">❓ Aam Sawal</div>
    <div class="sec-s">Jo sab poochte hain</div>
    <div class="faq">
      <details><summary>Web, HTML aur ZIP me kya farak hai?</summary><p>Web = app live website kholti hai (internet chahiye, website badalte hi app badalti hai). HTML/ZIP = tumhari files app ke andar hoti hain, app bina internet ke chalti hai.</p></details>
      <details><summary>Kya ye sach me free hai?</summary><p>Haan, bilkul free. Koi hidden charge, koi sign-up, koi watermark nahi.</p></details>
      <details><summary>ZIP me kya hona chahiye?</summary><p>Tumhari website ki saari files — aur sabse upar index.html, wahi app ka pehla page hota hai.</p></details>
      <details><summary>Kya app Play Store par dal sakte hain?</summary><p>Ye APK direct download/install ke liye hai. Play Store ke liye Google ka developer account aur apni signing key chahiye hoti hai.</p></details>
      <details><summary>Install karte samay warning aaye to?</summary><p>Phone "unknown source" puche to Allow kar dena — ye normal hai, kyunki app Play Store se nahi aayi.</p></details>
    </div>
  </section>

  <footer>© 2026 WEB 2 APK • Made with ❤️ in India</footer>
</div>

<script>
const $=s=>document.querySelector(s), $$=s=>document.querySelectorAll(s);
/* marquee */
const items='WEB TO APK ✦ HTML TO APK ✦ ZIP TO APK ✦ 100% FREE ✦ NO CODING ✦ SIGNED APK ✦ OFFLINE APPS ✦ ';
$('#mq').textContent=items.repeat(4);
/* tabs */
$$('.tab').forEach(t=>t.addEventListener('click',()=>{
  $$('.tab').forEach(x=>x.classList.remove('on')); t.classList.add('on');
  $$('.panel').forEach(p=>p.classList.remove('on'));
  $('#panel-'+t.dataset.tab).classList.add('on');
}));
/* theme swatches + preview */
const colors=['#f5c542','#22c55e','#3b82f6','#a855f7','#ef4444','#06b6d4'];
let iconURL=null;
const sw=$('#swatches');
colors.forEach((c,i)=>{const d=document.createElement('div');d.className='sw'+(i===0?' on':'');d.style.background=c;
d.onclick=()=>{$$('.sw').forEach(x=>x.classList.remove('on'));d.classList.add('on');
document.documentElement.style.setProperty('--acc',c);$('#pHead').style.background=c;$('#pStatus').style.background=c;};sw.appendChild(d);});
function syncName(v){ if(v&&v.trim()) $('#pName').textContent=v.trim(); }
function syncUrl(v){ if(v&&v.trim()) $('#pUrl').textContent=v.trim().replace(/^https?:\/\//,''); }
$$('.js-name').forEach(el=>el.addEventListener('input',()=>{syncName(el.value); if(!iconURL)$('#pIcon').textContent=(el.value.trim().charAt(0)||'A').toUpperCase();}));
$$('.js-url').forEach(el=>el.addEventListener('input',()=>syncUrl(el.value)));
$$('.js-icon').forEach(el=>el.addEventListener('change',()=>{const f=el.files[0];if(!f)return;iconURL=URL.createObjectURL(f);$('#pIcon').innerHTML='<img src="'+iconURL+'">';}));
/* reveal + counters */
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}}),{threshold:.12});
$$('.reveal').forEach(el=>io.observe(el));
$$('[data-count]').forEach(el=>{const target=+el.dataset.count;let cur=0;
const t=setInterval(()=>{cur+=Math.ceil(target/42);if(cur>=target){cur=target;clearInterval(t);}el.textContent=cur.toLocaleString('en-IN')+'+';},45);});
</script>
</body>
</html>
"""

STATUS_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>APK Status — WEB 2 APK</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:'Segoe UI',system-ui,sans-serif}
body{background:#05081a;color:#eef1fa;min-height:100vh}
.wrap{max-width:520px;margin:0 auto;padding:40px 18px;text-align:center}
h1{font-size:23px}h1 span{color:#f5c542}
.card{background:rgba(15,26,56,.8);border:1px solid rgba(96,128,220,.3);border-radius:18px;padding:30px 20px;margin-top:22px}
.spin{font-size:44px;animation:sp 1.2s linear infinite;display:inline-block}
@keyframes sp{to{transform:rotate(360deg)}}
.big{font-size:46px}
p{color:#9fb0d0;font-size:15px;margin-top:12px;line-height:1.6}
a.btn{display:block;margin-top:20px;padding:15px;border-radius:12px;text-decoration:none;background:linear-gradient(135deg,#f5c542,#e09c1a);color:#161616;font-size:17px;font-weight:800}
a.ghost{display:block;margin-top:12px;color:#9fb0d0;font-size:14px}
.err{color:#ff9db1;word-break:break-word;font-size:13px}
</style>
</head>
<body>
<div class="wrap">
  <h1>WEB <span>2</span> APK</h1>
  <div class="card">
    {% if job.status == 'building' %}
      <div class="spin">⚙️</div>
      <p><b style="color:#fff">{{ job.app_name }}</b> ki app ban rahi hai…<br>Thoda intezaar karo, page khud refresh hoga.</p>
      <script>
        setInterval(async()=>{try{const r=await fetch('/api/status/{{ job_id }}');const d=await r.json();
        if(d.status!=='building')location.reload();}catch(e){}},3000);
      </script>
    {% elif job.status == 'done' %}
      <div class="big">✅</div>
      <p><b style="color:#fff">{{ job.app_name }}</b> ki app taiyaar hai!</p>
      <a class="btn" href="/download/{{ job_id }}">⬇️ APK Download Karo</a>
      <p>Install karte samay phone "unknown source" puche to Allow kar dena.</p>
      <a class="ghost" href="/">Ek aur app banao →</a>
    {% else %}
      <div class="big">❌</div>
      <p>App nahi ban payi.</p>
      <p class="err">{{ job.error }}</p>
      <a class="ghost" href="/">Wapas jaakar phir try karo →</a>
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
        return render_template_string(INDEX_HTML, error="Sahi website URL dalo, jaise example.com"), 400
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
        return render_template_string(INDEX_HTML, error="Ek .html file chuno"), 400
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
            if total > 60 * 1024 * 1024:
                raise RuntimeError("ZIP bahut bada hai (60 MB se zyada khula hua size)")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                out.write(src.read())
    if os.path.isfile(os.path.join(dest, "index.html")):
        return dest
    for e in os.listdir(dest):
        cand = os.path.join(dest, e)
        if os.path.isdir(cand) and os.path.isfile(os.path.join(cand, "index.html")):
            return cand
    raise RuntimeError("ZIP ke andar index.html nahi mila — website ka pehla page index.html hona chahiye")


@app.route("/build-source", methods=["POST"])
def build_source():
    app_name = (request.form.get("app_name") or "").strip()[:40]
    zf = request.files.get("source_zip")
    if not zf or not zf.filename or not zf.filename.lower().endswith(".zip"):
        return render_template_string(INDEX_HTML, error="Website source ki ZIP file chuno"), 400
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
        return "APK abhi taiyaar nahi hai", 404
    safe = re.sub(r"[^A-Za-z0-9 _-]", "", job["app_name"]).strip() or "app"
    return send_file(job["apk"], as_attachment=True, download_name=f"{safe}.apk",
                     mimetype="application/vnd.android.package-archive")


@app.route("/ping")
def ping():
    return "ok"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8090"))
    app.run(host="0.0.0.0", port=port, threaded=True)
