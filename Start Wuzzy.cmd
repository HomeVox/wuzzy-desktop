@echo off
setlocal
cd /d "%~dp0"
where py.exe >nul 2>nul
if errorlevel 1 goto python
py -3 -c "import PIL, tkinter, cv2, numpy" >nul 2>nul
if errorlevel 1 goto dependency
start "" pyw.exe -3 "%~dp0wuzzy.py"
exit /b
:python
where python.exe >nul 2>nul
if errorlevel 1 goto missing
python -c "import PIL, tkinter, cv2, numpy" >nul 2>nul
if errorlevel 1 goto dependency
start "" pythonw.exe "%~dp0wuzzy.py"
exit /b
:dependency
echo Wuzzy heeft Python met Tkinter, Pillow, NumPy en OpenCV nodig.
echo Installeer de benodigdheden met: py -3 -m pip install -r "%~dp0requirements.txt"
pause
exit /b 1
:missing
echo Installeer Python 3 voor Windows en dubbelklik daarna opnieuw op Start Wuzzy.cmd.
pause
exit /b 1
