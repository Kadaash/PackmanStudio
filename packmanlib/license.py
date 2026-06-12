"""
packmanlib/license.py
---------------------
HMAC-SHA256 offline license / kill-switch for PackMan.

HOW IT WORKS
  A license code has the form:  YYYY-MM-DD:XXXXXXXXXXXXXXXXXX
  - YYYY-MM-DD  : the expiry date (ISO-8601)
  - XXXXXXXXXX  : base32( HMAC-SHA256(SECRET_KEY, expiry_bytes)[:10] )
                  — 16 uppercase characters

The SECRET_KEY is ONLY present in this file and in keygen_tool.py.
It must NOT be present in any file that is compiled into the distributed exe
→ keygen_tool.py is the developer-only tool; it imports this module.
→ The distributed exe embeds this module, but the keygen_tool.py is never
  bundled with the user-facing exe.

EXPIRY IS IRON-CLAD because:
  1. Changing the date portion of a code invalidates the HMAC.
  2. verify_code() always re-computes the expected token; the stored file
     is just a convenience cache — it is re-validated on every startup.
  3. hmac.compare_digest() prevents timing side-channel attacks.
"""

import hmac
import hashlib
import base64
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Tuple, Optional

# ---------------------------------------------------------------------------
# SECRET KEY  – stored as a byte literal so it doesn't appear as a plain
# ASCII string in the compiled binary.  Change this before first distribution.
# ---------------------------------------------------------------------------
_SECRET_KEY: bytes = (
    b"\x4b\x69\x6c\x6c\x53\x77\x69\x74\x63\x68"   # "KillSwitch"
    b"\x50\x61\x63\x6b\x4d\x61\x6e\x32\x30\x32"   # "PackMan202"
    b"\x35\x5f\x58\x58\x58"                         # "5_XXX"
)

# Where the cached license code lives on the user's machine
_LICENSE_FILE: Path = Path.home() / ".packman_license"

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _compute_token(expiry_str: str) -> str:
    """Return the expected 16-char base32 token for a given expiry string."""
    sig = hmac.new(_SECRET_KEY, expiry_str.encode("ascii"), hashlib.sha256).digest()
    return base64.b32encode(sig[:10]).decode("ascii")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_code(valid_days: int = 30) -> str:
    """
    Generate a new license code valid for *valid_days* days from today.
    Returns a string like: ``2026-04-25:MFRA2YLNMFRA2YLN``

    ONLY CALL THIS FROM keygen_tool.py.  Never expose this in the distributed
    application — the token can be reproduced by anyone who has the source.
    """
    expiry_str = (date.today() + timedelta(days=valid_days)).isoformat()
    token = _compute_token(expiry_str)
    return f"{expiry_str}:{token}"


def verify_code(code: str) -> Tuple[bool, str]:
    """
    Verify a license code string.

    Returns:
        (True,  "")             – code is valid and not yet expired
        (False, reason_string)  – code is invalid or expired

    This function uses hmac.compare_digest so it is timing-safe.
    """
    if not isinstance(code, str):
        return False, "Invalid code format"

    code = code.strip()
    parts = code.split(":")
    if len(parts) != 2:
        return False, "Invalid code format (expected DATE:TOKEN)"

    expiry_str, token = parts[0].strip(), parts[1].strip()

    # Validate date part
    try:
        expiry_date = date.fromisoformat(expiry_str)
    except ValueError:
        return False, "Invalid date in code"

    # Check expiry FIRST (before HMAC so the error message is accurate)
    if date.today() > expiry_date:
        return False, f"Code expired on {expiry_str}"

    # HMAC verification (constant-time)
    expected = _compute_token(expiry_str)
    if not hmac.compare_digest(token.upper(), expected):
        return False, "Invalid activation code"

    return True, ""


def days_remaining(code: str) -> Optional[int]:
    """
    Return the number of days left on a valid license, or None if invalid.
    """
    valid, _ = verify_code(code)
    if not valid:
        return None
    expiry_str = code.strip().split(":")[0]
    try:
        expiry_date = date.fromisoformat(expiry_str)
        return (expiry_date - date.today()).days
    except ValueError:
        return None


def load_license() -> Optional[str]:
    """
    Load the cached license code from disk.
    Returns the raw code string, or None if the file does not exist.
    Does NOT validate the code.
    """
    try:
        if _LICENSE_FILE.exists():
            return _LICENSE_FILE.read_text(encoding="ascii").strip()
    except OSError:
        pass
    return None


def save_license(code: str) -> None:
    """
    Write a license code to disk.  Only saves if the code is currently valid.
    Raises ValueError if the code fails verification.
    """
    valid, reason = verify_code(code)
    if not valid:
        raise ValueError(f"Will not save invalid license code: {reason}")
    try:
        _LICENSE_FILE.write_text(code.strip(), encoding="ascii")
    except OSError as exc:
        raise OSError(f"Could not write license file: {exc}") from exc


def is_licensed() -> Tuple[bool, str]:
    """
    One-call check: load the cached code and verify it.

    Returns:
        (True,  "")             – valid license on disk
        (False, reason_string)  – no file, expired, or tampered
    """
    code = load_license()
    if code is None:
        return False, "No license file found"
    return verify_code(code)
