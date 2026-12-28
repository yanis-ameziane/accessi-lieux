@echo off
cd /d "%~dp0Backend"
set "PY=%~dp0..\Backend\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0Backend\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Installation, premiere fois seulement...
  python -m venv venv
)
"%PY%" -c "import flask, flask_cors, openpyxl" 2>nul || "%PY%" -m pip install -r requirements.txt
if errorlevel 1 (
  echo L'installation a echoue. Copie ce message.
  pause
  exit /b 1
)
"%PY%" -W ignore -m unittest
pause
