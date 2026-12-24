"""SQL-backed user and team lookup, isolated from HTTP routing."""

from typing import Protocol

from sqlalchemy import select, true
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import core_unavailable
from app.core.security import normalize_email
from app.models import SupportTeam, User


class IdentityStore(Protocol):
    def by_email(self, email: str) -> User | None: ...

    def by_id(self, user_id: int) -> User | None: ...

    def active_teams(self) -> list[SupportTeam]: ...


class SQLIdentityStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def by_email(self, email: str) -> User | None:
        try:
            return self.session.scalar(select(User).where(User.email == normalize_email(email)))
        except SQLAlchemyError:
            raise core_unavailable() from None

    def by_id(self, user_id: int) -> User | None:
        try:
            return self.session.get(User, user_id)
        except SQLAlchemyError:
            raise core_unavailable() from None

    def active_teams(self) -> list[SupportTeam]:
        try:
            return list(
                self.session.scalars(
                    select(SupportTeam)
                    .where(SupportTeam.is_active == true())
                    .order_by(SupportTeam.team_code)
                )
            )
        except SQLAlchemyError:
            raise core_unavailable() from None
