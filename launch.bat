@echo off
title YouTube to Shorts - Launcher
cd /d "%~dp0"

echo.
echo  Starting YouTube to Shorts...
echo.

REM Start backend in new window
start "Shorts Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\activate && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

REM Brief delay
timeout /t 2 /nobreak >nul

REM Start frontend in new window  
start "Shorts Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

REM Wait for Vite to be ready
timeout /t 5 /nobreak >nul

REM Open browser
start http://localhost:5173

echo.
echo  Backend and frontend are running in separate windows.
echo  App: http://localhost:5173
echo  Close Backend/Frontend windows to stop the app.
echo.
pause
