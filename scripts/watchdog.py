#!/usr/bin/env python3
"""Watchdog / supervisor for mtprotoproxy.

Spawns the proxy as a child process, every CHECK_INTERVAL seconds performs
a fake-TLS handshake probe on 127.0.0.1:PORT (the same handshake real
Telegram clients use) and restarts the proxy after FAIL_THRESHOLD
consecutive failures. Also restarts the proxy if the child process exits.

If SOCKS5_* is configured, additionally probes the upstream and logs its
state changes. Upstream failures do NOT trigger a restart - restarting the
proxy cannot fix a dead tunnel; the log line is there for monitoring.

Install as a Windows service: scripts/install_service.bat (NSSM).
Run manually: python scripts/watchdog.py  (from any directory).

Tunables via environment variables:
  WD_CHECK_INTERVAL  seconds between probes        (default 30)
  WD_FAIL_THRESHOLD  consecutive failures -> restart (default 3)
  WD_CONNECT_TIMEOUT per-probe socket timeout, sec   (default 5)
  WD_RESTART_DELAY   pause before respawning, sec    (default 5)
  WD_PROXY_CMD       full proxy command override     (default: python -u mtprotoproxy.py [config.py])
"""

import hashlib
import hmac
import logging
import logging.handlers
import os
import runpy
import signal
import socket
import struct
import subprocess
import sys
import time

CHECK_INTERVAL = int(os.environ.get("WD_CHECK_INTERVAL", 30))
FAIL_THRESHOLD = int(os.environ.get("WD_FAIL_THRESHOLD", 3))
CONNECT_TIMEOUT = float(os.environ.get("WD_CONNECT_TIMEOUT", 5))
RESTART_DELAY = int(os.environ.get("WD_RESTART_DELAY", 5))
PROXY_CMD = os.environ.get("WD_PROXY_CMD")

TG_DC_PROBE = ("149.154.175.50", 443)


def find_file(name):
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.getcwd(), here, os.path.dirname(here)):
        path = os.path.join(d, name)
        if os.path.isfile(path):
            return path
    return None


def build_tls_probe(secret):
    # клиентский fake-TLS handshake: digest = HMAC(secret, msg) XOR (0*28 + ts)
    body = bytearray()
    body += b"\x03\x03" + os.urandom(32)
    body += b"\x20" + os.urandom(32)
    body += b"\x13\x01" + b"\x00"
    body += os.urandom(700)
    rec = bytearray()
    rec += b"\x16\x03\x01" + struct.pack(">H", 4 + len(body))
    rec += b"\x01" + struct.pack(">I", len(body))[1:] + body
    msg = bytes(rec)

    digest_pos = 11
    zeroed = msg[:digest_pos] + b"\x00" * 32 + msg[digest_pos + 32:]
    mac = hmac.new(secret, zeroed, hashlib.sha256).digest()
    ts = struct.pack("<I", int(time.time()) % 2**32)
    digest = bytes(a ^ b for a, b in zip(mac, b"\x00" * 28 + ts))
    return zeroed[:digest_pos] + digest + zeroed[digest_pos + 32:]


def health_check(port, secret):
    # True, если прокси ответил на fake-TLS handshake ServerHello
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=CONNECT_TIMEOUT) as s:
            s.settimeout(CONNECT_TIMEOUT)
            if secret:
                s.sendall(build_tls_probe(secret))
                return s.recv(1) == b"\x16"
            # tls-режим выключен в конфиге - слабая проверка: порт вообще слушается
            return True
    except OSError:
        return False


def upstream_check(host, port, user, password):
    try:
        import socks
    except ImportError:
        return None
    sock = socks.socksocket()
    try:
        sock.set_proxy(socks.PROXY_TYPE_SOCKS5, host, port, username=user, password=password)
        sock.settimeout(CONNECT_TIMEOUT)
        sock.connect(TG_DC_PROBE)
        return True
    except Exception:
        return False
    finally:
        sock.close()


def kill_pid(pid, log):
    # страховка от сирот после жёсткого убийства службы: гасим прокси по pid-файлу
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"],
                                 capture_output=True, text=True).stdout
            if "python" not in out.lower():
                return
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
        else:
            os.kill(pid, signal.SIGKILL)
        log.info("killed leftover proxy pid %d", pid)
    except OSError:
        pass


def kill_tree(proc, log):
    try:
        proc.kill()
        proc.wait(timeout=10)
    except Exception as E:
        log.warning("failed to kill proxy pid %s: %r", proc.pid, E)


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not os.path.isfile(os.path.join(base_dir, "mtprotoproxy.py")):
        base_dir = os.path.dirname(os.path.abspath(__file__))

    log = logging.getLogger("watchdog")
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.handlers.RotatingFileHandler(
        os.path.join(base_dir, "watchdog.log"), maxBytes=1024 * 1024,
        backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    log.addHandler(sh)

    config_path = find_file("config.py")
    cfg = {}
    if config_path:
        try:
            cfg = runpy.run_path(config_path)
        except Exception as E:
            log.error("failed to load %s: %r", config_path, E)

    port = cfg.get("PORT", 3256)
    users = cfg.get("USERS", {})
    modes = cfg.get("MODES", {})
    secret = None
    if users and modes.get("tls", True):
        try:
            secret = bytes.fromhex(next(iter(users.values())))
        except (ValueError, TypeError):
            log.warning("bad secret in config, falling back to TCP-only probe")
    if not secret:
        log.info("tls mode or users not configured, using plain TCP probe")

    if PROXY_CMD:
        cmd = PROXY_CMD.split()
    else:
        proxy_path = find_file("mtprotoproxy.py")
        if not proxy_path:
            log.error("mtprotoproxy.py not found near watchdog")
            sys.exit(1)
        cmd = [sys.executable, "-u", proxy_path]
        if config_path:
            cmd.append(config_path)

    socks_cfg = None
    if cfg.get("SOCKS5_HOST") and cfg.get("SOCKS5_PORT"):
        socks_cfg = (cfg["SOCKS5_HOST"], cfg["SOCKS5_PORT"],
                     cfg.get("SOCKS5_USER"), cfg.get("SOCKS5_PASS"))

    pid_path = os.path.join(base_dir, "proxy.pid")
    if os.path.isfile(pid_path):
        try:
            kill_pid(int(open(pid_path).read().strip()), log)
        except (ValueError, OSError):
            pass

    log.info("watchdog started: probe 127.0.0.1:%d every %ds, restart after %d failures",
             port, CHECK_INTERVAL, FAIL_THRESHOLD)

    proc = None
    fails = 0
    upstream_was_ok = None
    try:
        while True:
            if proc is None:
                proc = subprocess.Popen(cmd, cwd=base_dir)
                with open(pid_path, "w") as f:
                    f.write(str(proc.pid))
                log.info("proxy started, pid %d", proc.pid)
                time.sleep(3)
                fails = 0
                continue

            if proc.poll() is not None:
                log.warning("proxy exited with code %s, restarting", proc.returncode)
                kill_pid(proc.pid, log)
                proc = None
                time.sleep(RESTART_DELAY)
                continue

            if health_check(port, secret):
                if fails:
                    log.info("health check recovered after %d failures", fails)
                fails = 0

                if socks_cfg:
                    up = upstream_check(*socks_cfg)
                    if up is not None and up != upstream_was_ok:
                        if up:
                            log.info("SOCKS5 upstream is OK again")
                        else:
                            log.warning("SOCKS5 upstream is DOWN (restart will not "
                                        "help - check tunnel/proxy server/credentials)")
                        upstream_was_ok = up
            else:
                fails += 1
                log.warning("health check failed (%d/%d)", fails, FAIL_THRESHOLD)
                if fails >= FAIL_THRESHOLD:
                    log.error("proxy is not responding, restarting")
                    kill_tree(proc, log)
                    proc = None
                    time.sleep(RESTART_DELAY)
                    continue

            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        if proc is not None:
            kill_tree(proc, log)
        try:
            os.unlink(pid_path)
        except OSError:
            pass
        log.info("watchdog stopped")


if __name__ == "__main__":
    main()
