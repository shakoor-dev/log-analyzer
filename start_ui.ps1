# start_ui.ps1 - start the local web UI for the log project (PowerShell)
cd (Split-Path -Path $MyInvocation.MyCommand.Definition -Parent)
python web_ui.py --host 127.0.0.1 --port 8000
Read-Host -Prompt "Press Enter to exit"
