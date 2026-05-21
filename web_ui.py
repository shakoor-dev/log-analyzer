#!/usr/bin/env python3
"""
web_ui.py

Lightweight local web UI (single-file) for the log generator and analyzer.
- Small SPA frontend (no external assets)
- Optional Basic Authentication (--user/--pass)
- Optional HTTPS if you provide --certfile and --keyfile (see run.md for openssl example)

Run:
    python web_ui.py [--host HOST] [--port PORT] [--user USER --pass PASS] [--certfile CERT --keyfile KEY]

Open the URL shown in the console in your browser.
"""
from __future__ import annotations
import io
import os
import sys
import shutil
import socketserver
import ssl
import base64
import html
import traceback
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from datetime import datetime
import contextlib
import secrets
import time
from typing import Any, Dict, Optional, Tuple

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(ROOT, 'scripts')
UPLOADS_DIR = os.path.join(ROOT, 'uploads')
if not os.path.exists(UPLOADS_DIR):
    os.makedirs(UPLOADS_DIR, exist_ok=True)

# Ensure project modules are importable
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

try:
    import generate_test_log as gen
except Exception:
    gen = None
try:
    import log_analyzer
except Exception:
    log_analyzer = None

# Defaults (can be overridden by CLI)
HOST = '127.0.0.1'
PORT = 8000
AUTH_CREDENTIALS: tuple[str, str] | None = None
CERTFILE: str | None = None
KEYFILE: str | None = None

# Session store: session_id -> {user, csrf, expires}
SESSIONS: Dict[str, Dict[str, Any]] = {}
SESSION_TTL = 60 * 60  # 1 hour


def _create_session(username: str) -> Tuple[str, str]:
    session_id = secrets.token_urlsafe(24)
    csrf = secrets.token_urlsafe(24)
    expires = time.time() + SESSION_TTL
    SESSIONS[session_id] = {'user': username, 'csrf': csrf, 'expires': expires}
    return session_id, csrf


def _get_session_from_headers(headers) -> Optional[Dict[str, Any]]:
    cookie = headers.get('Cookie')
    if not cookie:
        return None
    # parse simple cookie string
    parts = [p.strip() for p in cookie.split(';')]
    for p in parts:
        if p.startswith('session='):
            sid = p.split('=', 1)[1]
            s = SESSIONS.get(sid)
            if not s:
                return None
            # check expiry
            if s.get('expires', 0) < time.time():
                try:
                    del SESSIONS[sid]
                except Exception:
                    pass
                return None
            return {'id': sid, **s}
    return None


# Single-file SPA HTML (improved)
INDEX_HTML = '''
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>Log Generator & Analyzer</title>
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <style>
    :root{--bg:#f4f6f8;--card:#fff;--muted:#6b7280;--accent:#0b5fff}
    body{font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,Arial, sans-serif;background:var(--bg);margin:0;padding:24px}
    .container{max-width:900px;margin:0 auto}
    header{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}
    h1{font-size:20px;margin:0}
    .card{background:var(--card);border-radius:8px;padding:16px;margin-bottom:12px;box-shadow:0 1px 3px rgba(16,24,40,0.04)}
    label{display:block;margin:8px 0;color:#111827}
    input[type=text], input[type=password], input[type=number], input[type=file]{padding:8px;border:1px solid #e6e9ef;border-radius:6px;width:100%;box-sizing:border-box}
    .row{display:flex;gap:12px}
    .col{flex:1}
    button{background:var(--accent);color:#fff;border:none;padding:8px 12px;border-radius:6px;cursor:pointer}
    button[disabled]{opacity:0.5;cursor:not-allowed}
    pre{background:#0f172a;color:#e6eef8;padding:12px;border-radius:6px;overflow:auto}
    .muted{color:var(--muted);font-size:0.9em}
    .small{font-size:0.85em;color:#374151}
    .status{padding:8px;border-radius:6px;margin-top:8px}
    .ok{background:#ecfdf5;color:#065f46}
    .err{background:#ffefef;color:#7f1d1d}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Log Generator & Analyzer</h1>
      <div class="muted">Local tool — runs on your machine</div>
    </header>

    <div id="auth_card" class="card">
      <h3>Login</h3>
      <p class="small">If the server was started with credentials, log in to obtain a session and CSRF token.</p>
      <label>Username: <input id="ui_user" type="text" placeholder="admin" /></label>
      <label>Password: <input id="ui_pass" type="password" placeholder="secret" /></label>
      <div class="row">
        <div class="col"><button id="btn_login">Log in</button></div>
        <div class="col"><button id="btn_logout">Log out</button></div>
      </div>
      <div id="auth_status" class="muted"></div>
    </div>

    <div class="card">
      <h3>Generate sample log</h3>
      <div class="row">
        <div class="col"><label>Lines: <input id="gen_count" type="number" value="1000" min="1"/></label></div>
        <div class="col"><label>Output filename: <input id="gen_output" type="text" value="sample.log"/></label></div>
      </div>
      <div class="row" style="margin-top:8px">
        <button id="btn_gen">Generate</button>
        <div id="gen_res" style="margin-left:12px;align-self:center" class="muted"></div>
      </div>
    </div>

    <div class="card">
      <h3>Analyze a log</h3>
      <label><input id="use_sample" type="checkbox" checked /> Use generated <code>sample.log</code></label>
      <label>Or upload a file: <input id="upload_file" type="file" /></label>
      <div class="row">
        <div class="col"><label>Top N slow endpoints: <input id="top_n" type="number" value="10" min="1" /></label></div>
        <div class="col"><label><input id="verbose" type="checkbox" /> Show malformed samples</label></div>
      </div>
      <div style="margin-top:8px" class="row">
        <button id="btn_analyze">Analyze</button>
        <div id="analyze_res" style="margin-left:12px;flex:1"></div>
      </div>
    </div>

    <div id="output_card" class="card" style="display:none">
      <h3>Server output</h3>
      <pre id="output_pre">&nbsp;</pre>
    </div>

    <footer class="muted small">Use the Login button if the server requires credentials. Generated files are saved to the project folder and uploads to <code>uploads/</code>.</footer>
  </div>

  <script>
    let CSRF_TOKEN = null;
    let LOGGED_IN = false;

    function showAuth(msg, ok=true){
      const el = document.getElementById('auth_status');
      el.textContent = msg;
      el.className = ok ? 'ok status' : 'err status';
      setTimeout(()=>{ if (el && el.className) el.className='muted'; }, 5000);
    }

    function showGen(msg){ document.getElementById('gen_res').innerHTML = msg; }
    function showOutput(text){
      document.getElementById('output_card').style.display = 'block';
      document.getElementById('output_pre').textContent = text;
    }

    async function doLogin(){
      const u = document.getElementById('ui_user').value;
      const p = document.getElementById('ui_pass').value;
      try{
        const body = new URLSearchParams(); body.set('username', u); body.set('password', p);
        const r = await fetch('/login', { method: 'POST', headers: {'Content-Type':'application/x-www-form-urlencoded'}, body: body.toString() });
        if (r.status === 200){
          // try parse json for csrf
          try{ const j = await r.json(); if (j && j.csrf){ CSRF_TOKEN = j.csrf; } }
          catch(e){ /* server may return non-json when no auth configured */ }
          LOGGED_IN = true;
          showAuth('Logged in', true);
        } else if (r.status === 401){
          showAuth('Invalid credentials', false);
          LOGGED_IN = false;
        } else {
          const t = await r.text(); showAuth('Login failed: ' + t, false); LOGGED_IN = false;
        }
      }catch(e){ showAuth('Login request failed: ' + e, false); LOGGED_IN = false; }
    }

    function doLogout(){ CSRF_TOKEN = null; LOGGED_IN = false; showAuth('Logged out', true); }

    document.getElementById('btn_login').addEventListener('click', async ()=>{ await doLogin(); });
    document.getElementById('btn_logout').addEventListener('click', ()=>{ doLogout(); });

    document.getElementById('btn_gen').addEventListener('click', async () => {
      const count = document.getElementById('gen_count').value || '1000';
      const out = document.getElementById('gen_output').value || 'sample.log';
      showGen('Generating...');
      try{
        const body = new URLSearchParams(); body.set('count', count);
        const headers = {'Content-Type':'application/x-www-form-urlencoded'};
        if (CSRF_TOKEN) headers['X-CSRF-Token'] = CSRF_TOKEN;
        const r = await fetch('/generate', { method: 'POST', headers, body: body.toString() });
        const t = await r.text();
        if (r.ok){ showGen('OK'); showOutput(t); }
        else { showGen('Failed'); showOutput(t); }
      }catch(e){ showGen('Error: ' + e); }
    });

    document.getElementById('btn_analyze').addEventListener('click', async () => {
      const useSample = document.getElementById('use_sample').checked;
      const fileEl = document.getElementById('upload_file');
      const top = document.getElementById('top_n').value || '10';
      const verbose = document.getElementById('verbose').checked ? '1' : '';
      showOutput('Analyzing...');
      try{
        const form = new FormData();
        if (!useSample && fileEl.files.length > 0) form.append('logfile', fileEl.files[0]);
        form.append('use_sample', useSample ? '1' : '');
        form.append('top', top);
        form.append('verbose', verbose);
        const headers = {};
        if (CSRF_TOKEN) headers['X-CSRF-Token'] = CSRF_TOKEN;
        const opts = { method: 'POST', body: form, headers };
        const r = await fetch('/analyze', opts);
        const htmlText = await r.text();
        showOutput(htmlText);
      }catch(e){ showOutput('Error: ' + e); }
    });
  </script>
</body>
</html>
'''


class Handler(SimpleHTTPRequestHandler):
    server_version = 'LogUI/1.0'

    def _respond(self, data: str, status=HTTPStatus.OK, content_type='text/html; charset=utf-8'):
        b = data.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _require_auth(self) -> bool:
        """Return True if request is authorized or no auth is configured."""
        if AUTH_CREDENTIALS is None:
            return True
        sess = _get_session_from_headers(self.headers)
        return sess is not None

    def _validate_csrf(self, expected: Optional[str]) -> bool:
        if AUTH_CREDENTIALS is None:
            return True
        sess = _get_session_from_headers(self.headers)
        if not sess:
            return False
        token = expected
        return token == sess.get('csrf')

    def do_HEAD(self):
        if not self._require_auth():
            self.send_response(401)
            self.send_header('WWW-Authenticate', 'Form')
            self.end_headers()
            return
        super().do_HEAD()

    def do_GET(self):
        if not self._require_auth():
            self.send_response(401)
            self.send_header('WWW-Authenticate', 'Form')
            self.end_headers()
            return
        # Serve the SPA regardless of path
        self._respond(INDEX_HTML)

    def do_POST(self):
        # Login endpoint is allowed without session
        if self.path == '/login':
            return self.handle_login()

        if not self._require_auth():
            self.send_response(401)
            self.send_header('WWW-Authenticate', 'Form')
            self.end_headers()
            return
        try:
            if self.path == '/generate':
                # CSRF protected
                token = self.headers.get('X-CSRF-Token')
                if not self._validate_csrf(token):
                    self._respond('<p><b>Invalid CSRF token.</b></p>', status=403)
                    return
                self.handle_generate()
            elif self.path == '/analyze':
                token = self.headers.get('X-CSRF-Token')
                if not self._validate_csrf(token):
                    self._respond('<p><b>Invalid CSRF token.</b></p>', status=403)
                    return
                self.handle_analyze()
            else:
                self.send_error(404, 'Not found')
        except Exception:
            tb = traceback.format_exc()
            self._respond(f'<h3>Error</h3><pre>{html.escape(tb)}</pre>', status=500)

    def handle_login(self):
        # Read form-encoded body
        length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(length).decode('utf-8', errors='ignore')
        params = dict(x.split('=') for x in body.split('&') if '=' in x)
        username = params.get('username', '')
        password = params.get('password', '')
        if AUTH_CREDENTIALS is None:
            # no auth configured - return success without session
            self._respond('<p>Logged in (no auth configured)</p>')
            return
        if username == AUTH_CREDENTIALS[0] and password == AUTH_CREDENTIALS[1]:
            sid, csrf = _create_session(username)
            # Set cookie
            cookie = f"session={sid}; HttpOnly; Path=/"
            if CERTFILE:
                cookie += '; Secure'
            self.send_response(200)
            self.send_header('Set-Cookie', cookie)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(('{"csrf": "%s"}' % csrf).encode('utf-8'))
            return
        else:
            self._respond('<p><b>Invalid credentials</b></p>', status=401)
            return

    def handle_generate(self):
        length = int(self.headers.get('Content-Length', 0))
        # Read form-encoded body
        body = self.rfile.read(length).decode('utf-8', errors='ignore')
        params = dict(x.split('=') for x in body.split('&') if '=' in x)
        try:
            count = int(params.get('count', '1000'))
        except Exception:
            count = 1000
        out_path = os.path.join(ROOT, 'sample.log')
        if gen is None:
            self._respond('<p><b>Generator not available.</b> See server logs.</p>')
            return
        try:
            gen.generate_log(out_path, count)
            self._respond(f'<p>Wrote {count} lines to <code>{html.escape(out_path)}</code></p>')
        except Exception as e:
            self._respond(f'<p><b>Failed to generate:</b> {html.escape(str(e))}</p>', status=500)

    def handle_analyze(self):
        # Parse multipart form
        # Use cgi.FieldStorage for robustness
        import cgi
        fs = cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ={'REQUEST_METHOD': 'POST'})
        use_sample = fs.getfirst('use_sample')
        verbose = True if fs.getfirst('verbose') else False
        top = fs.getfirst('top') or '10'
        try:
            top_n = int(top)
        except Exception:
            top_n = 10

        upload_item = fs['logfile'] if 'logfile' in fs else None
        if use_sample and (not upload_item or not getattr(upload_item, 'filename', None)):
            target = os.path.join(ROOT, 'sample.log')
        elif upload_item and getattr(upload_item, 'filename', None):
            # Save uploaded file
            filename = os.path.basename(upload_item.filename)
            ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            target = os.path.join(UPLOADS_DIR, f"upload_{ts}_{filename}")
            with open(target, 'wb') as out_f:
                shutil.copyfileobj(upload_item.file, out_f)
        else:
            self._respond('<p><b>No file provided and sample not selected.</b></p>')
            return

        if log_analyzer is None:
            self._respond('<p><b>Analyzer not available.</b> See server logs.</b></p>')
            return

        # Capture analyzer output
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                log_analyzer.analyze(target, top_n=top_n, verbose=verbose)
        except Exception:
            buf.write('\nAnalyzer crashed:\n')
            buf.write(traceback.format_exc())
        output = buf.getvalue()
        out_html = '<h2>Analysis result</h2><pre>' + html.escape(output) + '</pre>'
        self._respond(out_html)


def run(host: str = '127.0.0.1', port: int = 8000, user: str | None = None, password: str | None = None, certfile: str | None = None, keyfile: str | None = None):
    global AUTH_CREDENTIALS, CERTFILE, KEYFILE
    AUTH_CREDENTIALS = (user, password) if user is not None and password is not None else None
    CERTFILE = certfile
    KEYFILE = keyfile

    server_address = (host, port)
    httpd = socketserver.TCPServer(server_address, Handler)

    if CERTFILE and KEYFILE:
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certfile=CERTFILE, keyfile=KEYFILE)
            httpd.socket = context.wrap_socket(httpd.socket, server_side=True)
            print(f"Serving HTTPS on {host} port {port} (https://{host}:{port}/)")
        except Exception as e:
            print('Failed to enable HTTPS with provided cert/key:', e)
            return
    else:
        print(f"Serving HTTP on {host} port {port} (http://{host}:{port}/)")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\nKeyboard interrupt received, exiting.')
    finally:
        httpd.server_close()


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Start local web UI for log generator and analyzer')
    parser.add_argument('--host', default=HOST, help='Host to bind (default 127.0.0.1)')
    parser.add_argument('--port', type=int, default=PORT, help='Port to bind (default 8000)')
    parser.add_argument('--user', help='Enable Basic Auth: username')
    parser.add_argument('--pass', dest='password', help='Enable Basic Auth: password')
    parser.add_argument('--certfile', help='Path to TLS certificate file (PEM) to enable HTTPS')
    parser.add_argument('--keyfile', help='Path to TLS key file (PEM) to enable HTTPS')
    args = parser.parse_args()
    run(host=args.host, port=args.port, user=args.user, password=args.password, certfile=args.certfile, keyfile=args.keyfile)
