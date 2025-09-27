from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.db.models import SkillLevel

class LearningModuleBase(BaseModel):
    title: str = Field(..., min_length=5, max_length=200)
    description: str = Field(..., min_length=20)
    category: str
    level: SkillLevel

class LearningModuleCreate(LearningModuleBase):
    topics: List[str] = []
    learning_objectives: List[str] = []
    prerequisites: List[str] = []
    resources: List[str] = []
    exercises: List[str] = []
    estimated_duration: int = 0  # hours
    order_index: int = 0

class LearningModuleResponse(LearningModuleBase):
    id: str = Field(alias="_id")
    topics: List[str]
    learning_objectives: List[str]
    prerequisites: List[str]
    resources: List[str]
    exercises: List[str]
    estimated_duration: int
    difficulty_rating: float = 0.0
    completion_rate: float = 0.0
    average_rating: float = 0.0
    total_enrollments: int = 0
    order_index: int
    is_active: bool
    created_at: datetime
    
    class Config:
        populate_by_name = True

class LearningPathCreate(BaseModel):
    title: str = Field(..., min_length=5, max_length=200)
    description: Optional[str] = None
    target_skill_level: SkillLevel
    focus_areas: List[str] = []
    target_completion_date: Optional[datetime] = None

class LearningPathResponse(BaseModel):
    id: str = Field(alias="_id")
    user_id: str
    title: str
    description: Optional[str] = None
    target_skill_level: SkillLevel
    focus_areas: List[str]
    modules: List[Dict[str, Any]]
    estimated_completion: int  # days
    target_completion_date: Optional[datetime]
    current_module_id: Optional[str]
    completed_modules: int
    total_modules: int
    overall_progress: float
    actual_time_spent: int  # hours
    efficiency_score: float
    is_active: bool
    created_at: datetime
    
    class Config:
        populate_by_name = True

class RoadmapGenerate(BaseModel):
    skill_level: SkillLevel
    focus_areas: List[str] = []
    available_time_per_week: int = Field(default=10, ge=1, le=40)  # hours
    target_completion_weeks: Optional[int] = Field(None, ge=1, le=104)
    preferred_learning_style: Optional[str] = None  # visual, auditory, kinesthetic, reading
    specific_goals: List[str] = []

class RoadmapRecommendation(BaseModel):
    recommended_path: LearningPathResponse
    alternative_paths: List[LearningPathResponse] = []
    estimated_timeline: Dict[str, Any]
    difficulty_assessment: Dict[str, Any]
    resource_recommendations: List[str]

