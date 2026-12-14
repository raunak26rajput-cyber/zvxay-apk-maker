"""Web2APK builder: builds signed WebView APKs two ways.

1. build_apk        - the app opens a live website URL (WebView).
2. build_source_apk - the website's own source files (HTML/CSS/JS) are
                      bundled inside the APK's assets, so the app works
                      fully offline.

Both use the manual Android build chain (aapt2 -> javac -> d8 -> zipalign
-> apksigner). Needs a JDK 17 and the Android SDK (platform 34,
build-tools 34.0.0), resolved from env vars or the bundled toolchain/.
"""
import os
import re
import shutil
import subprocess
import xml.sax.saxutils as sax
from urllib.parse import urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
TOOLCHAIN = os.path.join(BASE, "toolchain")
JAVA_HOME = os.environ.get("WEB2APK_JAVA_HOME") or os.path.join(TOOLCHAIN, "jdk")
ANDROID_HOME = os.environ.get("ANDROID_HOME") or os.path.join(TOOLCHAIN, "android-sdk")
BT = os.path.join(ANDROID_HOME, "build-tools", "34.0.0")
ANDROID_JAR = os.path.join(ANDROID_HOME, "platforms", "android-34", "android.jar")
KEYSTORE = os.path.join(TOOLCHAIN, "apkmaker.keystore")
KS_PASS_FILE = os.path.join(TOOLCHAIN, "keystore-password.txt")

_COMMON_JAVA_TAIL = r'''
    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == FILE_CHOOSER_REQUEST && fileCallback != null) {
            Uri[] result = null;
            if (resultCode == RESULT_OK && data != null) {
                result = WebChromeClient.FileChooserParams.parseResult(resultCode, data);
            }
            fileCallback.onReceiveValue(result);
            fileCallback = null;
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
        }
        super.onDestroy();
    }
}
'''

_URL_ACTIVITY = r'''
package __PACKAGE__;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.KeyEvent;
import android.webkit.DownloadListener;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class MainActivity extends Activity {

    private static final String HOME_URL = "__URL__";
    private static final String HOME_HOST = "__HOST__";
    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private static final int FILE_CHOOSER_REQUEST = 1001;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (url.contains(HOME_HOST)) {
                    return false;
                }
                if (url.startsWith("http://") || url.startsWith("https://")) {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                    return true;
                }
                return false;
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView webView,
                    ValueCallback<Uri[]> filePathCallback,
                    FileChooserParams fileChooserParams) {
                if (fileCallback != null) {
                    fileCallback.onReceiveValue(null);
                }
                fileCallback = filePathCallback;
                try {
                    startActivityForResult(fileChooserParams.createIntent(), FILE_CHOOSER_REQUEST);
                } catch (Exception e) {
                    fileCallback = null;
                    return false;
                }
                return true;
            }
        });

        web.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent,
                    String contentDisposition, String mimeType, long contentLength) {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            }
        });

        if (savedInstanceState == null) {
            web.loadUrl(HOME_URL);
        } else {
            web.restoreState(savedInstanceState);
        }
    }
''' + _COMMON_JAVA_TAIL

_SOURCE_ACTIVITY = r'''
package __PACKAGE__;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.KeyEvent;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class MainActivity extends Activity {

    private static final String HOME_URL = "file:///android_asset/www/index.html";
    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private static final int FILE_CHOOSER_REQUEST = 1001;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setAllowFileAccessFromFileURLs(true);
        s.setAllowUniversalAccessFromFileURLs(true);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (url.startsWith("file://")) {
                    return false;
                }
                if (url.startsWith("http://") || url.startsWith("https://")) {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                    return true;
                }
                return false;
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView webView,
                    ValueCallback<Uri[]> filePathCallback,
                    FileChooserParams fileChooserParams) {
                if (fileCallback != null) {
                    fileCallback.onReceiveValue(null);
                }
                fileCallback = filePathCallback;
                try {
                    startActivityForResult(fileChooserParams.createIntent(), FILE_CHOOSER_REQUEST);
                } catch (Exception e) {
                    fileCallback = null;
                    return false;
                }
                return true;
            }
        });

        if (savedInstanceState == null) {
            web.loadUrl(HOME_URL);
        } else {
            web.restoreState(savedInstanceState);
        }
    }
''' + _COMMON_JAVA_TAIL

MANIFEST = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="__PACKAGE__"
    android:versionCode="1"
    android:versionName="__VERSION__">

    <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="34" />
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />

    <application
        android:label="__LABEL__"
        android:icon="@mipmap/ic_launcher"
        android:roundIcon="@mipmap/ic_launcher"
        android:hardwareAccelerated="true"
        android:usesCleartextTraffic="__CLEARTEXT__"
        android:theme="@android:style/Theme.NoTitleBar">

        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:configChanges="orientation|screenSize|keyboardHidden">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
'''


def _run(cmd, cwd, env):
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd[:2])} ...\n{p.stdout[-1500:]}\n{p.stderr[-1500:]}")
    return p


def _make_icons(res_dir, app_name, icon_path, theme_color=None):
    from PIL import Image, ImageDraw, ImageFont
    sizes = [('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)]
    src = None
    if icon_path and os.path.exists(icon_path):
        try:
            src = Image.open(icon_path).convert('RGBA')
        except Exception:
            src = None
    for name, size in sizes:
        d = os.path.join(res_dir, f'mipmap-{name}')
        os.makedirs(d, exist_ok=True)
        out = os.path.join(d, 'ic_launcher.png')
        if src is not None:
            src.resize((size, size), Image.LANCZOS).save(out)
            continue
        bg=tuple(int(theme_color[i:i+2],16) for i in (1,3,5)) if theme_color else (109,74,255)
        img = Image.new('RGB', (size, size), bg)
        dr = ImageDraw.Draw(img)
        dr.rounded_rectangle([size * 0.06, size * 0.06, size * 0.94, size * 0.94],
                             radius=size // 6, outline=(255,255,255), width=max(2, size // 24))
        letter = (app_name or 'A').strip()[:1].upper() or 'A'
        try:
            f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', int(size * 0.55))
        except Exception:
            f = ImageFont.load_default()
        dr.text((size / 2, size / 2), letter, font=f, fill=(255,255,255), anchor='mm')
        img.save(out)


def ensure_keystore():
    if os.path.exists(KEYSTORE):
        return
    os.makedirs(TOOLCHAIN, exist_ok=True)
    import secrets, string
    pw = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(20))
    with open(KS_PASS_FILE, 'w') as fh:
        fh.write(pw)
    os.chmod(KS_PASS_FILE, 0o600)
    env = dict(os.environ, JAVA_HOME=JAVA_HOME, PATH=os.path.join(JAVA_HOME, 'bin') + ':' + os.environ.get('PATH', ''))
    _run([os.path.join(JAVA_HOME, 'bin', 'keytool'), '-genkeypair', '-keystore', KEYSTORE,
          '-alias', 'apkmaker', '-keyalg', 'RSA', '-keysize', '2048', '-validity', '10000',
          '-storepass', pw, '-keypass', pw, '-dname', 'CN=APK Maker, O=ZVXAY, C=IN'],
         cwd=TOOLCHAIN, env=env)


def _build(job_dir, app_name, icon_path, java_src, cleartext, assets_dir=None, version_name='1.0', theme_color=None):
    """Shared pipeline: manifest + icons + java -> signed APK in job_dir."""
    ensure_keystore()
    job_id = os.path.basename(job_dir.rstrip('/'))
    package = 'com.apkmaker.u' + re.sub(r'[^a-z0-9]', '', job_id.lower())[:10]

    proj = os.path.join(job_dir, 'proj')
    src_dir = os.path.join(proj, 'src', *package.split('.'))
    res_dir = os.path.join(proj, 'res')
    for d in (src_dir, res_dir, os.path.join(proj, 'gen'), os.path.join(proj, 'classes'), os.path.join(proj, 'dex')):
        os.makedirs(d, exist_ok=True)

    with open(os.path.join(proj, 'AndroidManifest.xml'), 'w') as fh:
        fh.write(MANIFEST.replace('__PACKAGE__', package)
                         .replace('__LABEL__', sax.escape(app_name, {'"': '&quot;'}))
                         .replace('__CLEARTEXT__', cleartext).replace('__VERSION__', version_name or '1.0'))
    with open(os.path.join(src_dir, 'MainActivity.java'), 'w') as fh:
        fh.write(java_src.replace('__PACKAGE__', package))
    _make_icons(res_dir, app_name, icon_path, theme_color)

    env = dict(os.environ, JAVA_HOME=JAVA_HOME,
               PATH=os.path.join(JAVA_HOME, 'bin') + ':' + os.environ.get('PATH', ''))
    aapt2 = os.path.join(BT, 'aapt2')
    _run([aapt2, 'compile', '--dir', 'res', '-o', 'compiled.zip'], proj, env)
    link_cmd = [aapt2, 'link', '-o', 'app-unsigned.apk', '-I', ANDROID_JAR,
                '--manifest', 'AndroidManifest.xml', 'compiled.zip', '--java', 'gen']
    if assets_dir:
        link_cmd += ['-A', assets_dir]
    _run(link_cmd, proj, env)
    r_java = None
    for root, _dirs, files in os.walk(os.path.join(proj, 'gen')):
        for f in files:
            if f == 'R.java':
                r_java = os.path.join(root, f)
    classes = []
    javac = os.path.join(JAVA_HOME, 'bin', 'javac')
    _run([javac, '-cp', ANDROID_JAR, '-d', 'classes', r_java,
          os.path.join(src_dir, 'MainActivity.java')], proj, env)
    for root, _dirs, files in os.walk(os.path.join(proj, 'classes')):
        for f in files:
            if f.endswith('.class'):
                classes.append(os.path.join(root, f))
    _run([os.path.join(BT, 'd8'), '--lib', ANDROID_JAR, '--output', 'dex'] + classes, proj, env)
    shutil.copy(os.path.join(proj, 'app-unsigned.apk'), os.path.join(proj, 'app-with-dex.apk'))
    _run(['zip', '-q', os.path.join(proj, 'app-with-dex.apk'), 'classes.dex'],
         os.path.join(proj, 'dex'), env)
    _run([os.path.join(BT, 'zipalign'), '-f', '-p', '4', 'app-with-dex.apk', 'app-aligned.apk'], proj, env)
    with open(KS_PASS_FILE) as fh:
        pw = fh.read().strip()
    out_apk = os.path.join(job_dir, 'app.apk')
    _run([os.path.join(BT, 'apksigner'), 'sign', '--ks', KEYSTORE, '--ks-pass', f'pass:{pw}',
          '--key-pass', f'pass:{pw}', '--out', out_apk, 'app-aligned.apk'], proj, env)
    _run([os.path.join(BT, 'apksigner'), 'verify', out_apk], proj, env)
    return out_apk


def build_apk(job_dir, url, app_name, icon_path=None, version_name='1.0', theme_color=None):
    """URL mode: the app opens the live website."""
    parsed = urlparse(url)
    java_src = (_URL_ACTIVITY
                .replace('__URL__', url.replace('\\', '\\\\').replace('"', '\\"'))
                .replace('__HOST__', parsed.netloc.replace('"', '')))
    cleartext = 'true' if parsed.scheme == 'http' else 'false'
    return _build(job_dir, app_name, icon_path, java_src, cleartext, version_name=version_name, theme_color=theme_color)


def build_source_apk(job_dir, app_name, icon_path, www_dir, version_name='1.0', theme_color=None):
    """Source mode: bundle the website files (www_dir must contain
    index.html) into the APK under assets/www/ - fully offline app."""
    if not os.path.isfile(os.path.join(www_dir, 'index.html')):
        raise RuntimeError('index.html nahi mila source ke root me')
    assets_dir = os.path.join(job_dir, 'proj_assets')
    www_dest = os.path.join(assets_dir, 'www')
    if os.path.exists(assets_dir):
        shutil.rmtree(assets_dir)
    shutil.copytree(www_dir, www_dest)
    return _build(job_dir, app_name, icon_path, _SOURCE_ACTIVITY, 'false', assets_dir=assets_dir, version_name=version_name, theme_color=theme_color)
