@echo off
chcp 65001 >nul 2>&1
SET ROOT=%~dp0..
SET PYTHON=C:\Users\a.b\AppData\Local\anaconda3a\python.exe

echo.
echo  ╔═══════════════════════════════════════════════╗
echo  ║     HOHENBERG PFLEGEMANAGER - System Start    ║
echo  ╚═══════════════════════════════════════════════╝
echo.

REM 1. Start FastAPI Backend
echo  [1/4] Backend starten (Port 8510)...
cd /d "%ROOT%"
start "Hohenberg-Backend" /min "%PYTHON%" -m uvicorn backend.main:app --host 0.0.0.0 --port 8510
timeout /t 3 /nobreak > nul

REM 2. Start Streamlit Dashboard
echo  [2/4] Streamlit Dashboard starten (Port 8501)...
start "Hohenberg-Streamlit" /min "%PYTHON%" -m streamlit run dashboard/app.py --server.port 8501 --server.headless true
timeout /t 2 /nobreak > nul

REM 3. Start React Dashboard
echo  [3/4] React Dashboard starten (Port 5176)...
cd /d "%ROOT%\dashboard-react"
start "Hohenberg-Dashboard" /min cmd /c "npm run dev"
timeout /t 2 /nobreak > nul

REM 4. Start React Mobile Frontend
echo  [4/4] Mobile Frontend starten (Port 5175)...
cd /d "%ROOT%\frontend"
start "Hohenberg-Frontend" /min cmd /c "npm run dev"
timeout /t 3 /nobreak > nul

echo.
echo  ── Health-Check ──────────────────────────────
echo.

REM Health Check Backend
cd /d "%ROOT%"
"%PYTHON%" -c "import requests; r=requests.get('http://localhost:8510/api/customers',timeout=5); print('  [OK] Backend API         :8510') if r.status_code==200 else print('  [!!] Backend API         FEHLER')" 2>nul || echo   [!!] Backend API         FEHLER

REM Health Check Streamlit
"%PYTHON%" -c "import requests; r=requests.get('http://localhost:8501',timeout=5); print('  [OK] Streamlit Dashboard :8501') if r.status_code==200 else print('  [!!] Streamlit Dashboard FEHLER')" 2>nul || echo   [..] Streamlit Dashboard  startet...

REM Health Check React Dashboard
"%PYTHON%" -c "import requests; r=requests.get('http://localhost:5176',timeout=5); print('  [OK] React Dashboard     :5176') if r.status_code==200 else print('  [..] React Dashboard     startet...')" 2>nul || echo   [..] React Dashboard      startet...

REM Health Check Mobile
"%PYTHON%" -c "import requests; r=requests.get('http://localhost:5175',timeout=5); print('  [OK] Mobile Frontend     :5175') if r.status_code==200 else print('  [..] Mobile Frontend     startet...')" 2>nul || echo   [..] Mobile Frontend      startet...

echo.
echo  ╔═══════════════════════════════════════════════╗
echo  ║           Alle Systeme gestartet!             ║
echo  ╠═══════════════════════════════════════════════╣
echo  ║  Backend (API):       http://localhost:8510   ║
echo  ║  Streamlit Dashboard: http://localhost:8501   ║
echo  ║  React Dashboard:     http://localhost:5176   ║
echo  ║  Mobile Frontend:     http://localhost:5175   ║
echo  ║  API Dokumentation:   http://localhost:8510/docs ║
echo  ╚═══════════════════════════════════════════════╝
echo.
echo  Druecke eine Taste um die Dashboards zu oeffnen...
pause > nul
start http://localhost:5176
start http://localhost:8501
