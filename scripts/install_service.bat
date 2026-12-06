@echo off
chcp 65001 >nul
cd /d "%~dp0.."

where nssm >nul 2>nul
if errorlevel 1 (
    echo [ERROR] nssm not found in PATH. Download from https://nssm.cc and put nssm.exe in PATH
    pause
    exit /b 1
)

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] python not found in PATH
    pause
    exit /b 1
)

REM remove the old standalone proxy service if present - the watchdog spawns the proxy itself
nssm status MTProtoProxy >nul 2>nul
if not errorlevel 1 (
    echo Removing old MTProtoProxy service (watchdog replaces it)...
    nssm stop MTProtoProxy >nul 2>nul
    nssm remove MTProtoProxy confirm >nul 2>nul
)

nssm status MTProtoWatchdog >nul 2>nul
if not errorlevel 1 (
    echo Stopping existing MTProtoWatchdog service...
    nssm stop MTProtoWatchdog >nul 2>nul
    nssm remove MTProtoWatchdog confirm >nul 2>nul
)

echo Installing MTProtoWatchdog service...
nssm install MTProtoWatchdog python "%CD%\scripts\watchdog.py"
nssm set MTProtoWatchdog AppDirectory "%CD%"
nssm set MTProtoWatchdog AppStdout "%CD%\watchdog.out.log"
nssm set MTProtoWatchdog AppStderr "%CD%\watchdog.err.log"
nssm set MTProtoWatchdog Start SERVICE_AUTO_START
nssm set MTProtoWatchdog AppRotateFiles 1
nssm set MTProtoWatchdog AppRotateBytes 1048576

nssm start MTProtoWatchdog
if errorlevel 1 (
    echo [ERROR] failed to start the service
    pause
    exit /b 1
)

echo.
echo Done. The watchdog now owns the proxy process.
echo Logs: %CD%\watchdog.log  (and watchdog.out.log / watchdog.err.log)
echo Useful commands:
echo   nssm status MTProtoWatchdog
echo   nssm restart MTProtoWatchdog
echo   nssm remove MTProtoWatchdog confirm
