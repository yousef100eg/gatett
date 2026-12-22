@echo off
setlocal
cd /d "%~dp0"
if exist "dist\GateTT.exe" (
  start "" "dist\GateTT.exe"
  exit /b
)
if exist "GateTT.exe" (
  start "" "GateTT.exe"
  exit /b
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw app.py
  exit /b
)
where py >nul 2>nul
if %errorlevel%==0 (
  start "" pyw app.py
  exit /b
)
echo Python was not found on this computer.
echo Install Python 3.9 or newer from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" during setup, then run this file again.
pause
