from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class ProgressUpdate(BaseModel):
    module_id: str
    progress_percentage: float = Field(..., ge=0, le=100)
    time_spent: Optional[int] = None  # minutes
    notes: Optional[str] = None
    resources_viewed: Optional[List[str]] = None
    exercises_completed: Optional[List[str]] = None

class ProgressResponse(BaseModel):
    id: str = Field(alias="_id")
    user_id: str
    module_id: str
    status: str
    progress_percentage: float
    time_spent: int  # minutes
    last_accessed: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    quiz_scores: List[float]
    exercise_scores: List[float]
    overall_score: Optional[float]
    resources_viewed: List[str]
    exercises_completed: List[str]
    notes: Optional[str]
    bookmarks: List[str]
    rating: Optional[int]
    feedback: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True

class ModuleCompletion(BaseModel):
    module_id: str
    final_score: Optional[float] = Field(None, ge=0, le=100)
    rating: Optional[int] = Field(None, ge=1, le=5)
    feedback: Optional[str] = None
    time_spent: Optional[int] = None  # minutes

class StudySession(BaseModel):
    module_id: Optional[str] = None
    resource_id: Optional[str] = None
    duration: int = Field(..., gt=0)  # minutes
    activities: List[str] = []  # reading, video, exercise, quiz, etc.
    notes: Optional[str] = None

class StudySessionResponse(BaseModel):
    id: str = Field(alias="_id")
    user_id: str
    module_id: Optional[str]
    resource_id: Optional[str]
    duration: int
    activities: List[str]
    notes: Optional[str]
    created_at: datetime
    
    class Config:
        populate_by_name = True

class ProgressStats(BaseModel):
    total_modules: int
    completed_modules: int
    in_progress_modules: int
    total_study_time: int  # minutes
    average_session_duration: float  # minutes
    completion_rate: float  # percentage
    current_streak: int  # days
    longest_streak: int  # days
    weekly_goals_met: int
    monthly_progress: List[Dict[str, Any]]

class LearningGoal(BaseModel):
    title: str = Field(..., min_length=5, max_length=200)
    description: Optional[str] = None
    target_date: Optional[datetime] = None
    target_modules: List[str] = []
    target_study_time: Optional[int] = None  # hours per week
    priority: int = Field(default=3, ge=1, le=5)  # 1=low, 5=high

class LearningGoalResponse(BaseModel):
    id: str = Field(alias="_id")
    user_id: str
    title: str
    description: Optional[str]
    target_date: Optional[datetime]
    target_modules: List[str]
    target_study_time: Optional[int]
    priority: int
    progress: float = 0.0  # percentage
    is_completed: bool = False
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True
