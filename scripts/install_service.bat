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

if not exist config.py (
    echo [ERROR] config.py not found - copy config.py.example and edit it first
    pause
    exit /b 1
)

REM remove legacy services - the supervisor now owns the proxy process
for %%S in (MTProtoProxy MTProtoWatchdog) do (
    nssm status %%S >nul 2>nul
    if not errorlevel 1 (
        echo Removing old service %%S...
        nssm stop %%S >nul 2>nul
        nssm remove %%S confirm >nul 2>nul
    )
)

echo Installing MTProtoProxy service (supervisor mode)...
nssm install MTProtoProxy python
nssm set MTProtoProxy AppParameters "\"%CD%\mtprotoproxy.py\" --supervise \"%CD%\config.py\""
nssm set MTProtoProxy AppDirectory "%CD%"
nssm set MTProtoProxy AppStdout "%CD%\service.out.log"
nssm set MTProtoProxy AppStderr "%CD%\service.err.log"
nssm set MTProtoProxy Start SERVICE_AUTO_START
nssm set MTProtoProxy AppRotateFiles 1
nssm set MTProtoProxy AppRotateBytes 1048576

nssm start MTProtoProxy
if errorlevel 1 (
    echo [ERROR] failed to start the service
    pause
    exit /b 1
)

echo.
echo Done. The service runs mtprotoproxy.py in --supervise mode:
echo it spawns the proxy, probes it and restarts it automatically.
echo Logs: %CD%\supervisor.log  (and service.out.log / service.err.log)
echo Useful commands:
echo   nssm status MTProtoProxy
echo   nssm restart MTProtoProxy
echo   nssm remove MTProtoProxy confirm
