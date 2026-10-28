"""Create a separate dashboard password without printing it or passing it in argv."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / "private"
AUTH = PRIVATE / "dashboard-auth.json"
DPAPI = PRIVATE / "dashboard-password.dpapi"


def main():
    if AUTH.exists() or DPAPI.exists():
        raise SystemExit("Dashboard credential already exists; refusing to overwrite")
    password = secrets.token_urlsafe(30)
    salt = secrets.token_bytes(16)
    rounds = 600_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
    script = ("$p=[Console]::In.ReadToEnd(); "
              "$s=ConvertTo-SecureString -String $p -AsPlainText -Force; "
              "$s | ConvertFrom-SecureString")
    encrypted = subprocess.run(["pwsh.exe", "-NoProfile", "-Command", script],
                               input=password, text=True, capture_output=True, check=True).stdout.strip()
    if not encrypted or len(encrypted) < 40:
        raise SystemExit("DPAPI encryption failed")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    DPAPI.write_text(encrypted, encoding="utf-8")
    AUTH.write_text(json.dumps({"scheme": "pbkdf2-sha256", "salt": salt.hex(),
                                "rounds": rounds, "hash": digest.hex()}), encoding="utf-8")
    print("Separate dashboard password created in current Windows user's DPAPI store; no plaintext printed.")


if __name__ == "__main__":
    main()
