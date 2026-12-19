import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt

from app.core.config import settings

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
SALT_BYTES = 16


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(plain: str, stored: str) -> bool:
    try:
        algorithm, cost, salt_hex, digest_hex = stored.split("$")
        iterations = int(cost)
        salt, expected = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
        if algorithm != ALGORITHM or iterations < 1 or iterations > 10_000_000:
            return False
        if len(salt) != SALT_BYTES or len(expected) != 32:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt, iterations)
        return hmac.compare_digest(digest, expected)
    except (ValueError, TypeError, AttributeError, OverflowError):
        return False


def create_access_token(user_id: UUID, token_version: int) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": str(user_id), "token_version": token_version, "jti": str(uuid4()), "iat": now,
         "exp": now + timedelta(minutes=settings.jwt_expire_minutes)},
        settings.jwt_secret.get_secret_value(), algorithm="HS256",
    )


def decode_access_token(token: str) -> tuple[UUID, int]:
    payload = jwt.decode(
        token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"],
        options={"require": ["sub", "token_version", "iat", "exp"]},
    )
    subject = payload["sub"]
    try:
        user_id = UUID(subject)
    except (ValueError, TypeError, AttributeError):
        raise jwt.InvalidTokenError("Invalid subject") from None
    if user_id.version != 7 or str(user_id) != subject:
        raise jwt.InvalidTokenError("Invalid subject")
    version = payload["token_version"]
    if type(version) is not int or version < 0:
        raise jwt.InvalidTokenError("Invalid session version")
    return user_id, version
