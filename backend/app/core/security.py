"""Password hashing and normalized synthetic user identifiers."""

from pwdlib import PasswordHash

_password_hasher = PasswordHash.recommended()


def normalize_email(email: str) -> str:
    return email.strip().casefold()


def hash_password(password: str) -> str:
    if not 12 <= len(password) <= 128:
        raise ValueError("Use a password between 12 and 128 characters")
    return _password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    return _password_hasher.verify(password, stored_hash)
