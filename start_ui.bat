@echo off
REM start_ui.bat - start the local web UI for the log project
cd /d "%~dp0"
python web_ui.py --host 127.0.0.1 --port 8000
PAUSE
