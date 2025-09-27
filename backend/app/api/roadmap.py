# backend/app/api/roadmap.py
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from typing import List, Dict, Any, Optional
import logging

from app.schemas.roadmap import *
from app.schemas.common import PaginatedResponse  # Ensure app/schemas/common.py exists and contains PaginatedResponse
from app.core.security import get_current_user, get_admin_user
from app.db.crud import progress_crud, user_crud
from app.services.recommender import RoadmapGenerator
from app.db.models import SkillLevel

logger = logging.getLogger(__name__)
router = APIRouter()

# Initialize roadmap generator
roadmap_generator = RoadmapGenerator()

@router.post("/generate", response_model=RoadmapRecommendation)
async def generate_personalized_roadmap(
    config: RoadmapGenerate,
    current_user_id: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """Generate a personalized learning roadmap for the user."""
    
    try:
        # Get user information
        user = await user_crud.get_by_id(current_user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Get user's current progress
        user_progress = await progress_crud.get_user_progress(current_user_id)
        
        # Generate roadmap recommendation
        recommendation = await roadmap_generator.generate_roadmap(
            user_id=current_user_id,
            skill_level=config.skill_level,
            focus_areas=config.focus_areas,
            available_time_per_week=config.available_time_per_week,
            target_completion_weeks=config.target_completion_weeks,
            preferred_learning_style=config.preferred_learning_style,
            specific_goals=config.specific_goals,
            current_progress=user_progress
        )
        
        logger.info(f"Roadmap generated for user {current_user_id}: {config.skill_level}")
        
        return recommendation
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Generate roadmap error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate roadmap"
        )

@router.get("/my-roadmaps", response_model=List[LearningPathResponse])
async def get_user_roadmaps(
    current_user_id: str = Depends(get_current_user)
) -> List[Dict[str, Any]]:
    """Get user's learning paths/roadmaps."""
    
    try:
        # Get user's learning paths
        paths = await roadmap_generator.get_user_paths(current_user_id)
        
        # Convert ObjectIds to strings
        for path in paths:
            path["_id"] = str(path["_id"])
            path["user_id"] = str(path["user_id"])
            if path.get("current_module_id"):
                path["current_module_id"] = str(path["current_module_id"])
        
        return paths
        
    except Exception as e:
        logger.error(f"Get user roadmaps error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get user roadmaps"
        )

@router.get("/path/{path_id}", response_model=LearningPathResponse)
async def get_learning_path(
    path_id: str,
    current_user_id: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get detailed information about a specific learning path."""
    
    try:
        path = await roadmap_generator.get_learning_path(path_id)
        if not path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Learning path not found"
            )
        
        # Check if user owns this path
        if str(path["user_id"]) != current_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this learning path"
            )
        
        # Convert ObjectIds to strings
        path["_id"] = str(path["_id"])
        path["user_id"] = str(path["user_id"])
        if path.get("current_module_id"):
            path["current_module_id"] = str(path["current_module_id"])
        
        return path
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get learning path error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get learning path"
        )

@router.post("/path/{path_id}/activate")
async def activate_learning_path(
    path_id: str,
    current_user_id: str = Depends(get_current_user)
) -> Dict[str, str]:
    """Activate a learning path as the user's current path."""
    
    try:
        success = await roadmap_generator.activate_learning_path(path_id, current_user_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to activate learning path"
            )
        
        logger.info(f"Learning path activated: {path_id} for user {current_user_id}")
        
        return {"message": "Learning path activated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Activate learning path error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to activate learning path"
        )

@router.get("/modules", response_model=PaginatedResponse[LearningModuleResponse])
async def get_learning_modules(
    category: Optional[str] = None,
    level: Optional[SkillLevel] = None,
    skip: int = 0,
    limit: int = 20,
    current_user_id: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get available learning modules with optional filtering."""
    
    try:
        # Build filter query
        filter_dict = {"is_active": True}
        if category:
            filter_dict["category"] = category
        if level:
            filter_dict["level"] = level.value
        
        # Get modules
        modules = await roadmap_generator.get_learning_modules(
            filter_dict=filter_dict,
            skip=skip,
            limit=limit
        )
        
        # Get total count
        total = await roadmap_generator.count_learning_modules(filter_dict)
        
        # Convert ObjectIds to strings
        for module in modules:
            module["_id"] = str(module["_id"])
        
        # Calculate pagination info
        pages = (total + limit - 1) // limit
        has_next = skip + limit < total
        has_prev = skip > 0
        
        return PaginatedResponse(
            items=modules,
            total=total,
            page=(skip // limit) + 1,
            per_page=limit,
            pages=pages,
            has_next=has_next,
            has_prev=has_prev
        )
        
    except Exception as e:
        logger.error(f"Get learning modules error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get learning modules"
        )

@router.get("/module/{module_id}", response_model=LearningModuleResponse)
async def get_learning_module(
    module_id: str,
    current_user_id: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """Get detailed information about a specific learning module."""
    
    try:
        module = await roadmap_generator.get_learning_module(module_id)
        if not module:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Learning module not found"
            )
        
        # Convert ObjectIds to strings
        module["_id"] = str(module["_id"])
        
        return module
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get learning module error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get learning module"
        )

# Admin endpoints for managing modules
@router.post("/modules", response_model=LearningModuleResponse)
async def create_learning_module(
    module_data: LearningModuleCreate,
    current_user_id: str = Depends(get_admin_user)
) -> Dict[str, Any]:
    """Create a new learning module (admin only)."""
    
    try:
        module = await roadmap_generator.create_learning_module(
            module_data.dict(),
            created_by=current_user_id
        )
        
        # Convert ObjectId to string
        module["_id"] = str(module["_id"])
        
        logger.info(f"Learning module created: {module['title']} by {current_user_id}")
        
        return module
        
    except Exception as e:
        logger.error(f"Create learning module error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create learning module"
        )

@router.put("/modules/{module_id}", response_model=LearningModuleResponse)
async def update_learning_module(
    module_id: str,
    module_data: LearningModuleCreate,
    current_user_id: str = Depends(get_admin_user)
) -> Dict[str, Any]:
    """Update a learning module (admin only)."""
    
    try:
        module = await roadmap_generator.update_learning_module(
            module_id,
            module_data.dict(exclude_unset=True)
        )
        
        if not module:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Learning module not found"
            )
        
        # Convert ObjectId to string
        module["_id"] = str(module["_id"])
        
        logger.info(f"Learning module updated: {module_id} by {current_user_id}")
        
        return module
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update learning module error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update learning module"
        )