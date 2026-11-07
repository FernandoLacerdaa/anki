from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Device = Literal["phone", "watch", "web"]


class SignUpRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str
    display_name: str | None = Field(default=None, max_length=80)
    device: Device = "phone"


class SignInRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str
    device: Device = "phone"


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str | None


class SessionResponse(BaseModel):
    """A new sign-in. `token` goes in `Authorization: Bearer …` on every later request; it is shown
    once and never retrievable again."""

    token: str
    user: UserResponse


class PairingStartResponse(BaseModel):
    code: str
    poll_secret: str
    expires_at: datetime
    interval_seconds: int


class PairingPollRequest(BaseModel):
    poll_secret: str = Field(max_length=128)


class PairingPollResponse(BaseModel):
    status: Literal["pending", "paired", "expired"]
    token: str | None = None
    user: UserResponse | None = None


class PairingConfirmRequest(BaseModel):
    code: str = Field(max_length=32)


class UsageResponse(BaseModel):
    used: int
    limit: int = Field(description="0 means unlimited")
    window_days: int
    next_free_at: datetime | None


class LimitsResponse(BaseModel):
    uploads: UsageResponse
    lessons: UsageResponse
    max_upload_mb: int


class AccountResponse(BaseModel):
    id: str
    email: str
    display_name: str | None
    created_at: datetime
    limits: LimitsResponse


class DeviceResponse(BaseModel):
    id: str
    device: str
    created_at: datetime
    last_used_at: datetime
    current: bool


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


class AccountDeleteRequest(BaseModel):
    password: str


class PasswordForgotRequest(BaseModel):
    email: str = Field(max_length=255)


class PasswordResetRequest(BaseModel):
    email: str = Field(max_length=255)
    code: str = Field(max_length=16)
    new_password: str
    device: Device = "phone"
