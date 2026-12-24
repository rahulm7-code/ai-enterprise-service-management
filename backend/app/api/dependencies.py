"""Resolve active identity and current role on every protected request."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import ServiceError, unauthorized
from app.core.tokens import decode_access_token
from app.db.session import get_db_session
from app.schemas.auth import Role, UserSummary
from app.services.auth import active_summary
from app.services.identity import IdentityStore, SQLIdentityStore

bearer = HTTPBearer(auto_error=False)
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_identity_store(session: Annotated[Session, Depends(get_db_session)]) -> IdentityStore:
    return SQLIdentityStore(session)


IdentityDep = Annotated[IdentityStore, Depends(get_identity_store)]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: SettingsDep,
    store: IdentityDep,
) -> UserSummary:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()
    user_id = decode_access_token(credentials.credentials, settings)
    return active_summary(store.by_id(user_id))


CurrentUser = Annotated[UserSummary, Depends(get_current_user)]


def require_roles(*allowed: Role) -> Callable[..., UserSummary]:
    def authorize(user: CurrentUser) -> UserSummary:
        if user.role not in allowed:
            raise ServiceError(403, "FORBIDDEN", "Insufficient role for this operation")
        return user

    return authorize
