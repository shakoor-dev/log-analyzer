# ANSWERS for Fellowship Assessment

1) How to run (exact commands)

- Prerequisite: Python 3.9+ installed. No pip packages are required.
- Change to the project folder (PowerShell example):

  cd 'D:\\University\\FellowShip-project'

- Generate a sample log (1000 lines):

  python .\scripts\generate_test_log.py --output sample.log --lines 1000

- Analyze the generated log (verbose malformed samples, top 10 slowest):

  python .\log_analyzer.py .\sample.log --verbose --top 10

- Start the optional local web UI (default HTTP on 127.0.0.1:8000):

  python .\web_ui.py

  (To enable session auth: `--user admin --pass secret`; to enable HTTPS: `--certfile cert.pem --keyfile key.pem`)

- Create Desktop launchers (optional):

  python .\create_shortcut.py

If `python` on your system points to a different interpreter, use `py -3` instead (e.g., `py -3 .\log_analyzer.py ...`).


2) Stack choice

- I chose Python 3.9+ because it provides excellent built-in text processing, a rich standard library (argparse, json, datetime, ssl, http.server) and fast iteration for a small tooling project; this keeps the project runnable on a fresh machine without installing packages.
- A worse choice for rapid development here would have been a low-level language such as C: it would require significantly more code to handle Unicode, flexible parsing, and robust error-handling, and would slow development and increase the risk of crashes on malformed lines.


3) One real edge case handled correctly

- Edge case: missing or non-numeric status code (represented as `-` or omitted).
- Where: `log_analyzer.py` — in the `parse_line()` function the parser normalizes the `status` token and treats non-numeric or `-` values as `None` (approx. around line 120 in the file). Later, when building endpoint stats (approx. line 230), the analyzer treats `status is None` as an error for error-rate calculation.
- Why this matters: some logs omit the status or write `-`; without this handling the code could either crash when converting status to int or incorrectly classify these lines as valid non-error events. By normalizing `-` to `None` and counting `None` as error, the analyzer remains robust and reports a reasonable error-rate.


4) AI usage

- Tools used: ChatGPT / GitHub Copilot (AI-assisted coding) throughout the project to draft scaffolding, helper functions, and documentation.
- What I asked the AI to do (examples):
  - Generate a resilient `log_analyzer.py` CLI with helpers and statistics.
  - Produce a `generate_test_log.py` that mixes normal and deviant lines.
  - Draft a lightweight `web_ui.py` SPA and the `run.md` / `README.md` documentation.
- What I changed from AI output (example):
  - The AI's initial timestamp parsing/regex did not reliably handle Unix epoch integers or some ISO variants, so I added an explicit numeric-epoch branch in `parse_timestamp()` and extra try/excepts around `datetime.fromisoformat()` to make parsing more robust.
  - I replaced a naive BasicAuth idea with a session+CSRF flow in the web UI for safer local testing and added error handling around file I/O and JSON parsing to guarantee the analyzer never crashes on malformed input.


5) Honest gap

- Limitation: the project lacks unit tests and does not handle compressed (gzipped) logs or streaming remote sources; the web UI stores sessions in-memory and is intended only for local development.
- What I'd do with another day: add a test suite (pytest or unittest) with sample lines exercising every deviation type, add transparent support for reading gzip-compressed logs, and persist sessions or add proper authentication if the UI were ever exposed beyond localhost.
