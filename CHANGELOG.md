# Changes of this fork relative to the upstream
# https://github.com/alexbers/mtprotoproxy (MIT, (c) Alexander Bersenev).
# Code references point to mtprotoproxy.py.

## SOCKS5 without socket monkey-patching (main change)

- **Before:** `apply_upstream_proxy_settings()` did a global
  `socket.socket = socks.socksocket`. PySocks wrapped *all* process sockets,
  including asyncio internals (listeners, pipes). On Windows with
  `ProactorEventLoop` this broke the event loop; on Linux it was incompatible
  with uvloop.
- **After:** targeted SOCKS5 connect in `open_upstream_connection()` /
  `_open_socks_connection()`: a `socks.socksocket` is created, the blocking
  `connect()` runs in a dedicated executor thread, then the socket is switched
  to non-blocking and wrapped via `asyncio.open_connection(sock=sock)`.
- Notes: PySocks resolves DNS remotely (`rdns=True`) so no local DNS lookups
  happen; PySocks exceptions subclass `OSError`, so they propagate through the
  existing handlers unchanged.

## Upstream resilience

- Sockets are closed on failed SOCKS connects (previously every failed attempt
  leaked an fd while the upstream was down and the pool kept refilling).
- Dedicated `ThreadPoolExecutor(max_workers=8)` for blocking SOCKS connects
  (previously they could starve asyncio's default executor during pool refills).
- Circuit breaker in `TgConnectionPool`: 5 consecutive SOCKS failures -> 60s
  pause with a log line, fail-fast instead of client-visible timeouts; the
  counter resets on the first success.

## All auxiliary traffic via SOCKS5

- **Before:** only DC connections went through SOCKS5 (thanks to the global
  monkey-patch everything else went direct). Masking of bad clients to
  MASK_HOST, MASK_HOST certificate length fetching and external IP detection
  required direct internet access; on a host without it the mask silently
  degraded and startup stalled for ~20s.
- **After:** a single helper `open_upstream_connection(host, port, limit,
  connect_timeout)` is used for DC connections, bad-client masking and cert
  fetching; `init_ip_info()` is skipped entirely in SOCKS5 mode.

## Diagnostics

- Startup SOCKS5 self-check `check_socks5_upstream()`: connects to a Telegram
  DC through the proxy and prints `SOCKS5 upstream check OK / FAILED: <reason>`.
  Tunnel down / SOCKS server down / bad credentials are visible immediately.
- DC connect failures now log the actual exception (`repr(E)`).

## Compatibility

- Python 3.14 fix: passing `limit=None` to `asyncio.open_connection` crashed
  inside `StreamReader` (`'<=' not supported between instances of 'NoneType'
  and 'int'`); the helper omits `limit` unless set.

## Supervisor mode (`--supervise`)

- The same file runs as an autonomous service: `python mtprotoproxy.py
  --supervise [config.py]` spawns itself as a child proxy process and watches
  it. No separate watchdog script needed.
- Every `WATCHDOG_INTERVAL` seconds (default 30, set in config.py) performs a
  fake-TLS handshake probe on 127.0.0.1:PORT using the first secret from
  config.py — the same handshake real clients use, so a wedged event loop
  (port still listening but nothing answering) is detected, not just a dead
  process.
- Restarts the proxy after `WATCHDOG_FAIL_THRESHOLD` consecutive failures
  (default 3) or immediately if the child exits. Restarts are logged to
  `supervisor.log` (rotated).
- If SOCKS5 is configured, additionally probes the upstream and logs state
  changes; upstream failures do NOT trigger a restart (restarting cannot fix
  a dead tunnel).
- A pid file kills leftover proxies after a hard service stop, so a restarted
  supervisor never hits "address already in use".
- Install as a Windows service: `scripts/install_service.bat` (NSSM);
  on Linux: `scripts/mtprotoproxy.service` (systemd).
