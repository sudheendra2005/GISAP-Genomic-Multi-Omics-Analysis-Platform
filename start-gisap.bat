@echo off
setlocal EnableExtensions EnableDelayedExpansion
title GISAP - Starting...

cd /d "%~dp0"
set "ROOT=%CD%"

echo ==================================================
echo  GISAP - Genomic and Multi-Omics Analysis Platform
echo ==================================================
echo.

where node.exe >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js was not found. Install Node.js 20 or newer and run this file again.
    pause
    exit /b 1
)

where npm.cmd >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm was not found. Reinstall Node.js and run this file again.
    pause
    exit /b 1
)

set "PYTHON_CMD="
where py.exe >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py -3"
) else (
    where python.exe >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
    echo [ERROR] Python was not found. Install Python 3.10 or newer and run this file again.
    pause
    exit /b 1
)

echo [1/6] Preparing Python environment...
if not exist ".venv\Scripts\python.exe" (
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create the Python virtual environment.
        pause
        exit /b 1
    )
)

"%ROOT%\.venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
    echo [ERROR] Could not upgrade pip.
    pause
    exit /b 1
)

"%ROOT%\.venv\Scripts\python.exe" -m pip install -r "%ROOT%\backend\requirements.txt"
if errorlevel 1 (
    echo [ERROR] Backend dependency installation failed.
    pause
    exit /b 1
)

echo [2/6] Preparing environment configuration...
if not exist ".env" (
    copy /Y ".env.example" ".env" >nul
)

echo [3/6] Installing frontend dependencies...
pushd "%ROOT%\frontend" >nul
call npm ci
if errorlevel 1 (
    echo [ERROR] Frontend dependency installation failed.
    popd
    pause
    exit /b 1
)
popd

echo [4/6] Starting Docker infrastructure, if available...
where docker.exe >nul 2>&1
if not errorlevel 1 (
    docker info >nul 2>&1
    if not errorlevel 1 (
        docker compose -f "%ROOT%\infrastructure\docker\docker-compose.alpha.yml" up -d
        if errorlevel 1 echo [WARN] Docker services could not be started. Continuing with local fallbacks.
    ) else (
        echo [INFO] Docker is installed but the Docker engine is not running.
        echo [INFO] Attempting to start Docker Desktop...

        set "DOCKER_DESKTOP="
        if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" set "DOCKER_DESKTOP=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
        if not defined DOCKER_DESKTOP if exist "%LOCALAPPDATA%\Docker\Docker Desktop.exe" set "DOCKER_DESKTOP=%LOCALAPPDATA%\Docker\Docker Desktop.exe"

        if defined DOCKER_DESKTOP (
            start "" "!DOCKER_DESKTOP!"
            timeout /t 60 /nobreak >nul
            docker info >nul 2>&1
            if not errorlevel 1 (
                docker compose -f "%ROOT%\infrastructure\docker\docker-compose.alpha.yml" up -d
                if errorlevel 1 echo [WARN] Docker services could not be started. Continuing with local fallbacks.
            ) else (
                echo [WARN] Docker Desktop did not become ready. Continuing with SQLite/local fallback.
            )
        ) else (
            echo [WARN] Docker Desktop was not found. Continuing with SQLite/local fallback.
        )
    )
) else (
    echo [INFO] Docker is not installed. Continuing with SQLite/local fallbacks.
)

echo [5/6] Starting GISAP backend and frontend...
start "GISAP Backend" cmd /k "cd /d ""%ROOT%"" && ""%ROOT%\.venv\Scripts\python.exe"" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload"
start "GISAP Frontend" cmd /k "cd /d ""%ROOT%\frontend"" && npm run dev -- --host 127.0.0.1"

echo [6/6] Waiting for backend and frontend...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$i=0; while($i -lt 45){try{$r=Invoke-WebRequest -Uri 'http://127.0.0.1:8000/health' -UseBasicParsing -TimeoutSec 2;if($r.StatusCode -eq 200){exit 0}}catch{};Start-Sleep -Seconds 2;$i++};exit 1" >nul 2>&1
if errorlevel 1 echo [WARN] Backend did not respond within 90 seconds. Check the GISAP Backend window.

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$i=0; while($i -lt 15){try{$r=Invoke-WebRequest -Uri 'http://127.0.0.1:3000/' -UseBasicParsing -TimeoutSec 2;if($r.StatusCode -eq 200){exit 0}}catch{};Start-Sleep -Seconds 2;$i++};exit 1" >nul 2>&1
if errorlevel 1 echo [WARN] Frontend did not respond within 30 seconds. Check the GISAP Frontend window.

start "" "http://localhost:3000"
echo.
echo GISAP is ready or starting:
echo   Frontend: http://localhost:3000
echo   API:      http://localhost:8000
echo   API docs: http://localhost:8000/docs
echo.
echo Keep the backend and frontend terminal windows open while using GISAP.
echo.
pause
endlocal
