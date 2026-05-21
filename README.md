# Log Analysis Tool

A small, robust log analysis tool and test log generator for inspecting server logs.

This repository contains:
- A CLI log analyzer that reads large log files line-by-line, tolerates malformed input, and prints a concise summary.
- A test log generator that creates realistic mixed-content logs for testing.
- A lightweight local web UI to generate and analyze logs (optional).

---

## Prerequisites

- Python 3.9 or newer
- No external Python packages are required (standard library only)

---

## Setup

- Clone or download the repository and change into the project folder:

```
cd D:\path\to\FellowShip-project
```

- No installation is necessary. All scripts are runnable directly with Python.

---

## Generate a test log file

Use the generator script in the `scripts/` folder. Example (Windows PowerShell):

```
python .\scripts\generate_test_log.py --output sample.log --lines 1000
```

Options:
- `--output` / `-o`: output file path (default: `sample.log`)
- `--lines` / `-n`: number of lines to generate (default: `1000`)
- `--malformed-ratio`: approximate percentage of deviating/malformed lines (default: `10.0`)
- `--seed`: optional RNG seed for reproducibility

The generator creates a realistic mix of normal lines (~90%) and deviations (~10%) including JSON lines, alternate timestamps, missing fields, extra fields, and malformed text.

---

## Run the analyzer (CLI)

Analyze a log file and print a summary to stdout. Example:

```
python .\log_analyzer.py sample.log --verbose --top 10
```

Options:
- `--verbose` / `-v`: show up to 20 malformed line samples (truncated)
- `--top` / `-t` N: number of slowest endpoints to display (default 10)

Help:

```
python .\log_analyzer.py -h
```

---

## Run the web UI (optional)

Start the local web UI which provides a single-page interface for generating and analyzing logs:

```
python .\web_ui.py
```

Options:
- `--host` and `--port` to change binding address and port.
- `--user` and `--pass` to enable a login-based session (local auth).
- `--certfile` and `--keyfile` to enable HTTPS (for local testing with a self-signed cert).

Open the URL shown in the console (e.g., `http://127.0.0.1:8000`). Use the UI to generate `sample.log` or upload a file, then analyze it.

See `run.md` for more detailed steps (OpenSSL example, trusting self-signed cert, and one-click starters).

---

## Explanation of analyzer output

The analyzer prints a concise report including:

- `Total lines processed`: total number of lines read from the file.
- `Valid lines`: lines successfully parsed as events (count and percent).
- `Malformed lines`: total number and percent of lines that could not be parsed as valid events.
  - `Empty lines`: blank lines encountered.
  - `Unparseable timestamp`: lines where the timestamp could not be parsed.
  - `Other`: other parsing failures (missing response time, malformed JSON, etc.).

- `Top N slowest endpoints (avg response time, ms)`: endpoints sorted by average response time (ms) with sample counts.

- `Error rate`: percent of valid events considered errors (status missing or HTTP status >= 400).
- `Most common error`: the most frequent (status, path) pair among errors.

If `--verbose` is provided the analyzer also prints up to 20 malformed sample lines (truncated to 100 characters) to help debugging parsing problems.

---

## Assumptions & limitations

- The analyzer treats a missing or non-numeric status as an error for error-rate calculations.
- Response times without a unit are assumed to be milliseconds.
- Supported timestamp formats include ISO-8601 (+Z), `YYYY/MM/DD HH:MM:SS`, `DD-Mon-YYYY HH:MM:SS`, and Unix epoch seconds (heuristic for ms vs s).
- The generator and analyzer are designed for local testing and not hardened for untrusted production use.
- The web UI stores sessions in memory and uses simple CSRF protection suitable for local development only.

---

## File structure

```
.\
├── log_analyzer.py          # Main CLI analyzer
├── web_ui.py                # Optional local web UI (SPA) for generate/analyze
├── start_ui.bat             # Windows batch starter for web UI
├── start_ui.ps1            # PowerShell starter for web UI
├── create_shortcut.py       # Create Desktop launcher (copies start_ui files)
├── run.md                   # Detailed run instructions and OpenSSL examples
├── README.md                # This file
├── ANSWERS.md               # Assessment answers and notes
└── scripts\
    └── generate_test_log.py # Test log generator (CLI)
```

---

If you need walk-through steps or a short tutorial video-style list of exact commands for your environment, I can add them. Happy to help while you run and verify.
