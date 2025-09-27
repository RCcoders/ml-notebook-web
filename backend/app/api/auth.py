# backend/app/api/auth.py
from app.schemas.user import UserCreate, UserCreateOAuth, UserResponse, UserLogin
from datetime import datetime, timedelta, timezone
from sqlite3 import IntegrityError
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer
from fastapi.responses import RedirectResponse, JSONResponse
from typing import Dict, Any
from sqlalchemy.orm import Session
import logging
from authlib.integrations.starlette_client import OAuth

from app.db.database import get_db
from app.schemas.auth import (
    AuthResponse,
    Token,
    TokenRefresh,
    PasswordReset,
    PasswordResetConfirm,
    EmailVerification,
)
from app.core.security import SecurityUtils, get_current_user, check_rate_limit
from app.core.config import settings
from app.db.crud import UserCRUD, user_crud
from app.db.models import User

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()


# ---------------------- OAUTH CONFIG ----------------------
oauth = OAuth()
oauth.register(
    name="github",
    client_id=settings.GITHUB_CLIENT_ID,
    client_secret=settings.GITHUB_CLIENT_SECRET,
    access_token_url="https://github.com/login/oauth/access_token",
    authorize_url="https://github.com/login/oauth/authorize",
    api_base_url="https://api.github.com/",
    client_kwargs={"scope": "user:email"},
)
oauth.register(
    name="google",
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    access_token_url="https://oauth2.googleapis.com/token",
    authorize_url="https://accounts.google.com/o/oauth2/auth",
    api_base_url="https://www.googleapis.com/oauth2/v2/",
    client_kwargs={"scope": "email profile"},
)
oauth.register(
    name="linkedin",
    client_id=settings.LINKEDIN_CLIENT_ID,
    client_secret=settings.LINKEDIN_CLIENT_SECRET,
    access_token_url="https://www.linkedin.com/oauth/v2/accessToken",
    authorize_url="https://www.linkedin.com/oauth/v2/authorization",
    api_base_url="https://api.linkedin.com/v2/",
    client_kwargs={"scope": "r_emailaddress r_liteprofile"},
)

# ---------------------- OAUTH HELPER ----------------------
def oauth_login(db: Session, user_data: UserCreateOAuth) -> User:
    """
    Handles OAuth login safely:
    - Returns existing user if found
    - Creates a new user if not found
    - Ensures unique username
    """
    # Try to find existing user by email or OAuth ID + provider
    user = db.query(User).filter(
        (User.email == user_data.email) |
        ((User.oauth_provider == user_data.oauth_provider) & (User.oauth_id == user_data.oauth_id))
    ).first()

    if user:
        # Existing user: update last login
        user.last_login = datetime.now(timezone.utc)
        db.commit()
        db.refresh(user)
        return user

    # Ensure unique username
    base_username = user_data.username or user_data.email.split('@')[0]
    unique_username = base_username
    counter = 1
    while db.query(User).filter(User.username == unique_username).first():
        unique_username = f"{base_username}_{counter}"
        counter += 1
    user_data.username = unique_username

    # Create new OAuth user
    return UserCRUD().create_oauth_user(db, user_data)


# ---------------------- SIGNUP ----------------------
@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    """Register a new user."""
    client_ip = request.client.host
    try:
        check_rate_limit(f"register:{client_ip}", max_attempts=5, window_seconds=3600)
    except Exception:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many registration attempts")

    try:
        existing_user = user_crud.get_by_email(db, user_data.email)
        if existing_user:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User with this email already exists")

        hashed_password = SecurityUtils.get_password_hash(user_data.password)
        try:
            user = user_crud.create_user(db, user_data, hashed_password)
            db.commit()
            db.refresh(user)
        except IntegrityError as e:
            db.rollback()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User creation failed")

        user_response = UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            full_name=user.full_name or "",
            interests=user.interests or [],
            role=str(user.role),
            is_active=user.is_active,
            is_verified=user.is_verified,
            skill_level=None,
            bio=None,
            location=None,
            github_username=None,
            linkedin_url=None,
            preferred_topics=[],
            learning_goals=[],
            created_at=user.created_at,
            last_login=user.last_login,
            updated_at=getattr(user, 'updated_at', user.created_at),
            total_study_time=0,
            modules_completed=0,
            tests_taken=0,
            current_streak=0,
            longest_streak=0,
        )

        access_token = SecurityUtils.create_access_token(str(user.id))
        refresh_token = SecurityUtils.create_refresh_token(str(user.id))

        tokens = Token(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

        return AuthResponse(user=user_response, tokens=tokens, message="Registration successful")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Registration failed")


# ---------------------- LOGIN ----------------------
@router.post("/login", response_model=AuthResponse)
def login(credentials: UserLogin, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    """Authenticate user and return tokens."""
    client_ip = request.client.host
    check_rate_limit(f"login:{client_ip}", max_attempts=10, window_seconds=3600)
    try:
        user = user_crud.get_by_email(db, credentials.email)
        if not user or not SecurityUtils.verify_password(credentials.password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is deactivated")

        user_crud.update_last_login(db, user.id)
        user_response = UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            full_name=user.full_name or "",
            interests=user.interests or [],
            role=str(user.role),
            is_active=user.is_active,
            is_verified=user.is_verified,
            skill_level=None,
            bio=None,
            location=None,
            github_username=None,
            linkedin_url=None,
            preferred_topics=[],
            learning_goals=[],
            created_at=user.created_at,
            last_login=user.last_login,
            updated_at=getattr(user, 'updated_at', user.created_at),
            total_study_time=0,
            modules_completed=0,
            tests_taken=0,
            current_streak=0,
            longest_streak=0,
        )

        access_token = SecurityUtils.create_access_token(str(user.id))
        refresh_token = SecurityUtils.create_refresh_token(str(user.id))

        tokens = Token(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
        return AuthResponse(user=user_response, tokens=tokens, message="Login successful")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Login failed")


# ---------------------- SOCIAL LOGIN ----------------------
@router.get("/{provider}/login")
async def social_login(provider: str, request: Request):
    """Redirect user to provider's authorization page."""
    logger.info(f"Social login attempt with provider: {provider}")
    
    # Validate provider - check if the client exists
    valid_providers = ['github', 'google', 'linkedin']
    if provider not in valid_providers:
        logger.error(f"Unsupported provider: {provider}")
        return JSONResponse(
            {"detail": f"Unsupported provider: {provider}. Supported providers: github, google, linkedin"}, 
            status_code=400
        )
    
    try:
        # Get the OAuth client for this provider
        oauth_client = getattr(oauth, provider)
        if not oauth_client:
            raise AttributeError(f"OAuth client for {provider} not found")
            
        redirect_uri = str(request.url_for("social_callback", provider=provider))
        logger.info(f"Redirect URI for {provider}: {redirect_uri}")
        
        return await oauth_client.authorize_redirect(request, redirect_uri)
        
    except AttributeError as e:
        logger.error(f"OAuth client not configured for {provider}: {str(e)}")
        return JSONResponse(
            {"detail": f"{provider} authentication is not configured on the server"}, 
            status_code=500
        )
    except Exception as e:
        logger.error(f"Failed to initiate {provider} OAuth flow: {str(e)}", exc_info=True)
        return JSONResponse(
            {"detail": f"Failed to initiate {provider} authentication. Please try again later."}, 
            status_code=500
        )
        
        
@router.get("/{provider}/callback", name="social_callback")
async def social_callback(provider: str, request: Request, db: Session = Depends(get_db)):
    """Handle provider callback, create/find user, issue tokens."""
    logger.info(f"Social callback received for provider: {provider}")

    valid_providers = ['github', 'google', 'linkedin']
    if provider not in valid_providers:
        error_url = f"{settings.FRONTEND_URL}/auth/login?error=unsupported_provider"
        return RedirectResponse(url=error_url)

    try:
        oauth_client = getattr(oauth, provider)
        token = await oauth_client.authorize_access_token(request)

        # Extract user info
        email = username = full_name = oauth_id = None

        if provider == "github":
            user_info = await oauth.github.get("user", token=token)
            data = user_info.json()
            email = data.get("email")
            username = data.get("login")
            full_name = data.get("name")
            oauth_id = str(data.get("id"))
            if not email:
                emails_resp = await oauth.github.get("user/emails", token=token)
                emails_data = emails_resp.json()
                primary_email = next((e for e in emails_data if e["primary"]), None)
                email = primary_email["email"] if primary_email else None

        elif provider == "google":
            data = (await oauth.google.get("userinfo", token=token)).json()
            email = data.get("email")
            username = data.get("name")
            full_name = data.get("name")
            oauth_id = data.get("id")

        elif provider == "linkedin":
            profile = (await oauth.linkedin.get("me", token=token)).json()
            email_resp = await oauth.linkedin.get(
                "emailAddress?q=members&projection=(elements*(handle~))", token=token
            )
            email_data = email_resp.json()
            email = email_data["elements"][0]["handle~"]["emailAddress"]
            username = profile.get("localizedFirstName")
            full_name = f"{profile.get('localizedFirstName', '')} {profile.get('localizedLastName', '')}".strip()
            oauth_id = profile.get("id")

        if not email:
            logger.error(f"No email received from {provider}")
            error_url = f"{settings.FRONTEND_URL}/auth/login?error=no_email"
            return RedirectResponse(url=error_url)

        # Ensure unique username
        base_username = username or email.split('@')[0]
        unique_username = base_username
        counter = 1
        while user_crud.get_by_username(db, unique_username):
            unique_username = f"{base_username}_{counter}"
            counter += 1

        # Build OAuth user data schema
        oauth_user_data = UserCreateOAuth(
            email=email,
            username=unique_username,
            full_name=full_name or unique_username,
            interests=[],
            oauth_provider=provider,
            oauth_id=oauth_id
        )

        # Use helper function for login/create
        user = oauth_login(db, oauth_user_data)
        logger.info(f"OAuth login successful for {email} via {provider}")

        # Generate tokens
        access_token = SecurityUtils.create_access_token(str(user.id))
        refresh_token = SecurityUtils.create_refresh_token(str(user.id))

        # Determine redirect
        success_url = f"{settings.FRONTEND_URL}/dashboard" if getattr(user, 'skill_level', None) else f"{settings.FRONTEND_URL}/test"

        # Set tokens as cookies
        response = RedirectResponse(url=success_url)
        response.set_cookie(
            "access_token", 
            access_token, 
            httponly=True, 
            secure=settings.ENVIRONMENT == "production",
            samesite="lax",
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        response.set_cookie(
            "refresh_token", 
            refresh_token, 
            httponly=True, 
            secure=settings.ENVIRONMENT == "production",
            samesite="lax",
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
        )

        return response

    except Exception as e:
        logger.error(f"Social login failed for {provider}: {str(e)}", exc_info=True)
        error_url = f"{settings.FRONTEND_URL}/auth/login?error=auth_failed&provider={provider}"
        return RedirectResponse(url=error_url)

    
# ---------------------- REFRESH TOKEN ----------------------
@router.post("/refresh", response_model=Token)
def refresh_token(token_data: TokenRefresh, db: Session = Depends(get_db)) -> Token:
    """Refresh access token using refresh token."""
    user_id = SecurityUtils.verify_token(token_data.refresh_token, "refresh")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user = user_crud.get_by_id(db, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    access_token = SecurityUtils.create_access_token(str(user.id))
    new_refresh_token = SecurityUtils.create_refresh_token(str(user.id))
    return Token(access_token=access_token, refresh_token=new_refresh_token, expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)


# ---------------------- GET USER ----------------------
@router.get("/me", response_model=UserResponse)
def get_current_user_info(current_user_id: str = Depends(get_current_user), db: Session = Depends(get_db)) -> UserResponse:
    user = user_crud.get_by_id(db, int(current_user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        full_name=user.full_name or "",
        interests=user.interests or [],
        role=str(user.role),
        is_active=user.is_active,
        is_verified=user.is_verified,
        skill_level=None,
        bio=None,
        location=None,
        github_username=None,
        linkedin_url=None,
        preferred_topics=[],
        learning_goals=[],
        created_at=user.created_at,
        last_login=user.last_login,
        updated_at=getattr(user, 'updated_at', user.created_at),
        total_study_time=0,
        modules_completed=0,
        tests_taken=0,
        current_streak=0,
        longest_streak=0,
    )


# ---------------------- LOGOUT ----------------------
@router.post("/logout")
def logout(current_user_id: str = Depends(get_current_user)) -> Dict[str, str]:
    logger.info(f"User logged out: {current_user_id}")
    return {"message": "Logout successful"}
