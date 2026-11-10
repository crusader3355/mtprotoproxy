@echo off
chcp 65001 >nul
cd /d "%~dp0.."

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found in PATH. Install Python 3.9+ from python.org
    pause
    exit /b 1
)

echo Installing dependencies (PySocks is required when SOCKS5_HOST is set)...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] failed to install dependencies
    pause
    exit /b 1
)

echo.
echo Starting proxy (Ctrl+C to stop)...
echo Edit config.py first: USERS secret, PORT, and SOCKS5_* if DCs are blocked.
echo If SOCKS5_HOST is set, the first log line must be:
echo   SOCKS5 upstream check OK: host:port -^> 149.154.175.50:443
echo FAILED means: no route to the SOCKS5 server or bad credentials.
echo.
python -u mtprotoproxy.py
