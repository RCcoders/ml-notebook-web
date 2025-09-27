# app/db/models.py
from datetime import datetime
from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, Text, DateTime, JSON
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql import func
from sqlalchemy.ext.declarative import declarative_base
import enum

Base = declarative_base()


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    USER = "user"
    MODERATOR = "moderator"


class SkillLevel(str, enum.Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class TestStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class QuestionDifficulty(str, enum.Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class ResourceType(str, enum.Enum):
    VIDEO = "video"
    ARTICLE = "article"
    NOTEBOOK = "notebook"
    TUTORIAL = "tutorial"


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "ml_platform"}
    
    id = Column(String, primary_key=True)  # UUID string
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=True)
    hashed_password = Column(String, nullable=True)  # Can be empty for OAuth users
    role = Column(String, default=UserRole.USER.value)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    interests = Column(JSON, default=list)  # Changed from ARRAY to JSON for SQLite compatibility
    
    # OAuth fields
    oauth_provider = Column(String, nullable=True)  # 'github', 'google', 'linkedin'
    oauth_id = Column(String, nullable=True)  # Provider's user ID
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Optional profile fields
    bio = Column(Text, nullable=True)
    location = Column(String, nullable=True)
    github_username = Column(String, nullable=True)
    linkedin_url = Column(String, nullable=True)
    skill_level = Column(String, nullable=True)  # 'beginner', 'intermediate', 'advanced'


class TestSession(Base):
    __tablename__ = "test_sessions"
    __table_args__ = {"schema": "ml_platform"}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(String, ForeignKey("ml_platform.users.id"))  # Changed to String
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    status = Column(String, default=TestStatus.PENDING.value)


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = {"schema": "ml_platform"}

    id = Column(String, primary_key=True)  # UUID string
    title = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=False)
    resource_type = Column(String(50), nullable=False, index=True)
    category = Column(String(100), nullable=False, index=True)
    level = Column(String(20), nullable=False, index=True)

    # Content and metadata
    url = Column(Text)
    author = Column(String(200))
    provider = Column(String(200))
    duration = Column(String(50))

    # JSON field for tags
    tags = Column(JSON, default=list)

    image_url = Column(String(500), nullable=True)

    # Metrics
    rating = Column(Float, default=0.0)
    view_count = Column(Integer, default=0)

    # Flags
    is_free = Column(Boolean, default=True, index=True)
    is_featured = Column(Boolean, default=False, index=True)
    is_active = Column(Boolean, default=True, index=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def to_dict(self):
        """Convert model to dictionary for API responses"""
        return {
            "_id": self.id,  # Frontend expects _id
            "title": self.title,
            "description": self.description,
            "resource_type": self.resource_type,
            "category": self.category,
            "level": self.level,
            "url": self.url,
            "author": self.author,
            "provider": self.provider,
            "duration": self.duration,
            "tags": self.tags or [],
            "image_url": self.image_url,
            "rating": self.rating or 0.0,
            "view_count": self.view_count or 0,
            "is_free": self.is_free,
            "is_featured": self.is_featured,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UserProgress(Base):
    __tablename__ = "user_progress"
    __table_args__ = {"schema": "ml_platform"}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(String, ForeignKey("ml_platform.users.id"))  # Changed to String
    test_session_id = Column(Integer, ForeignKey("ml_platform.test_sessions.id"))
    score = Column(Integer, default=0)
    completed = Column(Boolean, default=False)


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = {"schema": "ml_platform"}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    test_session_id = Column(Integer, ForeignKey("ml_platform.test_sessions.id"))
    question_text = Column(Text, nullable=False)
    difficulty = Column(String, default=QuestionDifficulty.MEDIUM.value)
    correct_answer = Column(String, nullable=False)