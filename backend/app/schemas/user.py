# app/schemas/user.py
from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class SkillLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"
    MODERATOR = "moderator"


class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    full_name: Optional[str] = Field(None, max_length=100)
    interests: Optional[List[str]] = []


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=100)

    @validator('password')
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        return v

    @validator('username')
    def validate_username(cls, v):
        if len(v) < 3:
            raise ValueError('Username must be at least 3 characters long')
        return v


class UserCreateOAuth(BaseModel):
    """Schema for OAuth user creation - no password validation"""
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    full_name: Optional[str] = Field(None, max_length=100)
    interests: Optional[List[str]] = []
    oauth_provider: Optional[str] = None
    oauth_id: Optional[str] = None

    @validator('username')
    def validate_username(cls, v):
        if len(v) < 3:
            raise ValueError('Username must be at least 3 characters long')
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    bio: Optional[str] = None
    location: Optional[str] = None
    github_username: Optional[str] = None
    linkedin_url: Optional[str] = None
    preferred_topics: Optional[List[str]] = None
    learning_goals: Optional[List[str]] = None


class UserResponse(UserBase):
    id: str  # Changed from UUID to str to match your model
    role: str
    is_active: bool
    is_verified: bool
    skill_level: Optional[str] = None
    bio: Optional[str] = None
    location: Optional[str] = None
    github_username: Optional[str] = None
    linkedin_url: Optional[str] = None
    preferred_topics: List[str] = []
    learning_goals: List[str] = []
    created_at: datetime
    last_login: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    # Statistics
    total_study_time: int = 0
    modules_completed: int = 0
    tests_taken: int = 0
    current_streak: int = 0
    longest_streak: int = 0

    class Config:
        from_attributes = True


class UserStats(BaseModel):
    total_study_time: int
    modules_completed: int
    tests_taken: int
    current_streak: int
    longest_streak: int
    weekly_activity: List[Dict[str, Any]] = []
    skill_progression: List[Dict[str, Any]] = []