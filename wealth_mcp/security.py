import hashlib
import hmac
import os
from secrets import token_urlsafe

PBKDF2_ROUNDS = 200_000


def hash_password(password: str) -> str:
    if not isinstance(password, str) or not 15 <= len(password) <= 128:
        raise ValueError("口令长度需为 15 至 128 个字符")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, int(rounds))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def new_token() -> str:
    return token_urlsafe(40)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_csrf() -> str:
    return token_urlsafe(24)


def sign_download(secret: bytes, export_id: str, fmt: str, revision: int, expires_at: int) -> str:
    message = f"{export_id}.{fmt}.{revision}.{expires_at}".encode()
    signature = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return f"{expires_at}.{signature}"


def download_valid(secret: bytes, token: str, export_id: str, fmt: str, revision: int, now: int) -> bool:
    try:
        expires_text, signature = token.split(".", 1)
        expires_at = int(expires_text)
    except (ValueError, AttributeError):
        return False
    if expires_at < now:
        return False
    expected = sign_download(secret, export_id, fmt, revision, expires_at)
    return hmac.compare_digest(expected, f"{expires_at}.{signature}")
