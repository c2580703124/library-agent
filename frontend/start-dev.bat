@echo off
setlocal
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js not found. Please install Node.js 18+ first.
  pause
  exit /b 1
)

if not exist "node_modules" (
  echo [1/2] Installing dependencies ^(npm install^)...
  call npm install
  if errorlevel 1 (
    echo [ERROR] npm install failed.
    pause
    exit /b 1
  )
)

set "PORT=5173"
set "ALREADY="
for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "(Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue).OwningProcess | Select-Object -First 1"`) do set "ALREADY=%%p"

if defined ALREADY (
  echo [INFO] Dev server is already running ^(port %PORT%, PID %ALREADY%^). Opening browser...
  start "" "http://localhost:%PORT%/"
  ping -n 3 127.0.0.1 >nul
  exit /b 0
)

echo [2/2] Starting Vite dev server on http://localhost:%PORT% ...
powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','npm run dev -- --host 127.0.0.1 --port %PORT% > dev-server.log 2>&1 <nul' -WorkingDirectory '%~dp0' -WindowStyle Hidden"

echo Waiting for the dev server to be ready...
powershell -NoProfile -Command "$ok=$false; for($i=0;$i -lt 40;$i++){ try { $r=Invoke-WebRequest -Uri 'http://127.0.0.1:%PORT%/' -UseBasicParsing -TimeoutSec 1; if($r.StatusCode -eq 200){$ok=$true;break} } catch {}; Start-Sleep -Milliseconds 500 }; if($ok){ Start-Process 'http://localhost:%PORT%/'; exit 0 } else { exit 1 }"
if errorlevel 1 (
  echo [WARN] Dev server did not respond within 20s. Check dev-server.log.
) else (
  echo [OK] Frontend is running at http://localhost:%PORT% ^(browser opened^).
  echo      Log file: dev-server.log
  echo      Run stop-dev.bat to stop it.
)
ping -n 4 127.0.0.1 >nul
endlocal
