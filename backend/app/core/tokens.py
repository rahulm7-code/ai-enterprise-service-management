"""Bounded, environment-scoped local access tokens. No role is encoded."""

from datetime import UTC, datetime

import jwt

from app.core.config import Settings
from app.core.errors import core_unavailable, unauthorized

ISSUER = "serviceflow-ai"
ALGORITHM = "HS256"
ACCESS_TTL_SECONDS = 30 * 60


def signing_key(settings: Settings) -> str:
    secret = settings.auth_jwt_secret
    key = secret.get_secret_value() if secret is not None else ""
    if len(key.encode("utf-8")) < 32:
        raise core_unavailable()
    return key


def audience(settings: Settings) -> str:
    return f"serviceflow-api:{settings.serviceflow_env}"


def create_access_token(user_id: int, settings: Settings) -> str:
    now = int(datetime.now(UTC).timestamp())
    return jwt.encode(
        {
            "sub": str(user_id),
            "iss": ISSUER,
            "aud": audience(settings),
            "iat": now,
            "nbf": now,
            "exp": now + ACCESS_TTL_SECONDS,
        },
        signing_key(settings),
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str, settings: Settings) -> int:
    if not token or len(token) > 4096:
        raise unauthorized()
    key = signing_key(settings)
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=audience(settings),
            options={
                "require": ["sub", "iss", "aud", "iat", "nbf", "exp"],
                "strict_aud": True,
            },
        )
        subject = claims["sub"]
        if (
            not isinstance(subject, str)
            or not subject.isascii()
            or not subject.isdecimal()
            or not 1 <= len(subject) <= 19
            or not 1 <= int(subject) <= 9223372036854775807
        ):
            raise unauthorized()
        if any(type(claims[name]) is not int for name in ("iat", "nbf", "exp")):
            raise unauthorized()
        if (
            claims["nbf"] != claims["iat"]
            or not 0 < claims["exp"] - claims["iat"] <= ACCESS_TTL_SECONDS
        ):
            raise unauthorized()
        return int(subject)
    except jwt.InvalidTokenError:
        raise unauthorized() from None
