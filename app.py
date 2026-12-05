"""ZVXAY APK Maker - Flask site: users enter their website URL and app name,
the server builds a real signed WebView APK and offers the download."""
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
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

jobs = {}
_build_lock = threading.Lock()

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ZVXAY APK Maker — Website ko App me Badlo</title>
<style>
:root{--gold:#f5c542;--gold2:#e09c1a;--bg:#060b1a;--card:rgba(16,28,58,.72);--line:rgba(90,120,200,.28);--txt:#e9edf7;--mut:#9aa7c2;--acc:#f5c542}
*{margin:0;padding:0;box-sizing:border-box;font-family:'Segoe UI',system-ui,sans-serif}
body{background:var(--bg);color:var(--txt);overflow-x:hidden}
.aurora{position:fixed;inset:0;z-index:-2;background:radial-gradient(700px 420px at 15% -5%,rgba(64,100,255,.35),transparent 60%),radial-gradient(800px 500px at 90% 10%,rgba(245,197,66,.20),transparent 60%),radial-gradient(900px 600px at 50% 110%,rgba(140,60,255,.22),transparent 60%),#060b1a}
.blob{position:fixed;border-radius:50%;filter:blur(70px);opacity:.5;z-index:-1;animation:drift 16s ease-in-out infinite alternate}
.b1{width:340px;height:340px;background:#274bdb;top:-80px;left:-60px}.b2{width:300px;height:300px;background:#8a5a00;bottom:-90px;right:-40px;animation-delay:-6s}
@keyframes drift{from{transform:translate(0,0) scale(1)}to{transform:translate(50px,36px) scale(1.13)}}
.wrap{max-width:1080px;margin:0 auto;padding:0 18px}
nav{display:flex;align-items:center;justify-content:space-between;padding:18px 0}
.logo{font-weight:800;font-size:20px}.logo span{color:var(--gold)}
.hero{text-align:center;padding:30px 0 4px}
.badge{display:inline-block;padding:6px 14px;border:1px solid var(--line);border-radius:99px;font-size:12.5px;color:var(--gold);background:rgba(245,197,66,.07)}
h1{font-size:clamp(31px,6vw,50px);line-height:1.12;margin:15px 0 10px;font-weight:900}
h1 .grad{background:linear-gradient(92deg,var(--gold),#ffdf7e 45%,var(--gold2));-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{color:var(--mut);font-size:clamp(15px,2.4vw,17.5px);max-width:600px;margin:0 auto}
.builder{display:grid;grid-template-columns:1.15fr .85fr;gap:22px;margin:28px 0;align-items:start}
@media(max-width:820px){.builder{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:24px;backdrop-filter:blur(10px);box-shadow:0 24px 60px rgba(0,0,0,.45)}
.card h2{font-size:19px}.hint{color:var(--mut);font-size:13px;margin:4px 0 8px}
label{display:block;font-size:13px;color:var(--mut);margin:15px 0 6px}
input[type=text]{width:100%;padding:13px 14px;border-radius:11px;border:1px solid #2b4176;background:rgba(7,13,30,.85);color:#fff;font-size:16px;outline:none}
input[type=text]:focus{border-color:var(--acc);box-shadow:0 0 0 3px rgba(245,197,66,.18)}
input[type=file]{width:100%;color:var(--mut);font-size:14px}
.swatches{display:flex;gap:9px}.sw{width:32px;height:32px;border-radius:50%;cursor:pointer;border:2px solid transparent}
.sw.on{border-color:#fff;transform:scale(1.12)}
button.build{width:100%;margin-top:24px;padding:16px;border:none;border-radius:13px;cursor:pointer;font-size:17px;font-weight:800;color:#161616;background:linear-gradient(135deg,var(--gold),var(--gold2));box-shadow:0 12px 30px rgba(245,197,66,.28)}
.err{background:#3d1420;border:1px solid #7c2740;color:#ffb3c2;padding:11px 14px;border-radius:10px;font-size:14px;margin-bottom:12px}
.phone-col{display:flex;flex-direction:column;align-items:center;gap:12px}
.phone{width:250px;height:510px;border-radius:38px;background:#0a0f22;border:3px solid #2c3d6e;box-shadow:0 30px 70px rgba(0,0,0,.6);overflow:hidden;position:relative;animation:floaty 5.5s ease-in-out infinite}
@keyframes floaty{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
.notch{position:absolute;top:9px;left:50%;transform:translateX(-50%);width:86px;height:19px;background:#05070f;border-radius:99px;z-index:3}
.p-status{height:34px;display:flex;align-items:flex-end;justify-content:space-between;padding:0 18px 3px;font-size:10.5px;color:#101010;background:var(--acc)}
.p-head{display:flex;align-items:center;gap:9px;padding:11px 13px;background:var(--acc);color:#101010}
.p-icon{width:34px;height:34px;border-radius:9px;background:#0d1b3e;color:var(--gold);display:flex;align-items:center;justify-content:center;font-weight:900;font-size:17px;overflow:hidden;flex:none}
.p-icon img{width:100%;height:100%;object-fit:cover}
.p-name{font-weight:800;font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p-url{font-size:11px;opacity:.75;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p-body{padding:16px 14px;color:#c6cfe4;font-size:12.5px;line-height:1.65}
.skl{height:11px;border-radius:6px;background:#1b2a52;margin:9px 0;animation:pulse 1.6s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:.55}50%{opacity:1}}
.phone-cap{color:var(--mut);font-size:12.5px}
.feats{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:6px 0 30px}
@media(max-width:820px){.feats{grid-template-columns:1fr 1fr}}
@media(max-width:520px){.feats{grid-template-columns:1fr}}
.feat{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:19px}
.feat .ic{font-size:25px}.feat h3{font-size:15.5px;margin:9px 0 5px}.feat p{color:var(--mut);font-size:13.5px;line-height:1.6}
.sec-t{font-size:23px;font-weight:850;text-align:center;margin-top:10px}
.sec-s{color:var(--mut);text-align:center;font-size:14px;margin:7px 0 20px}
footer{text-align:center;color:#5f6f95;font-size:12.5px;padding:26px 0}
</style>
</head>
<body>
<div class="aurora"></div><div class="blob b1"></div><div class="blob b2"></div>
<div class="wrap">
  <nav><div class="logo">ZVXAY <span>APK Maker</span></div></nav>
  <div class="hero">
    <span class="badge">✨ 100% FREE • NO CODING • ASAL APK</span>
    <h1>Website ko <span class="grad">Android App</span><br>me badlo, palak jhapakte</h1>
    <p>Sirf apni website ka link dalo — server tumhara asal Android app (APK) bana kar dega. Na coding, na setup, na paisa.</p>
  </div>
  <div class="builder">
    <form class="card" action="/build" method="post" enctype="multipart/form-data">
      <h2>🚀 Apni App Banao</h2>
      <p class="hint">Details bharo — right side me live preview dikhega.</p>
      {% if error %}<div class="err">{{ error }}</div>{% endif %}
      <label>Website ka URL</label>
      <input type="text" id="url" name="url" placeholder="example.com" required autocomplete="off">
      <label>App ka naam</label>
      <input type="text" id="appname" name="app_name" placeholder="My App" maxlength="40" autocomplete="off">
      <label>App icon (optional, PNG/JPG)</label>
      <input type="file" id="icon" name="icon" accept="image/png,image/jpeg,image/webp">
      <label>App ka theme rang (preview ke liye)</label>
      <div class="swatches" id="swatches"></div>
      <button class="build" type="submit">📱 APK Banao — Free</button>
    </form>
    <div class="phone-col">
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
  <div class="sec-t">⭐ Premium Features</div>
  <div class="sec-s">Chhoti si app, bade kaam</div>
  <div class="feats">
    <div class="feat"><div class="ic">⚡</div><h3>Super Fast</h3><p>App halki aur tez — website palak jhapakte khulti hai.</p></div>
    <div class="feat"><div class="ic">🔐</div><h3>Login Ready</h3><p>Website ka login, form aur dashboard — sab app ke andar chalega.</p></div>
    <div class="feat"><div class="ic">📤</div><h3>Upload Support</h3><p>Photo/file upload wala button bhi app me chalega.</p></div>
    <div class="feat"><div class="ic">🎨</div><h3>Apna Icon</h3><p>Khud ka icon lagao — app bilkul tumhari brand jaisi lagegi.</p></div>
    <div class="feat"><div class="ic">⬇️</div><h3>Download Support</h3><p>Website ki file downloads bhi app se ho jayengi.</p></div>
    <div class="feat"><div class="ic">🆓</div><h3>Bilkul Free</h3><p>Koi sign-up nahi, koi charge nahi, koi watermark nahi.</p></div>
  </div>
  <footer>© 2026 ZVXAY APK Maker • Made with ❤️ in India</footer>
</div>
<script>
const $=id=>document.getElementById(id);
const colors=['#f5c542','#22c55e','#3b82f6','#a855f7','#ef4444','#06b6d4'];
let iconURL=null;
const sw=$('swatches');
colors.forEach((c,i)=>{const d=document.createElement('div');d.className='sw'+(i===0?' on':'');d.style.background=c;
d.onclick=()=>{document.querySelectorAll('.sw').forEach(x=>x.classList.remove('on'));d.classList.add('on');
document.documentElement.style.setProperty('--acc',c);$('pHead').style.background=c;$('pStatus').style.background=c;};sw.appendChild(d);});
function sync(){const n=$('appname').value.trim()||'My App';const u=$('url').value.trim()||'example.com';
$('pName').textContent=n;$('pUrl').textContent=u.replace(/^https?:\/\//,'');
if(!iconURL)$('pIcon').textContent=n.charAt(0).toUpperCase()||'A';}
$('icon').addEventListener('change',e=>{const f=e.target.files[0];if(!f)return;iconURL=URL.createObjectURL(f);$('pIcon').innerHTML='<img src="'+iconURL+'">';});
$('appname').addEventListener('input',sync);$('url').addEventListener('input',sync);sync();
</script>
</body>
</html>
"""

STATUS_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>APK Status — ZVXAY APK Maker</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:'Segoe UI',system-ui,sans-serif}
body{background:#060b1a;color:#e9edf7;min-height:100vh}
.wrap{max-width:520px;margin:0 auto;padding:40px 18px;text-align:center}
h1{font-size:23px}h1 span{color:#f5c542}
.card{background:rgba(16,28,58,.75);border:1px solid rgba(90,120,200,.3);border-radius:18px;padding:30px 20px;margin-top:22px}
.spin{font-size:44px;animation:sp 1.2s linear infinite;display:inline-block}
@keyframes sp{to{transform:rotate(360deg)}}
.big{font-size:46px}
p{color:#9aa7c2;font-size:15px;margin-top:12px;line-height:1.6}
a.btn{display:block;margin-top:20px;padding:15px;border-radius:12px;text-decoration:none;background:linear-gradient(135deg,#f5c542,#e09c1a);color:#161616;font-size:17px;font-weight:800}
a.ghost{display:block;margin-top:12px;color:#9aa7c2;font-size:14px}
.err{color:#ff9db1;word-break:break-word;font-size:13px}
</style>
</head>
<body>
<div class="wrap">
  <h1>ZVXAY <span>APK Maker</span></h1>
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
        with _build_lock:  # one build at a time - the host is small
            apk = builder.build_apk(job_dir, url, app_name, icon_path)
        jobs[job_id].update(status="done", apk=apk)
    except Exception as e:
        jobs[job_id].update(status="error", error=str(e)[:400])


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
    job_id = secrets.token_hex(5)
    job_dir = os.path.join(BUILDS, job_id)
    os.makedirs(job_dir, exist_ok=True)
    icon_path = None
    icon = request.files.get("icon")
    if icon and icon.filename:
        ext = os.path.splitext(icon.filename)[1].lower()
        if ext in (".png", ".jpg", ".jpeg", ".webp"):
            icon_path = os.path.join(job_dir, "icon" + ext)
            icon.save(icon_path)
    jobs[job_id] = {"status": "building", "app_name": app_name, "url": url, "error": None, "apk": None}
    threading.Thread(target=_worker, args=(job_id, url, app_name, icon_path), daemon=True).start()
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
