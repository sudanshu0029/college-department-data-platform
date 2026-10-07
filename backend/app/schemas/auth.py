from typing import Optional
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    """
    Credentials payload for user authentication.
    """

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """
    Bearer access token response payload.
    """

    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    """
    Decoded claims extracted from a verified JWT token.
    """

    sub: str
    role: str
    email: Optional[EmailStr] = None
    exp: Optional[int] = None
