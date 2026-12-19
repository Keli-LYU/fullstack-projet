import hashlib
import secrets
from datetime import UTC, datetime, timedelta, timezone

import jwt
import pytest
from app.core.config import settings
from app.core.identity import new_user_id
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_salt_cost_and_password():
    first = hash_password("motdepasse-alice")
    second = hash_password("motdepasse-alice")
    assert first != second
    algorithm, cost, salt, digest = first.split("$")
    assert algorithm == "pbkdf2_sha256" and int(cost) == 600_000
    assert len(bytes.fromhex(salt)) == 16 and len(bytes.fromhex(digest)) == 32
    assert verify_password("motdepasse-alice", first)
    assert not verify_password("incorrect", first)


@pytest.mark.parametrize("stored", ["x", "", None, 123, "a$b$c$d$e",
    "pbkdf2_sha256$0$00$00", "pbkdf2_sha256$-1$00$00", "pbkdf2_sha256$bad$00$00",
    "pbkdf2_sha256$9999999999999999999999$00$00", "pbkdf2_sha256$600000$zz$zz",
    "other$600000$00$00", "pbkdf2_sha256$600000$$"])
def test_malformed_hash_is_false(stored):
    assert verify_password("password", stored) is False


def test_hash_with_different_iteration_count():
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", b"password", salt, 610_000)
    assert verify_password("password", f"pbkdf2_sha256$610000${salt.hex()}${digest.hex()}")


def test_token_claims_and_lifetime():
    user_id = new_user_id()
    token = create_access_token(user_id, 2)
    payload = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"])
    assert set(payload) == {"sub", "iat", "exp", "token_version", "jti"}
    assert payload["sub"] == str(user_id) and payload["token_version"] == 2
    assert payload["exp"] - payload["iat"] == settings.jwt_expire_minutes * 60
    assert decode_access_token(token) == (user_id, 2)


@pytest.mark.parametrize("missing", ["sub", "iat", "exp", "token_version"])
def test_required_claims(missing):
    now = datetime.now(UTC)
    payload = {"sub": str(new_user_id()), "token_version": 0, "iat": now, "exp": now + timedelta(minutes=1)}
    del payload[missing]
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token)


def test_missing_jwt_secret_refuses_configuration(monkeypatch):
    from app.core.config import Settings
    from pydantic import ValidationError
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql+psycopg://unused/unused")
