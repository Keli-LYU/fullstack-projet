from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
)

from app.core.identity import normalize_display_name


def _strip_name(value):
    return normalize_display_name(value) if isinstance(value, str) else value


NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]
DisplayName = Annotated[str, Field(min_length=1, max_length=80), BeforeValidator(_strip_name)]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=255)
    password: NewPassword
    display_name: DisplayName

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.casefold()


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: EmailStr
    display_name: str


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: DisplayName


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: NewPassword


class PasswordChanged(BaseModel):
    message: str
