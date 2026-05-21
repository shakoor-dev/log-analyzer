Run instructions (CLI & Web UI)

Prerequisites
- Python 3.9+ installed and on PATH (Windows). If `python` is not the launcher for Python 3 use `py -3`.
- PowerShell or another shell.

CLI (generate + analyze)
1. Open PowerShell and change to the project folder:
   cd 'D:\University\FellowShip-project'

2. Generate a sample log (1000 lines):
   python .\scripts\generate_test_log.py --output sample.log --count 1000
   # or: py -3 .\scripts\generate_test_log.py --output sample.log --count 1000

3. Analyze the generated log (show malformed samples and top 10 slow endpoints):
   python .\log_analyzer.py .\sample.log --verbose --top 10
   # or: py -3 .\log_analyzer.py .\sample.log --verbose --top 10

4. Help:
   python .\scripts\generate_test_log.py -h
   python .\log_analyzer.py -h

Web UI (local, lightweight)
1. Start server from project root:
   python web_ui.py
   # or: py -3 web_ui.py

2. Open in your browser:
   http://127.0.0.1:8000

3. Use the forms to generate a sample log or upload a log and analyze it. Uploaded files are stored under `uploads/` and the generated sample is `sample.log` in the project root.

Stopping the server
- In the terminal where `web_ui.py` is running press Ctrl+C.

Troubleshooting
- If port 8000 is already in use, edit `web_ui.py` and change PORT near the top, then restart.
- If the editor shows unresolved imports, ignore that for now; running the server with Python uses the local files.
- If `python` runs a different version, use `py -3` to run Python 3 explicitly.

Security note
- The web UI is a minimal, local-only helper for development and not hardened for production. Don’t expose it to untrusted networks.

Generating a self-signed certificate (OpenSSL example)

To run the web UI with HTTPS you can generate a self-signed certificate for local testing:

1. Run (in Git Bash, WSL, or where openssl is available):

   openssl req -x509 -newkey rsa:4096 -nodes -sha256 -days 365 \
     -keyout key.pem -out cert.pem \
     -subj "/C=US/ST=State/L=City/O=Org/OU=Dev/CN=localhost"

2. Start the server with the generated files:

   python web_ui.py --certfile cert.pem --keyfile key.pem

Note: your browser will warn about the self-signed certificate; trust it for testing only.

Trusting the self-signed certificate on Windows (optional)

When using a self-signed cert the browser will warn. To reduce friction for local testing you can add the certificate to the Windows Trusted Root Certification Authorities store.

1. Open PowerShell as Administrator.
2. Run (adjust path to your cert file):

   $certPath = "C:\path\to\cert.pem"
   $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($certPath)
   $store = New-Object System.Security.Cryptography.X509Certificates.X509Store("Root","LocalMachine")
   $store.Open("ReadWrite")
   $store.Add($cert)
   $store.Close()

3. Restart your browser.

Warning: only do this for local testing with certs you control. Adding untrusted certificates to the system store is a security risk.

Starting the UI with authentication

- Start server with credentials:
  python web_ui.py --user admin --pass secret

- Use the login form in the UI to create a session and receive a CSRF token.

One-click start scripts

- Windows batch: `start_ui.bat` (double-click to run the server on 127.0.0.1:8000)
- PowerShell: `start_ui.ps1` (run in PowerShell)
