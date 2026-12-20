@echo off
setlocal
cd /d "%~dp0"
title India Equity Screener - local test
where python >nul 2>nul || (echo Python 3.10+ is required. Install from python.org & pause & exit /b 1)
if not exist .venv (python -m venv .venv)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt
echo.
echo  [1] Demo data  - instant, offline-friendly (fake stocks) - best for checking the UI
echo  [2] Live run   - real Yahoo Finance technical screen (takes several minutes)
echo  [3] Skip       - reuse whatever is already in outputs\
echo.
set /p CHOICE=Choose 1, 2 or 3 [1]: 
if "%CHOICE%"=="" set CHOICE=1
if "%CHOICE%"=="1" python tools\make_demo_data.py
if "%CHOICE%"=="2" python -m src.main --config config.yaml
python tools\build_site.py
echo.
echo Serving at http://localhost:8000  (Ctrl+C to stop). Charts need internet (CDN).
echo Tip: use browser dev-tools device toolbar (Ctrl+Shift+M) to test the phone layout,
echo      or open http://YOUR-PC-IP:8000 from your phone on the same Wi-Fi.
start "" http://localhost:8000
python -m http.server 8000 --directory site
