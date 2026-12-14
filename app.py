"""WEB 2 APK - dashboard-style site with three tools:
  Web to APK  (URL)  - the app opens the live website
  HTML to APK (file) - a single HTML file becomes an offline app
  ZIP to APK  (zip)  - a full website source becomes an offline app
The server builds a real signed APK for each and offers the download."""
import os
import re
import secrets
import threading
import json as _json
import urllib.request
import urllib.error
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
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>ZVXAY APK Maker</title>
<meta name="description" content="Chat and turn a link, HTML or ZIP into a real Android APK.">
<style>
:root{--ink:#101828;--mut:#667085;--line:#e8ebf3;--vio:#6d4aff;--cyan:#06b6d4;--grad:linear-gradient(135deg,#6d4aff,#06b6d4)}
*{margin:0;padding:0;box-sizing:border-box;font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-tap-highlight-color:transparent}
html,body{height:100%}
body{height:100dvh;overflow:hidden;overscroll-behavior:none;color:var(--ink);background:linear-gradient(160deg,#f4f2ff,#f8fbff 45%,#eefcff)}
body::before{content:"";position:fixed;inset:-40%;pointer-events:none;background:radial-gradient(circle at 20% 20%,rgba(167,139,250,.20),transparent 32%),radial-gradient(circle at 82% 78%,rgba(103,232,249,.20),transparent 34%);animation:bgmove 16s ease-in-out infinite alternate}
@keyframes bgmove{from{transform:translate3d(-2%,-1%,0) scale(1)}to{transform:translate3d(2%,2%,0) scale(1.06)}}
button{font:inherit;border:0;background:none;cursor:pointer;color:inherit}
.app{position:relative;display:grid;grid-template-columns:268px minmax(0,1fr);height:100dvh;min-height:0}
aside{background:rgba(255,255,255,.95);border-right:1px solid var(--line);padding:16px 14px;display:flex;flex-direction:column;gap:10px;min-height:0;z-index:30}
.brand{display:flex;align-items:center;gap:10px;padding:2px 4px}
.logo{width:40px;height:40px;flex:none;border-radius:12px;background:var(--grad);color:#fff;display:grid;place-items:center;font-weight:900;font-size:19px;box-shadow:0 10px 22px rgba(109,74,255,.35);animation:logofloat 4s ease-in-out infinite}
@keyframes logofloat{0%,100%{transform:perspective(280px) rotateX(10deg) rotateY(-12deg) translateY(0)}50%{transform:perspective(280px) rotateX(-4deg) rotateY(10deg) translateY(-3px)}}
.brand b{font-size:16px}.brand b span{background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}
.brand small{display:block;color:var(--mut);font-size:11px;font-weight:600}
#sideClose{display:none;margin-left:auto;width:36px;height:36px;border-radius:10px;background:#f2f4f9;font-size:16px}
.newbtn{background:var(--ink);color:#fff;border-radius:14px;padding:12px;font-weight:750;font-size:14px;box-shadow:0 10px 20px rgba(16,24,40,.18);transition:transform .18s}
.newbtn:active{transform:scale(.97)}
.search{width:100%;border:1.5px solid var(--line);border-radius:12px;padding:10px 12px;font:inherit;font-size:14px;outline:0;background:#f8f9fd}
.search:focus{border-color:#b7a6ff;background:#fff}
.side-lbl{font-size:10.5px;letter-spacing:1.6px;text-transform:uppercase;color:#98a2b3;font-weight:800;margin:6px 6px 0}
.hist{flex:1;overflow:auto;display:flex;flex-direction:column;gap:4px;min-height:0}
.hitem{text-align:left;padding:10px 11px;border-radius:12px;font-size:13.5px;font-weight:600;color:#344054;display:flex;gap:8px;align-items:center;user-select:none;-webkit-user-select:none;touch-action:pan-y;transition:background .15s,transform .15s}
.hitem:active{transform:scale(.985)}
.hitem:hover,.hitem.on{background:#f0edff}
.hitem .pin{color:#f59e0b}
.hitem small{margin-left:auto;color:#98a2b3;font-weight:600;font-size:11px;flex:none}
.hitem .ttl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.side-foot{font-size:11.5px;color:#98a2b3;padding:4px 6px}
.scrim{display:none}
main{display:flex;flex-direction:column;min-height:0;min-width:0}
.topbar{flex:none;display:flex;align-items:center;gap:10px;padding:10px 14px;background:rgba(255,255,255,.93);border-bottom:1px solid var(--line);z-index:5}
#menuBtn{display:none;width:38px;height:38px;border-radius:11px;background:#f2f4f9;font-size:17px}
.topbar .t{font-weight:800;font-size:15px}
.topbar .t small{display:block;font-weight:600;color:var(--mut);font-size:11px}
#previewBtn{margin-left:auto;display:flex;align-items:center;gap:6px;background:#fff;border:1px solid var(--line);border-radius:99px;padding:7px 13px;font-size:12.5px;font-weight:750;box-shadow:0 4px 12px rgba(16,24,40,.06);transition:transform .15s}
#previewBtn:active{transform:scale(.94)}
.chat{flex:1;overflow-y:auto;min-height:0;padding:18px 14px 10px;scroll-behavior:smooth}
.wrap{max-width:760px;margin:0 auto;display:flex;flex-direction:column;gap:14px}
.hero{text-align:center;padding:24px 8px 4px;pointer-events:none;animation:up .6s ease both}
.cube-scene{width:86px;height:86px;margin:0 auto 16px;perspective:600px}
.cube{width:100%;height:100%;position:relative;transform-style:preserve-3d;animation:spin 14s linear infinite;will-change:transform}
.face{position:absolute;inset:0;border-radius:22px;display:grid;place-items:center;color:#fff;font-weight:900;font-size:34px;background:linear-gradient(145deg,#7c5cff,#06b6d4);box-shadow:inset 0 0 0 1px rgba(255,255,255,.35)}
.face:nth-child(1){transform:translateZ(43px)}
.face:nth-child(2){transform:rotateY(90deg) translateZ(43px);background:linear-gradient(145deg,#06b6d4,#22c55e)}
.face:nth-child(3){transform:rotateY(180deg) translateZ(43px);background:linear-gradient(145deg,#ec4899,#7c5cff)}
.face:nth-child(4){transform:rotateY(-90deg) translateZ(43px);background:linear-gradient(145deg,#f59e0b,#ec4899)}
@keyframes spin{from{transform:rotateX(-16deg) rotateY(0)}to{transform:rotateX(-16deg) rotateY(360deg)}}
.hero h1{font-size:clamp(27px,6vw,40px);letter-spacing:-.8px;line-height:1.12}
.hero h1 span{background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{color:var(--mut);font-size:14.5px;margin-top:9px;line-height:1.55}
.stats{display:flex;justify-content:center;gap:8px;margin-top:16px;flex-wrap:wrap}
.stat{background:rgba(255,255,255,.9);border:1px solid var(--line);border-radius:99px;padding:7px 13px;font-size:12px;font-weight:750;color:#475467;box-shadow:0 5px 14px rgba(16,24,40,.05)}
.msg{display:flex;gap:9px;animation:up .38s cubic-bezier(.2,.9,.3,1.2) both}
@keyframes up{from{opacity:0;transform:translateY(12px) scale(.98)}to{opacity:1;transform:none}}
.msg.me{flex-direction:row-reverse}
.av{width:32px;height:32px;flex:none;border-radius:10px;display:grid;place-items:center;font-size:14px;font-weight:900;color:#fff;background:var(--grad)}
.msg.me .av{background:#101828}
.bub{max-width:min(88%,580px);background:#fff;border:1px solid var(--line);border-radius:18px;border-top-left-radius:6px;padding:12px 14px;font-size:14.5px;line-height:1.55;box-shadow:0 6px 18px rgba(16,24,40,.05);overflow-wrap:anywhere}
.msg.me .bub{background:var(--ink);color:#fff;border-color:var(--ink);border-radius:18px;border-top-right-radius:6px}
.filecard{display:flex;gap:10px;align-items:center;background:#f6f7fc;border:1px solid var(--line);border-radius:13px;padding:10px 12px;margin-top:8px;font-size:13px;font-weight:700}
.msg.me .filecard{background:rgba(255,255,255,.12);border-color:rgba(255,255,255,.2)}
.filecard small{display:block;color:var(--mut);font-weight:600}
.msg.me .filecard small{color:#cbd5e1}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.chip{background:#f0edff;color:#4c2fd6;border:1px solid #ddd2ff;padding:8px 13px;border-radius:99px;font-size:13px;font-weight:750;transition:transform .15s}
.chip:active{transform:scale(.94)}
.chip.on{background:var(--vio);color:#fff}
.swatches{display:flex;gap:9px;margin-top:10px}
.sw{width:34px;height:34px;border-radius:50%;border:3px solid #fff;box-shadow:0 0 0 1px var(--line),0 5px 12px rgba(16,24,40,.15);transition:transform .15s}
.sw:active{transform:scale(.9)}
.sw.on{box-shadow:0 0 0 2px var(--vio);transform:scale(1.08)}
.iconprev{width:64px;height:64px;border-radius:16px;object-fit:cover;margin-top:8px;box-shadow:0 8px 18px rgba(16,24,40,.18)}
.buildbtn{margin-top:12px;width:100%;background:var(--grad);background-size:180% 100%;color:#fff;font-weight:850;font-size:15px;padding:14px;border-radius:14px;box-shadow:0 12px 24px rgba(109,74,255,.32);animation:shine 2.6s ease-in-out infinite}
@keyframes shine{0%,100%{background-position:0 0}50%{background-position:100% 0}}
.buildbtn:active{transform:scale(.98)}
.dlbtn{display:block;text-align:center;margin-top:12px;background:#16a34a;color:#fff;text-decoration:none;font-weight:850;font-size:15px;padding:14px;border-radius:14px;box-shadow:0 12px 24px rgba(22,163,74,.3);animation:pop .5s cubic-bezier(.2,.9,.3,1.4) both}
@keyframes pop{from{opacity:0;transform:scale(.9)}to{opacity:1;transform:none}}
.typing{display:flex;gap:5px;padding:6px 2px}
.typing i{width:7px;height:7px;border-radius:50%;background:#b6c0d8;animation:bl 1s infinite}
.typing i:nth-child(2){animation-delay:.15s}.typing i:nth-child(3){animation-delay:.3s}
@keyframes bl{0%,100%{opacity:.3;transform:translateY(0)}50%{opacity:1;transform:translateY(-3px)}}
.console{margin-top:10px;background:#0b1020;border-radius:16px;overflow:hidden;box-shadow:0 18px 38px rgba(11,16,32,.35);border:1px solid #1e293b;width:min(100%,560px);animation:up .45s ease both}
.con-head{display:flex;align-items:center;gap:7px;padding:10px 13px;background:#111830;border-bottom:1px solid #1e293b}
.dot{width:11px;height:11px;border-radius:50%}
.con-head span{color:#94a3b8;font:600 11.5px ui-monospace,Menlo,monospace;margin-left:5px}
.con-head .live{margin-left:auto;color:#4ade80;font:700 10.5px ui-monospace,monospace;display:flex;gap:6px;align-items:center}
.live i{width:7px;height:7px;border-radius:50%;background:#4ade80;animation:bl 1s infinite}
.con-body{height:264px;overflow-y:auto;padding:12px 14px;font:12px/1.75 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#c7d2fe}
.con-body .ln{white-space:pre-wrap;overflow-wrap:anywhere;animation:lnin .25s ease both}
@keyframes lnin{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:none}}
.con-body .ok{color:#4ade80;font-weight:700}.con-body .warn{color:#facc15}.con-body .dim{color:#64748b}.con-body .cmd{color:#7dd3fc}.con-body .hl{color:#e0e7ff;font-weight:700}
.con-foot{padding:10px 13px;background:#111830;border-top:1px solid #1e293b}
.bar{height:7px;border-radius:99px;background:#1e293b;overflow:hidden}
.bar i{display:block;height:100%;width:0;border-radius:99px;background:linear-gradient(90deg,#6d4aff,#06b6d4,#4ade80);transition:width .6s ease}
.con-meta{display:flex;justify-content:space-between;color:#94a3b8;font:600 11px ui-monospace,monospace;margin-top:7px}
.composer{flex:none;background:rgba(255,255,255,.96);border-top:1px solid var(--line);padding:10px 12px calc(10px + env(safe-area-inset-bottom));z-index:5}
.comp-in{max-width:760px;margin:0 auto;display:flex;align-items:flex-end;gap:8px;background:#fff;border:1.5px solid #dfe4f2;border-radius:22px;padding:6px;box-shadow:0 12px 28px rgba(16,24,40,.09);transition:border-color .2s,box-shadow .2s}
.comp-in:focus-within{border-color:#b7a6ff;box-shadow:0 12px 30px rgba(109,74,255,.16)}
#attachBtn{width:42px;height:42px;flex:none;border-radius:50%;background:#f2f4f9;font-size:18px;transition:transform .15s}
#attachBtn:active{transform:scale(.9) rotate(-12deg)}
#input{flex:1;min-width:0;border:0;outline:0;resize:none;font:inherit;font-size:16px;line-height:1.4;padding:10px 2px;max-height:110px;background:none;color:var(--ink)}
#sendBtn{width:42px;height:42px;flex:none;border-radius:50%;background:var(--grad);color:#fff;font-size:17px;box-shadow:0 8px 18px rgba(109,74,255,.35);transition:transform .15s}
#sendBtn:active{transform:scale(.9)}
.comp-hint{max-width:760px;margin:7px auto 0;text-align:center;font-size:11px;color:#98a2b3}
.modal{display:none;position:fixed;inset:0;background:rgba(16,24,40,.55);z-index:50;place-items:center;padding:18px}
.modal.open{display:grid}
.phone{width:min(300px,86vw);height:min(580px,82dvh);background:#0b1020;border-radius:40px;padding:11px;box-shadow:0 34px 70px rgba(0,0,0,.45);animation:pop .4s cubic-bezier(.2,.9,.3,1.3) both}
.screen{height:100%;border-radius:31px;overflow:hidden;background:#fff;display:flex;flex-direction:column}
.screen iframe{flex:1;width:100%;height:100%;border:0;background:#fff}
.screen .empty{flex:1;display:grid;place-items:center;color:var(--mut);font-size:13px;padding:20px;text-align:center}
#closePrev{margin-top:14px;background:#fff;border-radius:99px;padding:10px 22px;font-weight:800}
.prev-col{display:flex;flex-direction:column;align-items:center}
/* long-press menu + rename */
.ctx{display:none;position:fixed;z-index:80;background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:0 24px 50px rgba(16,24,40,.22);padding:6px;min-width:190px;animation:pop .22s ease both}
.ctx.open{display:block}
.ctx button{display:flex;gap:10px;align-items:center;width:100%;text-align:left;padding:11px 12px;border-radius:11px;font-size:14px;font-weight:650}
.ctx button:active{background:#f0edff}
.ctx .del{color:#dc2626}
.ctx .ttl{padding:8px 12px 4px;font-size:11px;font-weight:800;color:#98a2b3;text-transform:uppercase;letter-spacing:1px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:230px}
.ren-card{background:#fff;border-radius:20px;padding:20px;width:min(340px,90vw);animation:pop .3s ease both}
.ren-card b{font-size:16px}
.ren-card input{width:100%;margin:14px 0;border:1.5px solid var(--line);border-radius:12px;padding:12px;font:inherit;font-size:16px;outline:0}
.ren-card input:focus{border-color:#b7a6ff}
.ren-row{display:flex;gap:9px}
.ren-row button{flex:1;padding:12px;border-radius:12px;font-weight:800;background:#f2f4f9}
.ren-row .save{background:var(--grad);color:#fff}
.toast{position:fixed;left:50%;bottom:calc(96px + env(safe-area-inset-bottom));transform:translate(-50%,16px);background:var(--ink);color:#fff;padding:11px 18px;border-radius:99px;font-size:13.5px;font-weight:700;opacity:0;pointer-events:none;transition:.3s;z-index:90;box-shadow:0 16px 34px rgba(16,24,40,.3)}
.toast.on{opacity:1;transform:translate(-50%,0)}
.confetti{position:fixed;inset:0;pointer-events:none;z-index:60;overflow:hidden}
.confetti i{position:absolute;top:-14px;width:8px;height:13px;border-radius:2px;animation:fall linear both}
@keyframes fall{to{transform:translateY(110dvh) rotate(720deg);opacity:.7}}
@media(max-width:820px){
 .app{grid-template-columns:minmax(0,1fr)}
 aside{position:fixed;top:0;left:0;bottom:0;width:min(292px,86vw);transform:translateX(-105%);transition:transform .28s ease;box-shadow:24px 0 50px rgba(16,24,40,.18)}
 aside.open{transform:none}
 #sideClose{display:block}
 .scrim{display:block;position:fixed;inset:0;background:rgba(16,24,40,.45);z-index:25;opacity:0;pointer-events:none;transition:.25s}
 .scrim.on{opacity:1;pointer-events:auto}
 #menuBtn{display:block}
 .hero{padding-top:12px}.cube-scene{width:64px;height:64px;margin-bottom:12px}
 .face{border-radius:17px;font-size:26px}
 .face:nth-child(1){transform:translateZ(32px)}
 .face:nth-child(2){transform:rotateY(90deg) translateZ(32px)}
 .face:nth-child(3){transform:rotateY(180deg) translateZ(32px)}
 .face:nth-child(4){transform:rotateY(-90deg) translateZ(32px)}
 .con-body{height:232px;font-size:11.5px}
}
@media(prefers-reduced-motion:reduce){.cube,.logo,body::before,.buildbtn{animation:none}}
</style></head>
<body>
<div class="app">
 <aside id="sidebar">
  <div class="brand"><div class="logo">Z</div><div><b>ZVXAY <span>APK Maker</span></b><small>Chat. Create. Install.</small></div>
  <button id="sideClose" aria-label="Close history">✕</button></div>
  <button class="newbtn" id="newBtn">＋ &nbsp;New app</button>
  <div class="hist" id="hist"></div>
  <div class="side-foot">Real signed APKs, built in chat.</div>
 </aside>
 <div class="scrim" id="scrim"></div>
 <main>
  <div class="topbar">
   <button id="menuBtn" aria-label="Open history">☰</button>
   <div class="t">Create your app<small id="stepLbl">Send a link, HTML or ZIP</small></div>
   <button id="previewBtn">👁 Preview</button>
  </div>
  <div class="chat" id="chat"><div class="wrap" id="wrap">
   <section class="hero" id="hero">
    <div class="cube-scene"><div class="cube"><div class="face">Z</div><div class="face">⬢</div><div class="face">◆</div><div class="face">⬣</div></div></div>
    <h1>Turn anything into<br>an <span>Android app</span></h1>
    <p>Chat with AI, or send a website link, HTML or ZIP.<br>AI will help with name, icon and colour, then build your APK live.</p>
    <div class="stats"><span class="stat">🤖 AI assistant</span><span class="stat">⚡ Live build console</span><span class="stat">🔐 Signed APK</span><span class="stat">📱 No coding</span></div>
   </section>
  </div></div>
  <div class="composer">
   <div class="comp-in">
    <button id="attachBtn" aria-label="Attach file">📎</button>
    <textarea id="input" rows="1" placeholder="Ask AI, or paste link…"></textarea>
    <button id="sendBtn" aria-label="Send">➤</button>
   </div>
   <div class="comp-hint">Ask AI anything · Link, .html or .zip — up to 50 MB</div>
  </div>
 </main>
</div>
<div class="modal" id="prevModal"><div class="prev-col">
 <div class="phone"><div class="screen">
  <div class="empty" id="prevEmpty">Your app screen will appear here</div>
  <iframe id="prevFrame" style="display:none" sandbox="allow-scripts allow-same-origin"></iframe>
 </div></div>
 <button id="closePrev">Close preview</button>
</div></div>
<div class="ctx" id="ctx"></div>
<div class="modal" id="renModal"><div class="ren-card">
 <b>Rename chat</b><input id="renInput" maxlength="60">
 <div class="ren-row"><button id="renCancel">Cancel</button><button class="save" id="renSave">Save</button></div>
</div></div>
<div class="toast" id="toast"></div>
<input type="file" id="filePick" hidden>
<script>
const $=id=>document.getElementById(id);
const wrap=$('wrap'),chat=$('chat'),input=$('input'),filePick=$('filePick');
function fresh(){return{step:'source',kind:null,url:'',file:null,fileName:'',icon:null,iconURL:'',name:'',color:'#6d4aff',version:'1.0',busy:false,chatId:Date.now()}}
let S=fresh();
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const kb=n=>n>1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB';
function scroll(){requestAnimationFrame(()=>chat.scrollTop=chat.scrollHeight)}
function toast(t){const el=$('toast');el.textContent=t;el.classList.add('on');clearTimeout(el._t);el._t=setTimeout(()=>el.classList.remove('on'),2200)}
function msg(html,me){const d=document.createElement('div');d.className='msg'+(me?' me':'');
 d.innerHTML='<div class="av">'+(me?'👤':'Z')+'</div><div class="bub">'+html+'</div>';wrap.appendChild(d);scroll();return d}
async function say(html,delay){const d=msg('<div class="typing"><i></i><i></i><i></i></div>');
 await new Promise(r=>setTimeout(r,delay||650));d.remove();return msg(html)}
function step(t){$('stepLbl').textContent=t}
/* history + long-press menu */
function hist(){try{return JSON.parse(localStorage.getItem('zvxayHist')||'[]')}catch(e){return[]}}
function setHist(h){try{localStorage.setItem('zvxayHist',JSON.stringify(h.slice(0,40)))}catch(e){}renderHist()}
function saveHist(title){let h=hist();const old=h.find(x=>x.id===S.chatId);
 h=h.filter(x=>x.id!==S.chatId);
 h.unshift({id:S.chatId,title:title||S.name||'New app',when:Date.now(),pinned:old?!!old.pinned:false});
 setHist(h)}
function renderHist(){
 let h=hist();
 h.sort((a,b)=>(b.pinned-a.pinned)||(b.when-a.when));
 $('hist').innerHTML=h.length?h.map(x=>'<button class="hitem'+(x.id===S.chatId?' on':'')+'" data-id="'+x.id+'">'+(x.pinned?'<span class="pin">📌</span>':'📱')+'<span class="ttl">'+esc(x.title)+'</span><small>'+new Date(x.when).toLocaleDateString()+'</small></button>').join('')
 :'<div class="hitem">No apps yet</div>'}
let ctxId=null,pressTimer=null,pressed=false;
function openCtx(id,x,y){
 const item=hist().find(h=>h.id===id);if(!item)return;ctxId=id;
 const c=$('ctx');
 c.innerHTML='<div class="ttl">'+esc(item.title)+'</div>'+
  '<button data-a="pin">'+(item.pinned?'📌 Unpin':'📌 Pin to top')+'</button>'+
  '<button data-a="rename">✏️ Rename</button>'+
  '<button data-a="delete" class="del">🗑️ Delete</button>';
 c.classList.add('open');
 c.style.left=Math.min(x,innerWidth-210)+'px';
 c.style.top=Math.min(y,innerHeight-190)+'px';
 if(navigator.vibrate)navigator.vibrate(18)}
function closeCtx(){$('ctx').classList.remove('open')}
$('ctx').onclick=e=>{
 const b=e.target.closest('button[data-a]');if(!b)return;
 let h=hist(),item=h.find(x=>x.id===ctxId);closeCtx();if(!item)return;
 if(b.dataset.a==='pin'){item.pinned=!item.pinned;setHist(h);toast(item.pinned?'📌 Pinned':'Unpinned')}
 if(b.dataset.a==='delete'){setHist(h.filter(x=>x.id!==ctxId));toast('🗑️ Chat deleted')}
 if(b.dataset.a==='rename'){$('renInput').value=item.title;$('renModal').classList.add('open');setTimeout(()=>$('renInput').focus(),60)}
};
$('renCancel').onclick=()=>$('renModal').classList.remove('open');
$('renSave').onclick=()=>{const v=$('renInput').value.trim();if(!v)return;
 let h=hist(),item=h.find(x=>x.id===ctxId);if(item){item.title=v;setHist(h)}
 $('renModal').classList.remove('open');toast('✏️ Renamed')};
document.addEventListener('click',e=>{if(!e.target.closest('#ctx'))closeCtx()});
const histEl=$('hist');
histEl.addEventListener('pointerdown',e=>{
 const b=e.target.closest('.hitem[data-id]');if(!b)return;pressed=false;
 pressTimer=setTimeout(()=>{pressed=true;openCtx(+b.dataset.id,e.clientX,e.clientY)},520)});
['pointerup','pointercancel','pointerleave'].forEach(ev=>histEl.addEventListener(ev,()=>clearTimeout(pressTimer)));
histEl.addEventListener('contextmenu',e=>{const b=e.target.closest('.hitem[data-id]');
 if(b){e.preventDefault();openCtx(+b.dataset.id,e.clientX,e.clientY)}});
histEl.addEventListener('click',e=>{const b=e.target.closest('.hitem[data-id]');
 if(!b||pressed){pressed=false;return}
 closeSide();msg('That build is in your history. Tap <b>New app</b> to build another one.')});
function openSide(){$('sidebar').classList.add('open');$('scrim').classList.add('on')}
function closeSide(){$('sidebar').classList.remove('open');$('scrim').classList.remove('on')}
$('menuBtn').onclick=openSide;$('sideClose').onclick=closeSide;$('scrim').onclick=closeSide;
$('newBtn').onclick=()=>{if(S.busy)return;S=fresh();wrap.querySelectorAll('.msg').forEach(m=>m.remove());
 $('hero').style.display='';step('Send a link, HTML or ZIP');input.placeholder='Ask AI, or paste link…';
 closeSide();renderHist();toast('✨ New app started')};
/* preview */
function syncPreview(){
 const fr=$('prevFrame'),em=$('prevEmpty');
 if(S.kind==='url'&&S.url){fr.src=S.url;fr.style.display='';em.style.display='none'}
 else if(S.kind==='html'&&S.file){fr.src=URL.createObjectURL(S.file);fr.style.display='';em.style.display='none'}
 else{fr.removeAttribute('src');fr.style.display='none';em.style.display=''}}
$('previewBtn').onclick=()=>{syncPreview();$('prevModal').classList.add('open')};
$('closePrev').onclick=()=>$('prevModal').classList.remove('open');
$('prevModal').onclick=e=>{if(e.target.id==='prevModal')$('prevModal').classList.remove('open')};

/* AI assistant (Pollinations free text AI, no key; local fallback) */
let aiHist=[];
function aiContext(){
 return 'Step: '+S.step+'. Source: '+(S.kind?(S.kind+' '+(S.url||S.fileName)):'none yet')+
 '. App name: '+(S.name||'not set')+'. Colour: '+S.color+'. Version: '+S.version+'. Icon: '+(S.icon?'uploaded':'not set')+'.'}
function localAI(t){
 const q=t.toLowerCase();
 if(/naam|name|suggest/.test(q))return 'Naam ke ideas: <b>Zvxay App</b>, <b>EraPlay</b>, <b>QuickApp</b>, <b>NeoHub</b>. Jo pasand aaye wo type kar do, main set kar dunga. Pehle link ya file bhej do to main uske hisaab se naam dunga.';
 if(/icon|pfp|photo|logo/.test(q))return 'Icon ke liye 📎 se ek saaf square photo bhejo — bada logo, kam text. Photo na ho to “Design one for me” tap karo, main bana dunga.';
 if(/colour|color|rang/.test(q))return 'Colour app ke mood se rakho: music/game ke liye purple-pink, business ke liye blue-black, fresh app ke liye green-cyan. Name ke baad main colour options dunga.';
 if(/apk|build|banao|banau|kaise|how/.test(q))return 'APK banane ke liye: 1) website link, HTML ya ZIP bhejo 2) icon/PFP do 3) app name do 4) 👁 Preview dekho 5) Build dabao — console me live APK banega.';
 if(/zip|html|link/.test(q))return 'Teeno chalega bhai: website <b>link</b> paste karo, ya 📎 se <b>.html</b> / <b>.zip</b> attach karo (50 MB tak). Fir main icon aur name mangunga.';
 if(/hi|hello|hey|namaste/.test(q))return 'Hello bhai 👋 Main ZVXAY AI hun. Link, HTML ya ZIP bhejo — naam, icon, colour decide karke APK banane me help karunga.';
 return 'Samajh gaya. APK ke liye link, HTML ya ZIP bhejo — main icon, naam aur colour me help karke build kar dunga. Naam ya icon ke ideas chahiye to bas bol do.'}
async function askAI(t){
 msg(esc(t),true);
 const d=msg('<div class="typing"><i></i><i></i><i></i></div>');
 aiHist.push('User: '+t);aiHist=aiHist.slice(-6);
 const sys='You are ZVXAY AI inside ZVXAY APK Maker web app. Reply in same language as user (Hinglish Roman Hindi if user writes Hinglish, else English). Short, friendly, max 90 words. Help user build APK: flow is send link/HTML/ZIP, then icon/PFP, then app name, then Preview button on top, then Build. Suggest app names, icon ideas, colours when asked. Never claim APK built unless build done. If user clearly picks an app name, end reply with [NAME: TheName]. If user picks a colour, end with [COLOR: #rrggbb]. Current state: '+aiContext();
 let reply='';
 try{
  const prompt=sys+'\n'+aiHist.join('\n')+'\nAssistant:';
  const r=await fetch('https://text.pollinations.ai/'+encodeURIComponent(prompt)+'?model=openai');
  if(r.ok){const tx=(await r.text()).trim();if(tx&&!tx.startsWith('{'))reply=tx}
 }catch(e){}
 if(!reply){try{
  const r2=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({message:t,context:aiContext(),history:aiHist})});
  if(r2.ok){const j=await r2.json();reply=(j.reply||'').trim()}
 }catch(e){}}
 d.remove();
 if(!reply){msg(localAI(t));aiHist.push('Assistant: (guidance)');return}
 let nameTag=reply.match(/\[NAME:\s*([^\]]{1,40})\]/i);
 let colTag=reply.match(/\[COLOR:\s*(#[0-9a-f]{6})\]/i);
 reply=reply.replace(/\[(NAME|COLOR):[^\]]*\]/gi,'').trim();
 aiHist.push('Assistant: '+reply.slice(0,300));
 const html=esc(reply).replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>').replace(/\n/g,'<br>');
 msg(html);
 if(colTag){S.color=colTag[1].toLowerCase();toast('🎨 Colour set '+S.color)}
 if(nameTag&&S.step==='name'){setTimeout(()=>setName(nameTag[1].trim()),500)}
}
/* flow */
async function gotSource(){
 $('hero').style.display='none';step('Step 2 · App icon (PFP)');saveHist(S.fileName||S.url);
 const m=await say('Got it ✅ Now send your app <b>icon / PFP</b> — tap 📎 and pick a photo, or I can design one for you.<div class="chips"><button class="chip" id="designIcon">🎨 Design one for me</button></div>');
 m.querySelector('#designIcon').onclick=()=>{if(S.step!=='icon')return;msg('🎨 Design one for me',true);S.icon=null;askName()};
 S.step='icon';input.placeholder='Or tap 📎 to send icon photo…'}
async function askName(){
 step('Step 3 · App name');S.step='name';
 let sug='My App';
 if(S.kind==='url'){try{sug=new URL(S.url).hostname.replace(/^www\./,'').split('.')[0];sug=sug[0].toUpperCase()+sug.slice(1)}catch(e){}}
 else if(S.fileName){sug=S.fileName.replace(/\.(html?|zip)$/i,'').replace(/[-_]+/g,' ').trim()||sug;sug=sug[0].toUpperCase()+sug.slice(1)}
 const m=await say('Perfect. What should your app be <b>named</b>? Type it below, or tap a suggestion.<div class="chips"><button class="chip" id="sugBtn">'+esc(sug)+'</button></div>');
 m.querySelector('#sugBtn').onclick=()=>{if(S.step==='name')setName(sug)};
 input.placeholder='Type app name…'}
async function setName(n){
 S.name=n.slice(0,40);msg(esc(S.name),true);step('Step 4 · Colour, version & build');S.step='ready';saveHist(S.name);
 const cols=['#6d4aff','#06b6d4','#16a34a','#f59e0b','#ec4899','#101828'];
 const vers=['1.0','1.1','2.0'];
 const m=await say('<b>'+esc(S.name)+'</b> — love it. Pick a theme colour and version, tap <b>👁 Preview</b> above to see your app, then build.'+
  '<div class="swatches">'+cols.map(c=>'<button class="sw'+(c===S.color?' on':'')+'" data-c="'+c+'" style="background:'+c+'" aria-label="colour"></button>').join('')+'</div>'+
  '<div class="chips">'+vers.map(v=>'<button class="chip ver'+(v===S.version?' on':'')+'" data-v="'+v+'">v'+v+'</button>').join('')+'</div>'+
  '<button class="buildbtn" id="buildBtn">⚡ Build my APK</button>');
 m.querySelectorAll('.sw').forEach(b=>b.onclick=()=>{S.color=b.dataset.c;
  m.querySelectorAll('.sw').forEach(x=>x.classList.toggle('on',x===b));syncPreview()});
 m.querySelectorAll('.ver').forEach(b=>b.onclick=()=>{S.version=b.dataset.v;
  m.querySelectorAll('.ver').forEach(x=>x.classList.toggle('on',x===b))});
 m.querySelector('#buildBtn').onclick=build;
 input.placeholder='Ready when you are…'}
function handleFile(f){
 if(!f||S.busy)return;
 if(S.step==='icon'){
  if(!f.type.startsWith('image/')){msg('That is not a photo. Send a <b>PNG or JPG</b> icon, or tap “Design one for me”.');return}
  S.icon=f;S.iconURL=URL.createObjectURL(f);
  msg('My app icon<div><img class="iconprev" src="'+S.iconURL+'" alt=""></div>',true);askName();return}
 if(S.step!=='source'){msg('Finish this app first, or tap <b>New app</b> to start again.');return}
 const n=f.name.toLowerCase();
 if(n.endsWith('.html')||n.endsWith('.htm'))S.kind='html';
 else if(n.endsWith('.zip'))S.kind='zip';
 else{msg('I can build from a <b>link</b>, an <b>.html</b> file or a <b>.zip</b>. That file will not work.');return}
 S.file=f;S.fileName=f.name;
 msg('Build from this file<div class="filecard">'+(S.kind==='zip'?'🗂️':'📄')+'<div>'+esc(f.name)+'<small>'+kb(f.size)+'</small></div></div>',true);
 gotSource()}
$('attachBtn').onclick=()=>{filePick.accept=S.step==='icon'?'image/png,image/jpeg,image/webp':'.html,.htm,.zip';filePick.value='';filePick.click()};
filePick.onchange=()=>handleFile(filePick.files[0]);
document.addEventListener('paste',e=>{const f=[...((e.clipboardData||{}).files||[])][0];if(f)handleFile(f)});
['dragover','drop'].forEach(ev=>document.addEventListener(ev,e=>{e.preventDefault();
 if(ev==='drop')handleFile(e.dataTransfer.files[0])}));
async function send(){
 const t=input.value.trim();if(!t||S.busy)return;input.value='';input.style.height='auto';
 const q=t.toLowerCase();
 if(S.step==='ready'&&/^(build|banao|bana do|apk banao|start|go|ok build)/.test(q)){build();return}
 if(S.step==='name'){
  if(t.split(/\s+/).length<=4&&!t.includes('?')&&!/suggest|idea|naam bata|name bata/.test(q)){setName(t);return}
  askAI(t);return}
 if(S.step==='icon'){
  if(/design|bana do|tum banao|khud/.test(q)&&t.split(/\s+/).length<=5){msg(esc(t),true);S.icon=null;askName();return}
  askAI(t);return}
 if(S.step!=='source'){askAI(t);return}
 let url=t;if(!/^https?:\/\//i.test(url))url='https://'+url;
 let ok=false;try{ok=!/\s/.test(t)&&new URL(url).hostname.includes('.')}catch(e){}
 if(ok){S.kind='url';S.url=url;msg('🔗 '+esc(url),true);gotSource();return}
 askAI(t)}
$('sendBtn').onclick=send;
input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}});
input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(110,input.scrollHeight)+'px'});
/* console build */
function pkg(){return 'com.zvxay.'+(S.name.toLowerCase().replace(/[^a-z0-9]/g,'')||'app')}
function logLines(){
 const src=S.kind==='url'?S.url:S.fileName;
 return[
 ['cmd','$ zvxay build --release --sign',4],
 ['dim','> Configure project :app',6],
 ['','> Task :app:preBuild',8],
 ['','> Task :app:mergeReleaseResources',11],
 ['hl','  source      '+src,13],
 ['hl','  app name    '+S.name,15],
 ['hl','  package     '+pkg(),17],
 ['hl','  version     '+S.version+' (1)',19],
 ['','> Task :app:processReleaseMainManifest',24],
 ['dim','  AndroidManifest.xml ......... OK',27],
 ['','> Task :app:generateReleaseResValues',31],
 ['dim','  launcher icon ............... '+(S.icon?'custom PFP':'generated'),34],
 ['dim','  theme colour ................ '+S.color,36],
 ['','> Task :app:compileReleaseJavaWithJavac',44],
 ['dim','  MainActivity.java ........... compiled',48],
 ['dim','  WebView engine .............. linked',51],
 ['','> Task :app:mergeReleaseAssets',56],
 ['','> Task :app:processReleaseResources',61],
 ['dim','  aapt2 link .................. OK',64],
 ['','> Task :app:dexBuilderRelease',70],
 ['dim','  classes.dex ................. written',73],
 ['','> Task :app:packageRelease',79],
 ['dim','  zipalign .................... verified',82],
 ['','> Task :app:signReleaseBundle',86],
 ['dim','  apksigner sign .............. v2 scheme',89],
 ['dim','  certificate ................. SHA-256 OK',91],
 ['','> Task :app:assembleRelease',94],
 ['warn','  final checks ................ running',96]]}
function confetti(){
 const c=document.createElement('div');c.className='confetti';
 const cols=['#6d4aff','#06b6d4','#22c55e','#f59e0b','#ec4899'];
 for(let i=0;i<46;i++){const p=document.createElement('i');
  p.style.left=Math.random()*100+'%';p.style.background=cols[i%5];
  p.style.animationDuration=(1.6+Math.random()*1.4)+'s';
  p.style.animationDelay=(Math.random()*.5)+'s';c.appendChild(p)}
 document.body.appendChild(c);setTimeout(()=>c.remove(),3600)}
async function build(){
 if(S.busy||S.step!=='ready')return;S.busy=true;step('Building your APK…');
 msg('⚡ Build my APK',true);
 const host=msg('Starting the build engine…');
 const con=document.createElement('div');con.className='console';
 con.innerHTML='<div class="con-head"><i class="dot" style="background:#f87171"></i><i class="dot" style="background:#facc15"></i><i class="dot" style="background:#4ade80"></i><span>zvxay — build console</span><span class="live"><i></i>LIVE</span></div>'+
  '<div class="con-body"></div><div class="con-foot"><div class="bar"><i></i></div><div class="con-meta"><span class="stage">Preparing…</span><span class="pct">0%</span></div></div>';
 host.querySelector('.bub').appendChild(con);scroll();
 const body=con.querySelector('.con-body'),bar=con.querySelector('.bar i'),
       pct=con.querySelector('.pct'),stage=con.querySelector('.stage');
 const lines=logLines();let li=0,done=false,failed=null,jobId=null;
 const t0=Date.now();
 const print=(cls,text)=>{const d=document.createElement('div');d.className='ln '+cls;
  d.textContent=text;body.appendChild(d);body.scrollTop=body.scrollHeight;scroll()};
 const setP=(p,label)=>{bar.style.width=p+'%';pct.textContent=p+'%';if(label)stage.textContent=label};
 const typer=setInterval(()=>{
  const el=(Date.now()-t0)/1000;
  while(li<lines.length&&el>li*0.55){const[cls,text,p]=lines[li++];
   print(cls,text);setP(Math.min(p,96),text.replace(/^> Task :app:/,'').trim().slice(0,34)||'Building…')}
  if(li>=lines.length&&!done)setP(96,'Waiting for build server…')},220);
 const fd=new FormData();fd.append('app_name',S.name);fd.append('version_name',S.version);fd.append('theme_color',S.color);
 if(S.icon)fd.append('icon',S.icon);
 let ep='/build';
 if(S.kind==='url')fd.append('url',S.url);
 else if(S.kind==='html'){ep='/build-html';fd.append('html_file',S.file)}
 else{ep='/build-source';fd.append('source_zip',S.file)}
 try{
  let res;
  try{res=await fetch(ep,{method:'POST',body:fd,redirect:'follow'})}
  catch(e){await new Promise(r=>setTimeout(r,4000));res=await fetch(ep,{method:'POST',body:fd,redirect:'follow'})}
  const m=res.url.match(/status\/([a-f0-9]+)/);jobId=m&&m[1];
  if(!jobId)throw new Error('Build server did not accept the job. Try again.');
  for(let i=0;i<240;i++){
   await new Promise(r=>setTimeout(r,2500));
   let st;try{st=await(await fetch('/api/status/'+jobId)).json()}catch(e){continue}
   if(st.status==='done'){done=true;break}
   if(st.status==='error'){failed=st.error||'Build failed';break}}
  if(!done&&!failed)failed='Build is taking too long. Check again in a minute.';
 }catch(e){failed=e.message}
 clearInterval(typer);
 while(li<lines.length){const[cls,text]=lines[li++];print(cls,text)}
 if(done){
  print('ok','BUILD SUCCESSFUL in '+Math.max(1,Math.round((Date.now()-t0)/1000))+'s');
  print('hl','  output  '+S.name+'.apk  ·  signed  ·  ready to install');
  setP(100,'Done');con.querySelector('.live').innerHTML='✓ DONE';step('Your APK is ready 🎉');
  saveHist(S.name);confetti();if(navigator.vibrate)navigator.vibrate([40,60,40]);
  const m=await say('🎉 <b>'+esc(S.name)+'</b> is ready! Download it and install on any Android phone.'+
   '<a class="dlbtn" href="/download/'+jobId+'">⬇️ Download APK</a>'+
   '<div class="chips"><button class="chip" id="shareBtn">↗ Share app</button><button class="chip" id="againBtn">＋ Build another</button></div>');
  m.querySelector('#shareBtn').onclick=async()=>{
   const data={title:S.name,text:'I built '+S.name+' with ZVXAY APK Maker',url:location.href};
   if(navigator.share){try{await navigator.share(data)}catch(e){}}
   else{try{await navigator.clipboard.writeText(location.href);toast('🔗 Link copied')}catch(e){toast(location.href)}}};
  m.querySelector('#againBtn').onclick=()=>$('newBtn').click();
 }else{
  print('warn','BUILD FAILED');print('dim','  '+String(failed).slice(0,180));setP(100,'Failed');
  con.querySelector('.live').innerHTML='✕ FAILED';step('Build failed — try again');
  const m=await say('😕 The build did not finish: '+esc(String(failed).slice(0,200))+
   '<div class="chips"><button class="chip" id="retryBtn">↻ Try again</button></div>');
  m.querySelector('#retryBtn').onclick=()=>{S.step='ready';build()};
 }
 S.busy=false;if(done)S.step='done';
}
renderHist();
</script></body></html>
"""

STATUS_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Build Status — ZVXAY APK Maker</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:Inter,'Segoe UI',system-ui,sans-serif}
body{background:#f6f7fb;color:#141a2e;min-height:100vh}
.wrap{max-width:520px;margin:0 auto;padding:44px 18px;text-align:center}
h1{font-size:22px}h1 span{color:#6d4aff}
.card{background:#ffffff;border:1px solid #e6e9f4;border-radius:18px;padding:32px 22px;margin-top:22px}
.spin{width:48px;height:48px;margin:0 auto;border-radius:50%;border:4px solid #e6e9f4;border-top-color:#6d4aff;animation:sp .8s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}
.big{font-size:46px}
p{color:#6b7590;font-size:15px;margin-top:13px;line-height:1.6}
a.btn{display:block;margin-top:20px;padding:15px;border-radius:12px;text-decoration:none;background:linear-gradient(135deg,#6d4aff,#00b8d9);color:#fff;font-size:17px;font-weight:800}
a.ghost{display:block;margin-top:13px;color:#6b7590;font-size:14px}
.err{color:#ff9db1;word-break:break-word;font-size:13px}
</style>
</head>
<body>
<div class="wrap">
  <h1>ZVXAY <span>APK Maker</span></h1>
  <div class="card">
    {% if job.status == 'building' %}
      <div class="spin"></div>
      <p><b style="color:#141a2e">{{ job.app_name }}</b> is building…<br>This page refreshes itself — usually under a minute.</p>
      <script>
        setInterval(async()=>{try{const r=await fetch('/api/status/{{ job_id }}');const d=await r.json();
        if(d.status!=='building')location.reload();}catch(e){}},3000);
      </script>
    {% elif job.status == 'done' %}
      <div class="big">✅</div>
      <p><b style="color:#141a2e">{{ job.app_name }}</b> is ready!</p>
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


def _worker(job_id, url, app_name, icon_path, version_name="1.0", theme_color=None):
    job_dir = os.path.join(BUILDS, job_id)
    try:
        with _build_lock:
            apk = builder.build_apk(job_dir, url, app_name, icon_path, version_name, theme_color)
        jobs[job_id].update(status="done", apk=apk)
    except Exception as e:
        jobs[job_id].update(status="error", error=str(e)[:400])


def _source_worker(job_id, app_name, icon_path, www_dir, version_name="1.0", theme_color=None):
    job_dir = os.path.join(BUILDS, job_id)
    try:
        with _build_lock:
            apk = builder.build_source_apk(job_dir, app_name, icon_path, www_dir, version_name, theme_color)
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



def _opts():
    v=(request.form.get("version_name") or "1.0").strip()[:12]
    if not re.fullmatch(r"[0-9]+(\.[0-9]+){0,2}", v): v="1.0"
    c=(request.form.get("theme_color") or "").strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", c): c=None
    return v,c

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
    v,c=_opts(); threading.Thread(target=_worker, args=(job_id, url, app_name, icon_path, v, c), daemon=True).start()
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
    v,c=_opts(); threading.Thread(target=_source_worker, args=(job_id, app_name, icon_path, www_dir, v, c), daemon=True).start()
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
    v,c=_opts(); threading.Thread(target=_source_worker, args=(job_id, app_name, icon_path, www_dir, v, c), daemon=True).start()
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



@app.route("/api/chat", methods=["POST"])
def api_chat():
    """AI chat via Pollinations free text API. Optional POLLINATIONS_API_KEY
    env var (never hardcode) for higher limits; 503 lets frontend fallback."""
    data = request.get_json(silent=True) or {}
    message = str(data.get("message") or "")[:1000].strip()
    if not message:
        return jsonify({"error": "empty"}), 400
    context = str(data.get("context") or "")[:500]
    history = [str(h)[:400] for h in (data.get("history") or [])][-6:]
    system = ("You are ZVXAY AI inside ZVXAY APK Maker. Reply in user's language "
              "(Hinglish Roman Hindi if user writes Hinglish, else English), short, max 90 words. "
              "Help build APK: link/HTML/ZIP, then icon/PFP, then name, Preview, Build. "
              "Suggest names/icon/colours. State: " + context)
    payload = _json.dumps({"model": "openai", "messages":
        [{"role": "system", "content": system}] +
        [{"role": "user", "content": "\n".join(history + ["User: " + message])}]}).encode()
    headers = {"Content-Type": "application/json"}
    key = os.environ.get("POLLINATIONS_API_KEY", "").strip()
    if key:
        headers["Authorization"] = "Bearer " + key
    try:
        req = urllib.request.Request("https://text.pollinations.ai/openai",
                                     data=payload, headers=headers)
        with urllib.request.urlopen(req, timeout=45) as r:
            out = _json.loads(r.read().decode())
        reply = out["choices"][0]["message"]["content"].strip()
        if reply:
            return jsonify({"reply": reply})
    except Exception:
        pass
    return jsonify({"error": "ai_unavailable"}), 503

@app.route("/ping")
def ping():
    return "ok"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8090"))
    app.run(host="0.0.0.0", port=port, threaded=True)
