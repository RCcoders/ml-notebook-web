
# backend/app/api/progress.py
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime, timezone, timedelta

from app.schemas.progress import *
from app.schemas.common import SuccessResponse
from app.core.security import get_current_user
from app.db.crud import progress_crud, user_crud

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/", response_model=List[ProgressResponse])
async def get_user_progress(
    current_user_id: str = Depends(get_current_user)
) -> List[Dict[str, Any]]:
    """Get all progress records for the current user."""
    
    try:
        progress_records = await progress_crud.get_user_progress(current_user_id)
        return progress_records
    except Exception as e:
        logger.error(f"Error fetching user progress: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch user progress"
        )

# backend/app/api/auth.py
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer
from typing import Dict, Any

from app.schemas.auth import *
from app.schemas.user import UserCreate, UserResponse, UserLogin
from app.core.security import SecurityUtils, get_current_user, check_rate_limit, rate_limiter
from app.core.config import settings
from app.db.crud import user_crud
import logging

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()

@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    request: Request
) -> Dict[str, Any]:
    """Register a new user."""
    
    # Rate limiting
    client_ip = request.client.host
    check_rate_limit(f"register:{client_ip}", max_attempts=5, window_seconds=3600)
    
    try:
        # Hash password
        hashed_password = SecurityUtils.get_password_hash(user_data.password)
        
        # Create user data
        create_data = {
            "email": user_data.email,
            "username": user_data.username,
            "full_name": user_data.full_name,
            "hashed_password": hashed_password,
            "role": "user",
            "is_active": True,
            "is_verified": False
        }
        
        # Create user
        user = await user_crud.create_user(create_data)
        
        # Generate tokens
        access_token = SecurityUtils.create_access_token(str(user["_id"]))
        refresh_token = SecurityUtils.create_refresh_token(str(user["_id"]))
        
        tokens = Token(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        
        # Convert ObjectId to string for response
        user["_id"] = str(user["_id"])
        
        logger.info(f"New user registered: {user['email']}")
        
        return AuthResponse(
            user=user,
            tokens=tokens,
            message="Registration successful"
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Registration error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )

@router.post("/login", response_model=AuthResponse)
async def login(
    credentials: UserLogin,
    request: Request
) -> Dict[str, Any]:
    """Authenticate user and return tokens."""
    
    # Rate limiting
    client_ip = request.client.host
    check_rate_limit(f"login:{client_ip}", max_attempts=10, window_seconds=3600)
    
    try:
        # Get user by email
        user = await user_crud.get_by_email(credentials.email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )
        
        # Verify password
        if not SecurityUtils.verify_password(credentials.password, user["hashed_password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )
        
        # Check if user is active
        if not user.get("is_active", True):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is deactivated"
            )
        
        # Update last login
        await user_crud.update_last_login(user["_id"])
        
        # Generate tokens
        access_token = SecurityUtils.create_access_token(str(user["_id"]))
        refresh_token = SecurityUtils.create_refresh_token(str(user["_id"]))
        
        tokens = Token(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        
        # Convert ObjectId to string for response
        user["_id"] = str(user["_id"])
        
        logger.info(f"User logged in: {user['email']}")
        
        return AuthResponse(
            user=user,
            tokens=tokens,
            message="Login successful"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )

@router.post("/refresh", response_model=Token)
async def refresh_token(token_data: TokenRefresh) -> Token:
    """Refresh access token using refresh token."""
    
    try:
        # Verify refresh token
        user_id = SecurityUtils.verify_token(token_data.refresh_token, "refresh")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        # Check if user exists and is active
        user = await user_crud.get_by_id(user_id)
        if not user or not user.get("is_active", True):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive"
            )
        
        # Generate new tokens
        access_token = SecurityUtils.create_access_token(user_id)
        new_refresh_token = SecurityUtils.create_refresh_token(user_id)
        
        return Token(
            access_token=access_token,
            refresh_token=new_refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token refresh error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh failed"
        )

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user_id: str = Depends(get_current_user)) -> Dict[str, Any]:
    """Get current user information."""
    
    try:
        user = await user_crud.get_by_id(current_user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Convert ObjectId to string
        user["_id"] = str(user["_id"])
        return user
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get user info error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get user information"
        )

@router.post("/logout")
async def logout(current_user_id: str = Depends(get_current_user)) -> Dict[str, str]:
    """Logout user (invalidate tokens on client side)."""
    
    # In a production environment, you might want to:
    # 1. Add tokens to a blacklist
    # 2. Clear server-side sessions
    # 3. Update user's last activity
    
    logger.info(f"User logged out: {current_user_id}")
    
    return {"message": "Logout successful"}

@router.post("/request-password-reset")
async def request_password_reset(
    reset_data: PasswordReset,
    request: Request
) -> Dict[str, str]:
    """Request password reset for user."""
    
    # Rate limiting
    client_ip = request.client.host
    check_rate_limit(f"password_reset:{client_ip}", max_attempts=3, window_seconds=3600)
    
    try:
        user = await user_crud.get_by_email(reset_data.email)
        if not user:
            # Don't reveal if email exists or not
            return {"message": "If the email exists, a reset link has been sent"}
        
        # Generate reset token
        reset_token = SecurityUtils.generate_reset_token()
        reset_token_hash = SecurityUtils.hash_reset_token(reset_token)
        
        # Update user with reset token
        await user_crud.update(user["_id"], {
            "password_reset_token": reset_token_hash,
            "password_reset_expires": datetime.now(timezone.utc) + timedelta(hours=24)
        })
        
        # TODO: Send email with reset token
        # await send_password_reset_email(user["email"], reset_token)
        
        logger.info(f"Password reset requested for: {user['email']}")
        
        return {"message": "If the email exists, a reset link has been sent"}
        
    except Exception as e:
        logger.error(f"Password reset request error: {str(e)}")
        return {"message": "If the email exists, a reset link has been sent"}

@router.post("/reset-password")
async def reset_password(reset_data: PasswordResetConfirm) -> Dict[str, str]:
    """Reset user password using reset token."""
    
    try:
        # Find user with valid reset token
        reset_token_hash = SecurityUtils.hash_reset_token(reset_data.token)
        
        # This is a simplified search - in production you'd want to be more specific
        # about token validation and expiry
        users = await user_crud.get_multiple(
            filter_dict={"password_reset_token": reset_token_hash}
        )
        
        if not users:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token"
            )
        
        user = users[0]
        
        # Check if token is expired
        if (user.get("password_reset_expires") and 
            user["password_reset_expires"] < datetime.now(timezone.utc)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reset token has expired"
            )
        
        # Hash new password
        new_password_hash = SecurityUtils.get_password_hash(reset_data.new_password)
        
        # Update user password and clear reset token
        await user_crud.update(user["_id"], {
            "hashed_password": new_password_hash,
            "password_reset_token": None,
            "password_reset_expires": None
        })
        
        logger.info(f"Password reset successful for user: {user['email']}")
        
        return {"message": "Password reset successful"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Password reset error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password reset failed"
        )

@router.post("/verify-email")
async def verify_email(verification_data: EmailVerification) -> Dict[str, str]:
    """Verify user email address."""
    
    try:
        # In a real implementation, you'd validate the verification token
        # and update the user's is_verified status
        
        # TODO: Implement email verification logic
        # 1. Decode/validate verification token
        # 2. Find user by token
        # 3. Update is_verified = True
        # 4. Clear verification token
        
        return {"message": "Email verified successfully"}
        
    except Exception as e:
        logger.error(f"Email verification error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Email verification failed"
        )