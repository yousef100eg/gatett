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
if not exist "dist\config.json" copy "config.json" "dist\" >nul
if not exist "dist\phrases.txt" copy "phrases.txt" "dist\" >nul
echo.
echo Done. The program is dist\GateTT.exe
echo config.json and phrases.txt are next to it. Edit config.json there.
pause
exit /b
:failed
echo.
echo The build failed. Read the messages above.
pause
exit /b 1
