@echo off
chcp 65001 >nul 2>&1

echo.
echo  ╔═══════════════════════════════════════════════╗
echo  ║     HOHENBERG PFLEGEMANAGER - System Stop     ║
echo  ╚═══════════════════════════════════════════════╝
echo.

echo  Stopping Backend (Port 8510)...
taskkill /FI "WINDOWTITLE eq Hohenberg-Backend" /T /F 2>nul
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8510" ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F 2>nul
)

echo  Stopping Streamlit Dashboard (Port 8501)...
taskkill /FI "WINDOWTITLE eq Hohenberg-Streamlit" /T /F 2>nul
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8501" ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F 2>nul
)

echo  Stopping React Dashboard (Port 5176)...
taskkill /FI "WINDOWTITLE eq Hohenberg-Dashboard" /T /F 2>nul
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":5176" ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F 2>nul
)

echo  Stopping Mobile Frontend (Port 5175)...
taskkill /FI "WINDOWTITLE eq Hohenberg-Frontend" /T /F 2>nul
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":5175" ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F 2>nul
)

echo.
echo  ╔═══════════════════════════════════════════════╗
echo  ║         Alle Dienste gestoppt.                ║
echo  ╚═══════════════════════════════════════════════╝
echo.
pause
