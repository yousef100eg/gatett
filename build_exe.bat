@echo off
setlocal
cd /d "%~dp0"
echo Installing what the build needs (wxPython and PyInstaller)...
py -m pip install --upgrade pip
py -m pip install --upgrade pyinstaller wxPython
if errorlevel 1 goto failed
echo.
echo Building GateTT.exe ...
py -m PyInstaller --noconfirm --clean --onefile --windowed --name GateTT ^
  --add-data "phrases.txt;." ^
  --add-data "config.json;." ^
  app.py
if errorlevel 1 goto failed
echo.
echo Done. The program is dist\GateTT.exe
echo Copy config.json and phrases.txt next to it if you move it.
pause
exit /b
:failed
echo.
echo The build failed. Read the messages above.
pause
exit /b 1
