"""Application login and authenticated identity lookup."""

from fastapi import APIRouter, Response

from app.api.dependencies import CurrentUser, IdentityDep, SettingsDep
from app.core.tokens import ACCESS_TTL_SECONDS, create_access_token, signing_key
from app.schemas.auth import LoginRequest, LoginResponse, UserSummary
from app.services.auth import authenticate

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse)
def login(
    request: LoginRequest,
    response: Response,
    settings: SettingsDep,
    store: IdentityDep,
) -> LoginResponse:
    signing_key(settings)
    user = authenticate(store, request.email, request.password.get_secret_value())
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(
        access_token=create_access_token(user.user_id, settings),
        expires_in=ACCESS_TTL_SECONDS,
        user=user,
    )


@router.get("/me", response_model=UserSummary)
def me(user: CurrentUser, response: Response) -> UserSummary:
    response.headers["Cache-Control"] = "no-store"
    return user
