# backend/app/schemas/analytics.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date

class UserAnalyticsResponse(BaseModel):
    user_id: str
    date: date
    login_count: int
    study_time: int
    modules_accessed: int
    resources_viewed: int
    exercises_completed: int
    code_executions: int
    quiz_score_avg: float
    test_score_avg: float
    completion_rate: float
    page_views: int
    session_duration: int
    bounce_rate: float

class SystemAnalyticsResponse(BaseModel):
    date: date
    total_users: int
    active_users: int
    new_users: int
    total_resources: int
    total_modules: int
    total_questions: int
    total_sessions: int
    avg_session_duration: float
    total_code_executions: int
    total_tests_taken: int
    avg_test_score: float
    completion_rate: float
    user_satisfaction: float

class AnalyticsQuery(BaseModel):
    start_date: date
    end_date: date
    user_id: Optional[str] = None
    metrics: Optional[List[str]] = None

class DashboardMetrics(BaseModel):
    active_users_today: int
    new_users_this_week: int
    total_study_hours_today: float
    average_test_score: float
    most_popular_resources: List[Dict[str, Any]]
    user_engagement_trend: List[Dict[str, Any]]
    completion_rates_by_level: Dict[str, float]


# backend/app/schemas/common.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Generic, TypeVar
from datetime import datetime

T = TypeVar('T')

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int = Field(..., ge=1)
    per_page: int = Field(..., ge=1, le=100)
    pages: int
    has_next: bool
    has_prev: bool

class SuccessResponse(BaseModel):
    success: bool = True
    message: str
    data: Optional[Dict[str, Any]] = None

class ErrorResponse(BaseModel):
    success: bool = False
    message: str
    error_code: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

class HealthCheck(BaseModel):
    status: str
    database: str
    version: str
    timestamp: datetime

class BulkOperation(BaseModel):
    operation: str  # create, update, delete
    items: List[Dict[str, Any]]

class BulkOperationResponse(BaseModel):
    total_items: int
    successful: int
    failed: int
    errors: List[Dict[str, Any]] = []

class FileUpload(BaseModel):
    file_name: str
    file_size: int
    content_type: str
    file_path: str

class SearchQuery(BaseModel):
    query: str = Field(..., min_length=1)
    filters: Optional[Dict[str, Any]] = None
    sort_by: Optional[str] = None
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=20, ge=1, le=100)

class RateLimit(BaseModel):
    requests_per_minute: int = 60
    requests_per_hour: int = 1000
    requests_per_day: int = 10000

class APIVersion(BaseModel):
    version: str
    release_date: datetime
    features: List[str]
    deprecated_features: List[str] = []
    breaking_changes: List[str] = []