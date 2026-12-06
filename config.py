PORT = 443

# name -> secret (32 hex chars)
USERS = {
    "tg":  "00000000000000000000000000000001",
    # "tg2": "0123456789abcdef0123456789abcdef",
}

MODES = {
    # Classic mode, easy to detect
    "classic": False,

    # Makes the proxy harder to detect
    # Can be incompatible with very old clients
    "secure": False,

    # Makes the proxy even more hard to detect
    # Can be incompatible with old clients
    "tls": True
}

# The domain for TLS mode, bad clients are proxied there
# Use random existing domain, proxy checks it on start
# TLS_DOMAIN = "www.google.com"

# Tag for advertising, obtainable from @MTProxybot
# AD_TAG = "3c09c680b76ee91a4c25ad51f742267d"

# Upstream SOCKS5 proxy (optional). Use when Telegram data centers are not
# reachable directly (blocks, corporate network): ALL outbound traffic goes
# through it - DC connections, bad-client masking, MASK_HOST cert fetching.
# DNS is resolved on the SOCKS5 side (rdns=True), no local DNS lookups.
# In SOCKS5 mode the startup log prints a self-check line:
#   SOCKS5 upstream check OK: host:port -> 149.154.175.50:443
# SOCKS5_HOST = "192.168.1.147"
# SOCKS5_PORT = 1080
# SOCKS5_USER = None
# SOCKS5_PASS = None

# Supervisor mode (python mtprotoproxy.py --supervise): the same file spawns
# itself as a child proxy process, probes it every WATCHDOG_INTERVAL seconds
# with a fake-TLS handshake and restarts it after WATCHDOG_FAIL_THRESHOLD
# consecutive failures or if the child exits. Installed as a Windows service
# via scripts/install_service.bat.
# WATCHDOG_INTERVAL = 30
# WATCHDOG_FAIL_THRESHOLD = 3
# WATCHDOG_PROBE_TIMEOUT = 5
# WATCHDOG_RESTART_DELAY = 5
