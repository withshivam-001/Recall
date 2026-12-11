from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from .config import settings

hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except VerifyMismatchError:
        return False


def token_pair(user_id: str, workspace_id: str) -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    access = jwt.encode({"sub": user_id, "wid": workspace_id, "typ": "access", "exp": now + timedelta(minutes=settings.access_token_expire_minutes)}, settings.jwt_secret, algorithm="HS256")
    refresh = secrets.token_urlsafe(48)
    return access, refresh


def refresh_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def decode_access(token: str) -> dict:
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    if claims.get("typ") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return claims
