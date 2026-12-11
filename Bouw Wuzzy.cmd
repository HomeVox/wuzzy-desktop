@echo off
cd /d "%~dp0"
py -3 -m pip install --quiet pyinstaller
py -3 build.py
pause
