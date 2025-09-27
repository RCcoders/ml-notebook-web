# backend/app/schemas/auth.py
from pydantic import BaseModel, EmailStr
from typing import Optional
from .user import UserResponse


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class TokenRefresh(BaseModel):
    refresh_token: str

class TokenData(BaseModel):
    user_id: str
    username: Optional[str] = None

class PasswordReset(BaseModel):
    email: EmailStr

class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str

class EmailVerification(BaseModel):
    token: str

class AuthResponse(BaseModel):
    user: UserResponse
    tokens: Token
    message: str = "Authentication successful"
    
    class Config:
        from_attributes = True