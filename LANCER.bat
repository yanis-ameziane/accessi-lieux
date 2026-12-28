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
start "API - port 5000" /d "%~dp0Backend" "%PY%" app.py
start "Site - port 5500" /d "%~dp0frontend" "%PY%" -m http.server 5500 --bind 127.0.0.1
timeout /t 4 /nobreak >nul
start "" http://127.0.0.1:5500
echo Le site est lance. Pour l'arreter, ferme les fenetres API et Site.
pause
