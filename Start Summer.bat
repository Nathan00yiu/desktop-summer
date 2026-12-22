@echo off
rem Start Desktop Summer detached: no console, survives closing VS Code.
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw desktop_avatar.py
) else (
    start "" pyw -3 desktop_avatar.py
)
