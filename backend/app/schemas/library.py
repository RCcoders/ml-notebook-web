# app/schemas/library.py
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, HttpUrl
from enum import Enum
from datetime import datetime

# Remove any imports related to DatabaseConfig - we're using MongoDB now

class ResourceType(str, Enum):
    COURSE = "course"
    BOOK = "book"
    VIDEO = "video"
    DOCUMENTATION = "documentation"
    TUTORIAL = "tutorial"
    RESEARCH = "research"

class SkillLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"

class InteractionType(str, Enum):
    VIEW = "view"
    BOOKMARK = "bookmark"
    COMPLETE = "complete"
    RATE = "rate"

# Request/Response schemas
from pydantic import HttpUrl

class ResourceBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1, max_length=1000)
    resource_type: ResourceType
    category: str = Field(..., min_length=1, max_length=50)
    level: SkillLevel
    url: Optional[HttpUrl] = None
    author: Optional[str] = Field(None, max_length=100)
    provider: Optional[str] = Field(None, max_length=100)
    tags: List[str] = Field(default_factory=list)
    duration: Optional[str] = Field(None, max_length=50)
    is_free: bool = True
    is_featured: bool = False

    # 🆕 New field for image
    image_url: Optional[HttpUrl] = None


class ResourceCreate(ResourceBase):
    pass

class ResourceUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, min_length=1, max_length=1000)
    resource_type: Optional[ResourceType] = None
    category: Optional[str] = Field(None, min_length=1, max_length=50)
    level: Optional[SkillLevel] = None
    url: Optional[HttpUrl] = None
    author: Optional[str] = Field(None, max_length=100)
    provider: Optional[str] = Field(None, max_length=100)
    tags: Optional[List[str]] = None
    duration: Optional[str] = Field(None, max_length=50)
    is_free: Optional[bool] = None
    is_featured: Optional[bool] = None

class ResourceResponse(ResourceBase):
    id: str = Field(alias="_id")
    rating: float = 0.0
    view_count: int = 0
    is_active: bool = True
    created_at: Optional[datetime] = None
    created_by: Optional[str] = None

    class Config:
        allow_population_by_field_name = True

class ResourceInteraction(BaseModel):
    interaction_type: InteractionType
    rating: Optional[int] = Field(None, ge=1, le=5)
    review: Optional[str] = Field(None, max_length=500)

class ResourceSearchFilters(BaseModel):
    category: Optional[str] = None
    resource_type: Optional[ResourceType] = None
    level: Optional[SkillLevel] = None
    is_free: Optional[bool] = None
    featured: Optional[bool] = None

class ResourceListResponse(BaseModel):
    items: List[ResourceResponse]
    total: int
    page: int
    per_page: int
    pages: int
    has_next: bool
    has_prev: bool