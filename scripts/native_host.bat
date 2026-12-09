@echo off
rem Firefox runs this for the new tab's "Start server" button (registered by install-autostart.ps1).
"%~dp0..\.venv\Scripts\python.exe" -I "%~dp0native_host.py" %*
