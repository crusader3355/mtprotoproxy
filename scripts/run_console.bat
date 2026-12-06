@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title MTProtoProxy (supervisor console)

REM Visible-console mode: the supervisor runs in THIS window, all logs are
REM printed here. Do NOT use together with the NSSM service - port conflict.
REM Autostart: put a shortcut to this file into shell:startup (Win+R).

nssm status MTProtoProxy >nul 2>nul
if not errorlevel 1 (
    echo [ERROR] The MTProtoProxy service is installed. Remove it first:
    echo   nssm stop MTProtoProxy ^& nssm remove MTProtoProxy confirm
    pause
    exit /b 1
)

netstat -ano | findstr /C:":8443 " | findstr LISTENING >nul
if not errorlevel 1 (
    echo [ERROR] Port 8443 is already in use - another proxy instance is running.
    pause
    exit /b 1
)

python -u mtprotoproxy.py --supervise config.py
echo.
echo Proxy stopped.
pause
