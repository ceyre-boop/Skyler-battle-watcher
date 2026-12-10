"""
Push the derived battles list to the public Supabase feed the hosted page reads.

The write key lives in the macOS Keychain (service "skyler-battle-feed"); it is
checked server-side against a stored hash by the skyler_put_battles function,
which can only replace that one row. Runs on a background thread so a slow or
failed push never blocks the TikTok connection; only the newest payload is sent.
"""

import json
import os
import subprocess
import sys
import threading
import urllib.request

URL = "https://kvnvopieewlozpzriggu.supabase.co/rest/v1/rpc/skyler_put_battles"
# Publishable key: public by design, it only grants what RLS/grants allow.
PUBLISHABLE_KEY = "sb_publishable_ulxY26MDDxbCdDFmaJRDOA_ghf31Tdq"


def _write_key():
    # Linux server (no Keychain): the key comes from the environment.
    env_key = os.environ.get("SKYLER_FEED_KEY", "").strip()
    if env_key:
        return env_key
    try:
        r = subprocess.run(
            ["security", "find-generic-password", "-s", "skyler-battle-feed", "-a", "writer", "-w"],
            capture_output=True, text=True, timeout=10)
        return r.stdout.strip() or None
    except Exception:
        return None


class PublicFeed:
    def __init__(self):
        self.key = _write_key()
        self.enabled = self.key is not None
        self._pending = None
        self._lock = threading.Lock()
        self._busy = False

    def push(self, data: bytes):
        """Queue the latest battles JSON; returns immediately."""
        if not self.enabled:
            return
        with self._lock:
            self._pending = data
            if self._busy:
                return
            self._busy = True
        threading.Thread(target=self._drain, daemon=True).start()

    def _drain(self):
        while True:
            with self._lock:
                data, self._pending = self._pending, None
                if data is None:
                    self._busy = False
                    return
            self._send(data)

    def _send(self, data: bytes):
        body = json.dumps({"write_key": self.key, "payload": json.loads(data)}).encode()
        req = urllib.request.Request(URL, data=body, method="POST", headers={
            "apikey": PUBLISHABLE_KEY,
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                r.read()
            print("pushed public feed")
        except Exception as e:
            # never include the request body (it holds the write key)
            print(f"public feed push failed (will retry on next change): {type(e).__name__}: {getattr(e, 'code', '')}",
                  file=sys.stderr)

    def wait(self, timeout=15):
        """Best-effort: let an in-flight push finish before exit."""
        import time
        t = time.monotonic()
        while self._busy and time.monotonic() - t < timeout:
            time.sleep(0.1)
