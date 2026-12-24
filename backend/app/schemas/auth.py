"""Bounded login input and public identity contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr

Role = Literal["EMPLOYEE", "ANALYST", "MANAGER"]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=1, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=128)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: int
    email: str
    display_name: str
    role: Role


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserSummary


class SupportTeamSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    team_id: int
    team_code: str
    name: str
