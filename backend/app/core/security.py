from datetime import datetime, timedelta
from typing import Any, Union, Optional
import secrets
import hashlib
import hmac

import jwt  # from PyJWT
from jwt import ExpiredSignatureError, InvalidTokenError

from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT token security
security = HTTPBearer()


class SecurityUtils:
    """Security utilities for authentication and authorization."""

    # ---------------- Password Handling ----------------
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    def get_password_hash(password: str) -> str:
        """Generate password hash."""
        return pwd_context.hash(password)

    # ---------------- JWT Handling ----------------
    @staticmethod
    def _create_token(subject: Union[str, Any], expires_delta: timedelta, token_type: str) -> str:
        """Internal helper to generate JWT token."""
        expire = datetime.utcnow() + expires_delta
        to_encode = {
            "exp": expire,
            "sub": str(subject),
            "type": token_type
        }
        return jwt.encode(
            to_encode,
            settings.SECRET_KEY,
            algorithm=settings.ALGORITHM
        )

    @staticmethod
    def create_access_token(subject: Union[str, Any]) -> str:
        """Create JWT access token."""
        return SecurityUtils._create_token(
            subject,
            timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
            token_type="access"
        )

    @staticmethod
    def create_refresh_token(subject: Union[str, Any]) -> str:
        """Create JWT refresh token."""
        return SecurityUtils._create_token(
            subject,
            timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            token_type="refresh"
        )

    @staticmethod
    def verify_token(token: str, token_type: str = "access") -> Optional[str]:
        """Verify JWT token and return subject if valid."""
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM]
            )

            if payload.get("type") != token_type:
                return None

            user_id: str = payload.get("sub")
            if not user_id:
                return None

            return user_id

        except ExpiredSignatureError:
            return None
        except InvalidTokenError:
            return None

    # ---------------- Reset Token Handling ----------------
    @staticmethod
    def generate_reset_token() -> str:
        """Generate secure random token for password reset."""
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_reset_token(token: str) -> str:
        """Hash reset token for secure storage."""
        return hashlib.sha256(token.encode()).hexdigest()

    @staticmethod
    def verify_reset_token(token: str, stored_hash: str, timestamp: datetime) -> bool:
        """Verify password reset token."""
        # Check if token has expired (24 hours)
        if datetime.utcnow() - timestamp > timedelta(hours=24):
            return False

        # Verify token hash
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        return hmac.compare_digest(token_hash, stored_hash)


# ---------------- Dependencies ----------------
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> str:
    """Dependency to get current user from JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        token = credentials.credentials
        user_id = SecurityUtils.verify_token(token)

        if user_id is None:
            raise credentials_exception

        return user_id

    except Exception:
        raise credentials_exception


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Optional[str]:
    """Optional dependency to get current user (returns None if not authenticated)."""
    if not credentials:
        return None

    try:
        token = credentials.credentials
        user_id = SecurityUtils.verify_token(token)
        return user_id
    except Exception:
        return None


async def get_admin_user(current_user_id: str = Depends(get_current_user)) -> str:
    """Dependency for admin-only endpoints (placeholder)."""
    # TODO: Implement proper admin role checking
    return current_user_id


# ---------------- Rate Limiting ----------------
class RateLimiter:
    """Simple in-memory rate limiter."""

    def __init__(self):
        self.attempts = {}

    def is_allowed(self, key: str, max_attempts: int, window_seconds: int) -> bool:
        """Check if request is within rate limits."""
        now = datetime.utcnow()

        if key not in self.attempts:
            self.attempts[key] = []

        # Remove old attempts outside the window
        self.attempts[key] = [
            attempt for attempt in self.attempts[key]
            if (now - attempt).total_seconds() < window_seconds
        ]

        # Check if within limits
        if len(self.attempts[key]) >= max_attempts:
            return False

        # Record this attempt
        self.attempts[key].append(now)
        return True


# Global rate limiter instance
rate_limiter = RateLimiter()


def check_rate_limit(key: str, max_attempts: int = 5, window_seconds: int = 300):
    """Rate limiting dependency."""
    if not rate_limiter.is_allowed(key, max_attempts, window_seconds):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later."
        )
    return True
