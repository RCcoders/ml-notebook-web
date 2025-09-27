
# app/schemas/__init__.py
"""Pydantic schemas for request/response validation"""

# Only import what exists and works with MongoDB setup

# For now, only import library schemas to avoid auth import errors
from .library import (
    ResourceCreate, ResourceUpdate, ResourceResponse, ResourceInteraction,
    ResourceSearchFilters, ResourceListResponse, ResourceType, SkillLevel,
    InteractionType
)

# Comment out auth imports until auth.py is fixed
# from .auth import (
#     UserCreate, UserLogin, UserResponse, UserUpdate,
#     TokenResponse, PasswordReset, PasswordResetConfirm, ChangePassword,
#     UserRole
# )

__all__ = [
    # Common
    "PaginatedResponse",
    "MessageResponse", 
    "ErrorResponse",
    
    # Library - only these are working for now
    "ResourceCreate",
    "ResourceUpdate", 
    "ResourceResponse",
    "ResourceInteraction",
    "ResourceSearchFilters",
    "ResourceListResponse",
    "ResourceType",
    "SkillLevel",
    "InteractionType",
]
