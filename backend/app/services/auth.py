"""Verify passwords without revealing account existence."""

import secrets
from functools import lru_cache

from pwdlib.exceptions import HashVerificationError, UnknownHashError

from app.core.errors import unauthorized
from app.core.security import hash_password, normalize_email, verify_password
from app.models import User
from app.schemas.auth import UserSummary
from app.services.identity import IdentityStore

ROLES = {"EMPLOYEE", "ANALYST", "MANAGER"}


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(32))


def active_summary(user: User | None) -> UserSummary:
    if user is None or not user.is_active or user.role not in ROLES:
        raise unauthorized()
    return UserSummary.model_validate(user)


def authenticate(store: IdentityStore, email: str, password: str) -> UserSummary:
    # Unknown users still undergo password verification against a dummy hash.
    user = store.by_email(normalize_email(email))
    stored_hash = user.password_hash if user is not None and user.is_active else dummy_hash()
    try:
        valid = verify_password(password, stored_hash)
    except (UnknownHashError, HashVerificationError):
        valid = False
    if not valid or user is None or not user.is_active or user.role not in ROLES:
        raise unauthorized("INVALID_CREDENTIALS")
    return active_summary(user)
