"""Protected reference-data API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.dependencies import IdentityDep, require_roles
from app.schemas.auth import SupportTeamSummary, UserSummary

router = APIRouter(tags=["Support teams"])
SupportStaff = Annotated[UserSummary, Depends(require_roles("ANALYST", "MANAGER"))]


@router.get("/support-teams", response_model=list[SupportTeamSummary])
def list_support_teams(
    user: SupportStaff, store: IdentityDep, response: Response
) -> list[SupportTeamSummary]:
    response.headers["Cache-Control"] = "no-store"
    return [SupportTeamSummary.model_validate(team) for team in store.active_teams()]
