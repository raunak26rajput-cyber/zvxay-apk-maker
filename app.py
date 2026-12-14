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
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>ZVXAY APK Maker — Chat. Create. Install.</title>
<meta name="description" content="Turn a website link, HTML file or ZIP into a real signed Android APK — just chat.">
<style>
:root{--bg:#f6f7fb;--panel:#ffffff;--ink:#141a2e;--mut:#6b7590;--line:#e6e9f4;--vio:#6d4aff;--cyan:#00b8d9;--pink:#ff5c9e;--grad:linear-gradient(135deg,#6d4aff,#00b8d9);--shadow:0 18px 45px rgba(60,70,160,.14)}
*{margin:0;padding:0;box-sizing:border-box;font-family:Inter,'Segoe UI',system-ui,-apple-system,sans-serif}
html,body{height:100%}body{background:var(--bg);color:var(--ink);height:100svh;overflow:hidden;overscroll-behavior:none}
button{cursor:pointer;border:none;background:none;font:inherit;color:inherit}
::-webkit-scrollbar{width:6px}::-webkit-scrollbar-thumb{background:#ccd3ea;border-radius:99px}
.app{display:grid;grid-template-columns:272px minmax(0,1fr);height:100svh;height:100dvh;min-height:0}
/* ambient 3d background */
.orbs{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:0}
.orb{position:absolute;border-radius:50%;filter:blur(60px);opacity:.45}
.orb.a{width:480px;height:480px;background:#c9b8ff;top:-160px;right:-80px}
.orb.b{width:420px;height:420px;background:#a8ecff;bottom:-180px;left:220px;animation-delay:-6s}
.orb.c{width:300px;height:300px;background:#ffd3e6;top:40%;left:-120px;animation-delay:-11s}
@keyframes drift{from{transform:translate(0,0) scale(1)}to{transform:translate(-60px,50px) scale(1.15)}}
/* sidebar */
aside{position:relative;z-index:2;background:rgba(255,255,255,.92);border-right:1px solid var(--line);padding:18px 14px;display:flex;flex-direction:column;gap:8px}
.brand{display:flex;align-items:center;gap:11px;padding:2px 6px 14px}
.logo{flex:none;width:42px;height:42px;border-radius:13px;background:var(--grad);display:grid;place-items:center;color:#fff;font-weight:900;font-size:19px;box-shadow:0 10px 24px rgba(109,74,255,.35);transform:perspective(300px) rotateX(8deg) rotateY(-10deg);}
@keyframes logofloat{0%,100%{transform:perspective(300px) rotateX(8deg) rotateY(-10deg) translateY(0)}50%{transform:perspective(300px) rotateX(-4deg) rotateY(8deg) translateY(-4px)}}
.brand b{font-size:17px;letter-spacing:-.3px}.brand b span{background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}
.brand small{display:block;color:var(--mut);font-size:11.5px;font-weight:600}
.newchat{display:flex;align-items:center;gap:10px;background:var(--ink);color:#fff;padding:12px 14px;border-radius:14px;font-weight:700;font-size:14.5px;transition:.2s;box-shadow:0 10px 22px rgba(20,26,46,.22)}
.newchat:hover{transform:translateY(-2px)}
.side-lbl{font-size:11px;letter-spacing:1.6px;color:#98a2c0;text-transform:uppercase;margin:14px 8px 4px;font-weight:800}
.hist{display:flex;flex-direction:column;gap:4px;overflow:auto;flex:1}
.hist button{min-width:0;text-align:left;padding:10px 12px;border-radius:12px;font-size:13.5px;font-weight:600;color:#39415e;display:flex;justify-content:space-between;gap:8px;transition:.15s}
.hist button:hover{background:#eef0fa}.hist button.on{background:#e9e4ff;color:var(--vio)}
.hist .none{color:#98a2c0;font-size:13px;padding:6px 8px}
.side-foot{color:#98a2c0;font-size:12px;line-height:1.6;padding:8px}
/* main */
main{position:relative;z-index:1;display:flex;flex-direction:column;min-width:0;min-height:0;height:100%}
.topbar{flex:none;display:flex;align-items:center;justify-content:space-between;padding:14px 22px;background:var(--bg);position:relative;z-index:5}
.topbar .t{font-weight:800;font-size:15px}
.pvbtn{display:flex;align-items:center;gap:7px;background:var(--panel);border:1.5px solid var(--line);padding:8px 16px;border-radius:99px;font-weight:800;font-size:13.5px;box-shadow:0 6px 18px rgba(60,70,160,.10);transition:.2s}
.pvbtn:not(:disabled):hover{transform:translateY(-2px);border-color:var(--vio);color:var(--vio)}
.pvbtn:disabled{opacity:.45;cursor:not-allowed}
.chat{flex:1;min-height:0;overflow-y:auto;overflow-x:hidden;padding:6px 22px 20px;-webkit-overflow-scrolling:touch}
.wrap{max-width:780px;margin:0 auto;display:flex;flex-direction:column;gap:16px}
/* hero */
.hero{text-align:center;padding:26px 10px 6px;animation:fadeUp .7s both}
.scene{position:relative;height:210px;display:grid;place-items:center;perspective:900px;max-width:640px;margin:0 auto}
.phone3d{width:104px;height:208px;border-radius:26px;background:linear-gradient(160deg,#1b2242,#0d1230);padding:7px;box-shadow:0 34px 60px rgba(40,50,140,.35),inset 0 0 0 2px #39406e;transform-style:preserve-3d;animation:phoneFloat 7s ease-in-out infinite;position:relative;will-change:transform}
@keyframes phoneFloat{0%,100%{transform:rotateY(-10deg) rotateX(4deg) translateY(0)}50%{transform:rotateY(9deg) rotateX(-3deg) translateY(-9px)}}
.screen{height:100%;border-radius:20px;background:linear-gradient(165deg,#7b5cff,#00b8d9 70%);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;color:#fff;overflow:hidden;position:relative}
.screen::after{content:"";position:absolute;inset:0;background:linear-gradient(115deg,transparent 35%,rgba(255,255,255,.28) 50%,transparent 65%);pointer-events:none}
@keyframes shine{from{transform:translateX(-120%)}to{transform:translateX(120%)}}
.screen .pi{width:46px;height:46px;border-radius:14px;background:rgba(255,255,255,.92);display:grid;place-items:center;font-size:22px;color:var(--vio);font-weight:900;overflow:hidden}
.screen .pi img{width:100%;height:100%;object-fit:cover}
.screen b{font-size:13px;max-width:84px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.screen small{font-size:9.5px;opacity:.85;font-weight:700;letter-spacing:1px}
.chip3d{position:absolute;background:#fff;border-radius:14px;padding:8px 12px;font-size:12px;font-weight:800;box-shadow:var(--shadow);animation:chipFloat 5s ease-in-out infinite;white-space:nowrap}
.chip3d.c1{left:6px;top:34px}.chip3d.c2{right:6px;top:74px;animation-delay:-1.6s}.chip3d.c3{left:26px;bottom:22px;animation-delay:-3s}
@keyframes chipFloat{0%,100%{transform:translateY(0) rotate(-2deg)}50%{transform:translateY(-12px) rotate(2deg)}}
@media(max-width:900px){.chip3d{display:none}}
.hero h1{font-size:clamp(30px,5vw,44px);letter-spacing:-1.2px;line-height:1.12}
.hero h1 span{background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{color:var(--mut);margin-top:10px;font-size:15.5px;font-weight:550}
/* messages */
.msg{display:flex;gap:11px;animation:fadeUp .45s both;max-width:100%}
@keyframes fadeUp{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
.msg.me{flex-direction:row-reverse}
.av{width:34px;height:34px;border-radius:11px;flex:none;display:grid;place-items:center;font-weight:900;font-size:14px;color:#fff;background:var(--grad);box-shadow:0 8px 18px rgba(109,74,255,.3)}
.msg.me .av{background:var(--ink)}
.bubble{min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:20px;border-top-left-radius:6px;padding:14px 17px;font-size:15px;line-height:1.55;box-shadow:0 10px 26px rgba(60,70,160,.07);max-width:86%;overflow-wrap:anywhere}
.msg.me .bubble{background:var(--ink);color:#fff;border:none;border-radius:20px;border-top-right-radius:6px}
.bubble img.att{max-width:180px;border-radius:14px;display:block}
.filecard{display:flex;align-items:center;gap:12px;min-width:0}.filecard b{overflow-wrap:anywhere}
.filecard .fi{width:44px;height:44px;border-radius:13px;background:#efeaff;display:grid;place-items:center;font-size:20px;flex:none}
.filecard small{display:block;opacity:.65;font-size:12px}
.opts{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.opts button{border:1.5px solid var(--line);background:#fbfbff;padding:9px 15px;border-radius:99px;font-weight:750;font-size:13.5px;transition:.15s}
.opts button:hover{border-color:var(--vio);color:var(--vio);transform:translateY(-2px)}
.opts button.primary{background:var(--grad);color:#fff;border:none;box-shadow:0 10px 22px rgba(109,74,255,.32)}
.swatches{display:flex;gap:9px;margin-top:12px}
.sw{width:34px;height:34px;border-radius:50%;border:3px solid #fff;box-shadow:0 4px 12px rgba(0,0,0,.18);transition:.15s}
.sw:hover{transform:scale(1.18)}.sw.on{outline:3px solid var(--vio);outline-offset:2px}
.typing{display:flex;gap:5px;padding:6px 2px}
.typing i{width:8px;height:8px;border-radius:50%;background:var(--vio);animation:tb 1.1s infinite}
.typing i:nth-child(2){animation-delay:.15s;background:var(--cyan)}.typing i:nth-child(3){animation-delay:.3s;background:var(--pink)}
@keyframes tb{0%,100%{transform:translateY(0);opacity:.5}50%{transform:translateY(-6px);opacity:1}}
.steps{display:flex;flex-direction:column;gap:9px;margin-top:6px;min-width:min(250px,62vw)}
.step{display:flex;align-items:center;gap:11px;font-size:14px;font-weight:650;color:#9aa3bf;transition:.3s}
.step .dot{width:24px;height:24px;border-radius:50%;border:2px solid var(--line);display:grid;place-items:center;font-size:12px;flex:none;background:#fff}
.step.doing{color:var(--ink)}.step.doing .dot{border-color:var(--vio);border-top-color:transparent;animation:spin .7s linear infinite}
.step.done{color:#0a9d58}.step.done .dot{background:#e2f8ec;border-color:#0a9d58;animation:none}
@keyframes spin{to{transform:rotate(360deg)}}
.bar{height:9px;background:#eceef8;border-radius:99px;overflow:hidden;margin-top:13px}
.bar i{display:block;height:100%;width:0;background:var(--grad);border-radius:99px;transition:width .8s cubic-bezier(.2,.8,.2,1);position:relative}
.dlbtn{display:inline-flex;align-items:center;gap:9px;background:var(--grad);color:#fff;text-decoration:none;font-weight:850;padding:14px 24px;border-radius:16px;margin-top:13px;box-shadow:0 14px 30px rgba(109,74,255,.35);transition:.2s;font-size:15.5px}
.dlbtn:hover{transform:translateY(-3px) scale(1.02)}
.confetti{position:fixed;inset:0;pointer-events:none;z-index:60;overflow:hidden}
.confetti i{position:absolute;top:-14px;width:9px;height:15px;border-radius:3px;animation:fall linear forwards}
@keyframes fall{to{transform:translateY(110vh) rotate(720deg);opacity:.7}}
/* composer */
.composer{flex:none;padding:10px 22px calc(14px + env(safe-area-inset-bottom));position:relative;z-index:5;background:var(--bg)}
.cwrap{max-width:780px;margin:0 auto}
.cbox{display:flex;align-items:flex-end;gap:9px;background:var(--panel);border:1.5px solid var(--line);border-radius:24px;padding:9px;box-shadow:var(--shadow);transition:.2s}
.cbox:focus-within{border-color:var(--vio);box-shadow:0 18px 45px rgba(109,74,255,.18)}
.cbox.drag{border-color:var(--cyan);background:#f0fbff}
.attach{width:42px;height:42px;border-radius:14px;background:#f0efff;color:var(--vio);font-size:19px;display:grid;place-items:center;flex:none;transition:.15s}
.attach:hover{transform:rotate(-8deg) scale(1.08)}
#input{flex:1;min-width:0;border:none;outline:none;resize:none;font:inherit;font-size:16px;line-height:22px;height:42px;padding:10px 4px;max-height:110px;overflow-y:auto;background:none;color:var(--ink)}
.send{width:42px;height:42px;border-radius:14px;background:var(--grad);color:#fff;font-size:17px;display:grid;place-items:center;flex:none;box-shadow:0 10px 22px rgba(109,74,255,.35);transition:.15s}
.send:hover{transform:translateY(-2px) scale(1.05)}
.hint{text-align:center;color:#98a2c0;font-size:12px;margin-top:9px;font-weight:600}
/* preview modal */
.modal{position:fixed;inset:0;background:rgba(18,22,45,.55);z-index:50;display:none;place-items:center;padding:20px}
.modal.open{display:grid}
.mcard{background:#fff;border-radius:28px;padding:26px;text-align:center;box-shadow:0 40px 90px rgba(0,0,0,.35);animation:pop .4s cubic-bezier(.2,1.4,.4,1) both;max-height:94dvh;overflow:auto}
@keyframes pop{from{opacity:0;transform:scale(.85) translateY(24px)}to{opacity:1;transform:none}}
.mphone{width:min(230px,72vw);height:min(470px,60svh);margin:14px auto;border-radius:38px;background:#10142c;padding:9px;box-shadow:0 30px 60px rgba(20,26,70,.4);transform:perspective(900px) rotateY(-7deg);transition:transform .5s}
@media(hover:hover){.mphone:hover{transform:perspective(900px) rotateY(5deg)}}
.mscreen{height:100%;border-radius:30px;overflow:hidden;background:#fff;position:relative}
.mscreen iframe{width:100%;height:100%;border:none}
.splashprev{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;color:#fff}
.splashprev .pi{width:84px;height:84px;border-radius:24px;background:rgba(255,255,255,.94);display:grid;place-items:center;font-size:38px;color:var(--vio);font-weight:900;overflow:hidden;box-shadow:0 18px 36px rgba(0,0,0,.25);}
.splashprev .pi img{width:100%;height:100%;object-fit:cover}
.mcard h3{font-size:19px}.mcard p{color:var(--mut);font-size:13.5px;margin-top:4px}
.mclose{margin-top:14px;background:var(--ink);color:#fff;padding:11px 26px;border-radius:99px;font-weight:800}
.menuBtn{display:none}
.sideClose{display:none!important;place-items:center;width:36px;height:36px;border-radius:11px;background:#f0efff;color:var(--vio);font-size:16px;font-weight:900;flex:none;margin-left:auto}
.scrim{display:none;position:fixed;inset:0;background:rgba(18,22,45,.38);z-index:39;opacity:0;pointer-events:none;transition:.25s}
.scrim.on{opacity:1;pointer-events:auto}
.chip3d,.scene,.phone3d{pointer-events:none}
@media(max-width:860px){
 .app{grid-template-columns:1fr}
 aside{position:fixed;inset:0 auto 0 0;width:272px;transform:translateX(-105%);transition:.3s;z-index:40;box-shadow:30px 0 60px rgba(0,0,0,.15)}
 aside.open{transform:none}
 .menuBtn{display:grid;place-items:center;width:38px;height:38px;border-radius:12px;background:#fff;border:1.5px solid var(--line);font-size:17px}
 .chat,.composer{padding-left:14px;padding-right:14px}
 .topbar{padding:12px 14px}
 .hero{padding:4px 4px 0}
 .scene{height:128px}
 .phone3d{width:64px;height:128px;border-radius:18px;padding:5px}
 .screen{border-radius:14px;gap:4px}.screen .pi{width:32px;height:32px;border-radius:10px;font-size:16px}
 .screen b{font-size:10px}.screen small{font-size:7px}
 .hero h1{font-size:27px;margin-top:2px}
 .hero p{font-size:13.5px;margin-top:6px;line-height:1.45}
 .chat{padding-bottom:10px}
 .sideClose{display:grid!important}
 .scrim{display:block}
 .bubble{max-width:calc(100% - 45px);padding:12px 14px;font-size:14.5px}
 .orbs{display:none}
 .hint{display:none}
 .composer{padding-bottom:calc(10px + env(safe-area-inset-bottom))}
}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
</head>
<body>
<div class="orbs"><div class="orb a"></div><div class="orb b"></div><div class="orb c"></div></div>
<div class="app">
 <div class="scrim" id="scrim" onclick="closeSide()"></div>
 <aside id="side">
  <div class="brand"><div class="logo">Z</div><div><b>ZVXAY <span>APK Maker</span></b><small>Chat. Create. Install.</small></div><button class="sideClose" aria-label="Close history" onclick="closeSide()">✕</button></div>
  <button class="newchat" onclick="newChat()">＋ New app</button>
  <div class="side-lbl">Chat history</div>
  <div class="hist" id="hist"></div>
  <div class="side-foot">Real signed APKs, built in the cloud.<br>Free • No sign-up</div>
 </aside>
 <main>
  <div class="topbar">
   <div style="display:flex;align-items:center;gap:11px"><button class="menuBtn" onclick="openSide()">☰</button><span class="t">✨ Create your app</span></div>
   <button class="pvbtn" id="pvBtn" disabled onclick="openPreview()">👁 Preview</button>
  </div>
  <div class="chat" id="chat"><div class="wrap" id="wrap"></div></div>
  <div class="composer"><div class="cwrap">
   <div class="cbox" id="cbox">
    <button class="attach" title="Attach HTML / ZIP / icon" onclick="attachClick()">📎</button>
    <textarea id="input" rows="1" placeholder="Paste link or attach file…"></textarea>
    <button class="send" onclick="send()">➤</button>
   </div>
   <div class="hint">Drop a file anywhere • Link, HTML or ZIP • up to 50 MB</div>
  </div></div>
 </main>
</div>
<input type="file" id="file" hidden>
<div class="modal" id="modal" onclick="if(event.target===this)closePreview()">
 <div class="mcard">
  <h3 id="pvTitle">App preview</h3><p id="pvSub">This is how your app will look</p>
  <div class="mphone"><div class="mscreen" id="pvScreen"></div></div>
  <div class="opts" style="justify-content:center" id="pvOpts"></div>
  <button class="mclose" onclick="closePreview()">Close</button>
 </div>
</div>
<script>
const $=s=>document.querySelector(s), wrap=$('#wrap'), chatEl=$('#chat'), input=$('#input');
let S=null, chats=[]; try{chats=JSON.parse(localStorage.getItem('zvxay_chats')||'[]')}catch(e){chats=[]} let curId=null;
const COLORS=['#6d4aff','#00b8d9','#ff5c9e','#ff8a00','#0a9d58','#141a2e'];
function freshState(){return{stage:'source',kind:null,url:null,file:null,fileName:null,icon:null,iconURL:null,name:null,version:'1.0',color:COLORS[0],jobId:null,done:false}}
function esc(s){return String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function scroll(){setTimeout(()=>chatEl.scrollTop=chatEl.scrollHeight,60)}
function saveHist(title){
  const entry={id:curId,title:title||'New app',when:Date.now(),name:S.name,kind:S.kind,src:S.url||S.fileName,done:S.done};
  const i=chats.findIndex(c=>c.id===curId); if(i>=0)chats[i]=entry; else chats.unshift(entry);
  chats=chats.slice(0,30); localStorage.setItem('zvxay_chats',JSON.stringify(chats)); renderHist();
}
function renderHist(){
  $('#hist').innerHTML=chats.length?chats.map(c=>'<button class="'+(c.id===curId?'on':'')+'" onclick="openHist(\''+c.id+'\')"><span>'+(c.done?'✅ ':'📱 ')+esc(c.title)+'</span><small>'+new Date(c.when).toLocaleDateString()+'</small></button>').join(''):'<div class="none">No apps yet — start below ✨</div>';
}
function openSide(){$('#side').classList.add('open');$('#scrim').classList.add('on')}
function closeSide(){$('#side').classList.remove('open');$('#scrim').classList.remove('on')}
function openHist(id){
  const c=chats.find(x=>x.id===id); if(!c)return;
  newChat(false); curId=id; renderHist();
  closeSide();
}
function hero(){
  wrap.innerHTML='<div class="hero"><div class="scene">'
  +'<div class="chip3d c1">🌐 Website → App</div><div class="chip3d c2">📦 ZIP → App</div><div class="chip3d c3">⚡ Ready in ~1 min</div>'
  +'<div class="phone3d"><div class="screen"><div class="pi" id="heroIcon">Z</div><b id="heroName">Your App</b><small>ZVXAY APK MAKER</small></div></div></div>'
  +'<h1>Turn anything into<br>an <span>Android app</span></h1>'
  +'<p>Send a website link, an HTML file or a ZIP — I will build a real signed APK for you, right here in chat.</p></div>';
}
function newChat(save=true){
  S=freshState(); curId='c'+Date.now(); hero(); renderHist(); updatePreviewBtn();
  closeSide(); input.focus();
}
function attachClick(){const f=$('#file');f.accept='';f.dataset.kind='';f.click()}
function pickFile(kind){
  const f=$('#file');
  f.accept=kind==='html'?'.html,.htm':kind==='zip'?'.zip':'image/png,image/jpeg,image/webp';
  f.dataset.kind=kind; f.click();
}
function msg(html,me=false){
  const d=document.createElement('div'); d.className='msg'+(me?' me':'');
  d.innerHTML='<div class="av">'+(me?'👤':'Z')+'</div><div class="bubble">'+html+'</div>';
  wrap.appendChild(d); scroll(); return d.querySelector('.bubble');
}
function bot(html){return msg(html)}
function me(html){return msg(html,true)}
function typing(ms=750){
  const b=bot('<div class="typing"><i></i><i></i><i></i></div>');
  return new Promise(r=>setTimeout(()=>{b.closest('.msg').remove();r()},ms));
}
async function botSay(html,ms){await typing(ms);return bot(html)}
function fmtSize(n){return n>1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB'}
function updatePreviewBtn(){$('#pvBtn').disabled=!(S&&(S.url||S.file))}
function syncHero(){
  const hi=$('#heroIcon'),hn=$('#heroName');
  if(hi&&S.iconURL)hi.innerHTML='<img src="'+S.iconURL+'">';
  if(hn&&S.name)hn.textContent=S.name;
}
/* ---------- flow ---------- */
async function setSource(kind,data,fileObj){
  if(S.stage==='done'){const keep=S;S=freshState()}
  S.kind=kind;
  if(kind==='web'){S.url=data;me('🔗 '+esc(data))}
  else{S.file=fileObj;S.fileName=fileObj.name;
    me('<div class="filecard"><div class="fi">'+(kind==='html'?'📄':'🗂️')+'</div><div><b>'+esc(fileObj.name)+'</b><small>'+fmtSize(fileObj.size)+' • '+(kind==='html'?'HTML file':'ZIP source')+'</small></div></div>');}
  updatePreviewBtn(); saveHist(S.name||S.url||S.fileName);
  S.stage='icon';
  const b=await botSay('Perfect! 🎉 Now send me your app\'s <b>icon photo (PFP)</b> — it will show on the home screen.<br><span style="color:var(--mut);font-size:13.5px">Square image works best. Or skip and I will design one for you.</span>');
  b.innerHTML+='<div class="opts"><button class="primary" onclick="pickFile(\'icon\')">🖼️ Upload icon photo</button><button onclick="skipIcon()">✨ Design one for me</button></div>';
}
async function setIcon(fileObj){
  S.icon=fileObj; S.iconURL=URL.createObjectURL(fileObj); syncHero();
  me('<img class="att" src="'+S.iconURL+'">');
  askName();
}
async function skipIcon(){me('✨ Design one for me');askName()}
function nameSuggestion(){
  let base='My App';
  if(S.url){try{base=new URL(S.url).hostname.replace(/^www\./,'').split('.')[0]}catch(e){}}
  else if(S.fileName)base=S.fileName.replace(/\.(html?|zip)$/i,'').replace(/[-_]+/g,' ');
  base=base.trim().replace(/\b\w/g,c=>c.toUpperCase()).slice(0,30)||'My App';
  return base;
}
async function askName(){
  S.stage='name'; const sug=nameSuggestion();
  const b=await botSay('Love it! 😍 Now, what should your app be <b>called</b>?<br><span style="color:var(--mut);font-size:13.5px">Type a name below, or tap a suggestion.</span>');
  b.innerHTML+='<div class="opts"><button class="primary" onclick="setName(decodeURIComponent(\''+encodeURIComponent(sug)+'\'))">'+esc(sug)+'</button><button onclick="setName(decodeURIComponent(\''+encodeURIComponent(sug+' App')+'\'))">'+esc(sug)+' App</button></div>';
  input.placeholder='Type your app name…'; input.focus();
}
async function setName(name){
  S.name=(name||'').trim().slice(0,40)||nameSuggestion(); syncHero(); me('📱 '+esc(S.name));
  S.stage='options'; saveHist(S.name);
  const b=await botSay('Great name! 🎨 Pick a <b>theme colour</b> for your app splash, then hit build. Tap <b>👁 Preview</b> above anytime to see how it will look.');
  b.innerHTML+='<div class="swatches">'+COLORS.map(c=>'<button class="sw'+(c===S.color?' on':'')+'" style="background:'+c+'" onclick="setColor(\''+c+'\',this)"></button>').join('')+'</div>'
   +'<div class="opts"><button onclick="setVersion(this)">Version: <b id="verLbl">1.0</b></button>'
   +'<button onclick="openPreview()">👁 Preview app</button>'
   +'<button class="primary" onclick="build()">🚀 Build my APK</button></div>';
  input.placeholder='Ask anything, or press Build…';
}
function setColor(c,el){S.color=c;document.querySelectorAll('.sw').forEach(s=>s.classList.remove('on'));el.classList.add('on')}
function setVersion(el){
  const vs=['1.0','1.1','2.0','3.0']; const i=(vs.indexOf(S.version)+1)%vs.length;
  S.version=vs[i]; const l=document.getElementById('verLbl'); if(l)l.textContent=S.version;
}
/* ---------- preview ---------- */
function openPreview(){
  if(!S||!(S.url||S.file))return;
  $('#pvTitle').textContent=(S.name||'Your app')+' preview';
  const scr=$('#pvScreen'), opts=$('#pvOpts');
  const splash='<div class="splashprev" style="background:linear-gradient(165deg,'+S.color+',#00b8d9)"><div class="pi">'
    +(S.iconURL?'<img src="'+S.iconURL+'">':esc((S.name||'A')[0].toUpperCase()))+'</div><b style="font-size:19px">'+esc(S.name||'Your App')+'</b><small style="opacity:.85;font-weight:700">v'+S.version+' • ZVXAY</small></div>';
  scr.innerHTML=splash;
  opts.innerHTML='<button onclick="pvSplash()">🎨 Splash screen</button>'
    +(S.kind==='web'||S.kind==='html'?'<button class="primary" onclick="pvLive()">📱 Open app screen</button>':'');
  $('#pvSub').textContent=S.kind==='zip'?'Splash preview — your ZIP opens full-screen inside':'Splash preview — tap Open app screen to see it live';
  $('#modal').classList.add('open');
}
function pvSplash(){openPreview()}
function pvLive(){
  const scr=$('#pvScreen');
  if(S.kind==='web')scr.innerHTML='<iframe src="'+esc(S.url)+'" sandbox="allow-scripts allow-same-origin allow-forms"></iframe>';
  else if(S.kind==='html'&&S.file)scr.innerHTML='<iframe src="'+URL.createObjectURL(S.file)+'" sandbox="allow-scripts allow-same-origin"></iframe>';
}
function closePreview(){$('#modal').classList.remove('open')}
/* ---------- build ---------- */
async function build(){
  if(S.stage==='building')return; S.stage='building';
  me('🚀 Build my APK');
  const steps=['Preparing your app','Designing icon & splash','Compiling Android package','Signing your APK','Final checks'];
  const b=await botSay('Building <b>'+esc(S.name)+'</b> for you… sit back ✨<div class="steps">'
    +steps.map((s,i)=>'<div class="step" id="st'+i+'"><span class="dot"></span>'+s+'</div>').join('')
    +'</div><div class="bar"><i id="pbar"></i></div>',600);
  const setStep=i=>{steps.forEach((_,j)=>{const el=document.getElementById('st'+j);if(!el)return;
    el.className='step '+(j<i?'done':j===i?'doing':'');
    el.querySelector('.dot').textContent=j<i?'✓':''});
    const bar=document.getElementById('pbar'); if(bar)bar.style.width=Math.min(96,(i/steps.length)*100+12)+'%';};
  setStep(0);
  const fd=new FormData();
  fd.append('app_name',S.name); fd.append('version_name',S.version); fd.append('theme_color',S.color);
  if(S.icon)fd.append('icon',S.icon);
  let endpoint='/build';
  if(S.kind==='web')fd.append('url',S.url);
  else if(S.kind==='html'){endpoint='/build-html';fd.append('html_file',S.file)}
  else{endpoint='/build-source';fd.append('source_zip',S.file)}
  let jobId=null;
  try{
    setStep(1);
    let res;
    try{res=await fetch(endpoint,{method:'POST',body:fd,redirect:'follow'})}
    catch(e){await new Promise(r=>setTimeout(r,3500));res=await fetch(endpoint,{method:'POST',body:fd,redirect:'follow'})}
    const m=res.url.match(/status\/([a-z0-9]+)/i);
    if(m)jobId=m[1];
    if(!jobId)throw new Error('Builder did not accept the build. Please try again.');
  }catch(e){return buildFail(e.message)}
  S.jobId=jobId; setStep(2);
  const t0=Date.now();
  const timer=setInterval(()=>{const el=Date.now()-t0;
    if(el>18000)setStep(3); if(el>42000)setStep(4);},1000);
  while(true){
    await new Promise(r=>setTimeout(r,2500));
    let st;
    try{st=await (await fetch('/api/status/'+jobId)).json()}catch(e){continue}
    if(st.status==='done'){clearInterval(timer);setStep(steps.length);
      const bar=document.getElementById('pbar'); if(bar)bar.style.width='100%';
      S.done=true; S.stage='done'; saveHist(S.name); confetti();
      await botSay('🎉 <b>'+esc(S.name)+'</b> is ready! Your real signed APK is built.<br>'
        +'<a class="dlbtn" href="/download/'+jobId+'">⬇️ Download APK</a>'
        +'<div class="opts"><button onclick="openPreview()">👁 Preview</button><button onclick="newChat()">＋ Build another app</button></div>'
        +'<p style="color:var(--mut);font-size:13px;margin-top:10px">If your phone asks about “unknown sources”, tap Allow — normal for apps outside the Play Store.</p>',500);
      return;
    }
    if(st.status==='error'||st.status==='missing'){clearInterval(timer);return buildFail(st.error||'The build did not finish.')}
    if(Date.now()-t0>600000){clearInterval(timer);return buildFail('This is taking too long — please try again.')}
  }
}
async function buildFail(err){
  S.stage='options';
  const b=await botSay('😢 Oops — '+esc(err||'something went wrong.'));
  b.innerHTML+='<div class="opts"><button class="primary" onclick="build()">↻ Try again</button><button onclick="newChat()">＋ Start over</button></div>';
}
function confetti(){
  const c=document.createElement('div');c.className='confetti';document.body.appendChild(c);
  const cols=['#6d4aff','#00b8d9','#ff5c9e','#ffb300','#0a9d58'];
  for(let i=0;i<70;i++){const p=document.createElement('i');
    p.style.left=Math.random()*100+'vw';p.style.background=cols[i%5];
    p.style.animationDuration=(2.2+Math.random()*1.8)+'s';p.style.animationDelay=(Math.random()*.5)+'s';
    p.style.transform='rotate('+Math.random()*360+'deg)';c.appendChild(p)}
  setTimeout(()=>c.remove(),4800);
}
/* ---------- input handling ---------- */
function handleFile(f,forceKind){
  if(!f||S.stage==='building')return;
  const name=f.name.toLowerCase();
  if(forceKind==='icon'||/^image\//.test(f.type)){ if(S.stage==='icon'||forceKind==='icon')return setIcon(f); }
  if(f.size>50*1024*1024){bot('😢 That file is larger than <b>50 MB</b> — please remove heavy files and try again.');return}
  if(name.endsWith('.html')||name.endsWith('.htm'))return setSource('html',null,f);
  if(name.endsWith('.zip'))return setSource('zip',null,f);
  bot('🤔 I can build from a <b>website link</b>, an <b>HTML file</b> or a <b>ZIP</b> of your site source. Try one of those!');
}
$('#file').addEventListener('change',e=>{handleFile(e.target.files[0],e.target.dataset.kind);e.target.value=''});
async function send(){
  const text=input.value.trim(); if(!text||S.stage==='building')return;
  input.value=''; input.style.height='42px';
  if(S.stage==='name')return setName(text);
  if(S.stage==='source'||S.stage==='done'){
    let url=text.replace(/\s+/g,'');
    if(!/^https?:\/\//i.test(url))url='https://'+url;
    try{const u=new URL(url); if(!u.hostname.includes('.'))throw 0; return setSource('web',u.href)}
    catch(e){me(esc(text));return botSay('🤔 That does not look like a website link. Paste something like <b>example.com</b> — or attach an HTML / ZIP file with 📎')}
  }
  if(S.stage==='icon'){me(esc(text));return botSay('🖼️ Send the icon photo with the 📎 button, or tap <b>Design one for me</b> above.')}
  me(esc(text));
  return botSay('✨ Ready when you are — tap <b>👁 Preview</b> to see your app, or <b>🚀 Build my APK</b> to create it.');
}
input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}});
input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.max(42,Math.min(110,input.scrollHeight))+'px'});
const cbox=$('#cbox');
['dragover','dragenter'].forEach(ev=>document.addEventListener(ev,e=>{e.preventDefault();cbox.classList.add('drag')}));
['dragleave','drop'].forEach(ev=>document.addEventListener(ev,e=>{e.preventDefault();cbox.classList.remove('drag')}));
document.addEventListener('drop',e=>{const f=e.dataTransfer.files[0];if(f)handleFile(f)});
document.addEventListener('paste',e=>{
  const f=[...(e.clipboardData||{}).files||[]][0];
  if(f&&(S.stage==='icon'||/^image\//.test(f.type))){e.preventDefault();handleFile(f)}
});
newChat();
</script>
</body>
</html>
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


@app.route("/ping")
def ping():
    return "ok"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8090"))
    app.run(host="0.0.0.0", port=port, threaded=True)
