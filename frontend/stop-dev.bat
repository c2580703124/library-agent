@echo off
setlocal enabledelayedexpansion
set "PORT=5173"
set "PIDS="

for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "(Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue).OwningProcess | Sort-Object -Unique"`) do (
  set "PIDS=!PIDS! %%p"
)

if not defined PIDS (
  echo [INFO] No process is listening on port %PORT%.
) else (
  for %%p in (!PIDS!) do (
    echo Stopping PID %%p on port %PORT% ...
    taskkill /F /T /PID %%p >nul 2>&1
  )
)

rem Close the minimized dev server window if it is still open
taskkill /F /FI "WINDOWTITLE eq library-agent-frontend*" >nul 2>&1

powershell -NoProfile -Command "Start-Sleep -Milliseconds 700; if (Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
  echo [WARN] Port %PORT% is still listening. Please close the dev server window manually.
) else (
  echo [OK] Frontend dev server stopped. Port %PORT% is free.
)
ping -n 3 127.0.0.1 >nul
endlocal
