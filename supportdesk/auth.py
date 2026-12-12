"""Local-demo authentication with salted hashes and revocable opaque sessions."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

PBKDF2_ITERATIONS = 240_000
DEMO_PASSWORD = "LearnDesk!2026"


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ITERATIONS
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt, expected = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
        ).hex()
        return secrets.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session():
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(hours=8)).isoformat(timespec="microseconds")
    return token, token_hash(token), expires


def safe_user(row):
    return {key: row[key] for key in ("id", "username", "display_name", "role", "team")}
