@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title MTProtoProxy logs
echo Live logs (Ctrl+C to stop watching, the service keeps running):
echo   supervisor.log   - watchdog restarts, health checks, upstream state
echo   service.err.log  - proxy output (tg:// links, SOCKS5 check, stats)
echo.
powershell -NoExit -Command "Get-Content '%CD%\supervisor.log','%CD%\service.err.log' -Wait -Tail 30 -ErrorAction SilentlyContinue"
