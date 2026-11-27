@echo off
REM Start Skywave Intercept. Extra options: --demo  --lan  --port 5051
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Not installed yet. Run install\install_windows.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run.py %*
pause
