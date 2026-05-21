"""
create_shortcut.py

Create a desktop shortcut that starts the UI using the bundled start_ui.bat.
Windows-only.
"""
from __future__ import annotations
import os
import sys
import shutil
from pathlib import Path

def create_shortcut():
    desktop = Path(os.path.join(os.environ['USERPROFILE'], 'Desktop'))
    target = Path(__file__).resolve().parent / 'start_ui.bat'
    if not target.exists():
        print('start_ui.bat not found in project root')
        return 1
    shortcut_bat = desktop / 'Start Log UI.bat'
    launcher_cmd = desktop / 'Start Log UI.cmd'
    shortcut_url = desktop / 'Start Log UI.url'
    try:
        # Copy the batch file to desktop
        shutil.copy(target, shortcut_bat)
        print(f'Copied {target.name} to Desktop as {shortcut_bat.name}')
        # Create a small .cmd wrapper that launches the batch in a new window
        wrapper = f"@echo off\nstart cmd /k \"%~dp0\\{shortcut_bat.name}\"\n"
        with open(launcher_cmd, 'w', encoding='utf-8') as f:
            f.write(wrapper)
        print(f'Created launcher: {launcher_cmd.name} on Desktop')

        # Create an Internet Shortcut (.url) that opens the project folder
        project_path = str(Path(__file__).resolve().parent)
        url_contents = '[InternetShortcut]\nURL=file:///' + project_path.replace('\\', '/') + '\nIconFile=' + project_path.replace('\\', '/') + '\n'
        with open(shortcut_url, 'w', encoding='utf-8') as f:
            f.write(url_contents)
        print(f'Created internet shortcut: {shortcut_url.name} on Desktop (opens project folder)')

    except Exception as e:
        print('Failed to create desktop launcher:', e)
        return 2
    return 0

if __name__ == '__main__':
    sys.exit(create_shortcut())
