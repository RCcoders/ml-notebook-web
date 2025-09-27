from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timezone, timedelta
import logging
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, text
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException

from app.schemas.user import UserCreate, UserCreateOAuth
from app.core.security import SecurityUtils
import uuid
import json

from app.db.database import get_db
from app.db.models import *
from app.db.models import SkillLevel, TestStatus, QuestionDifficulty, ResourceType
from app.schemas.user import UserCreate  # or wherever your UserCreate schema is defined

logger = logging.getLogger(__name__)

class CRUDBase:
    """Base CRUD class with common database operations."""
    
    def __init__(self, model):
        self.model = model
    
    def create(self, db: Session, obj_data: dict) -> Any:
        """Create a new record."""
        obj_data["created_at"] = datetime.now(timezone.utc)
        obj_data["updated_at"] = datetime.now(timezone.utc)
        
        db_obj = self.model(**obj_data)
        db.add(db_obj)
        try:
            db.commit()
            db.refresh(db_obj)
            return db_obj
        except IntegrityError:
            db.rollback()
            raise
    
    def get_by_id(self, db: Session, obj_id: Union[str, int]) -> Optional[Any]:
        """Get record by ID."""
        return db.query(self.model).filter(self.model.id == obj_id).first()
    
    def get_multiple(
        self, 
        db: Session,
        skip: int = 0, 
        limit: int = 100, 
        filters: Optional[Dict] = None,
        order_by: Optional[List] = None
    ) -> List[Any]:
        """Get multiple records with pagination and filtering."""
        query = db.query(self.model)
        
        # Apply filters
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    if isinstance(value, list):
                        query = query.filter(getattr(self.model, key).in_(value))
                    else:
                        query = query.filter(getattr(self.model, key) == value)
        
        # Apply ordering
        if order_by:
            for order_field in order_by:
                if isinstance(order_field, tuple):
                    field, direction = order_field
                    if hasattr(self.model, field):
                        if direction == 'desc':
                            query = query.order_by(getattr(self.model, field).desc())
                        else:
                            query = query.order_by(getattr(self.model, field))
                else:
                    if hasattr(self.model, order_field):
                        query = query.order_by(getattr(self.model, order_field))
        
        return query.offset(skip).limit(limit).all()
    
    def update(
        self, 
        db: Session,
        obj_id: Union[str, int], 
        update_data: Dict[str, Any]
    ) -> Optional[Any]:
        """Update record by ID."""
        db_obj = self.get_by_id(db, obj_id)
        if not db_obj:
            return None
        
        update_data["updated_at"] = datetime.now(timezone.utc)
        
        for key, value in update_data.items():
            if hasattr(db_obj, key):
                setattr(db_obj, key, value)
        
        try:
            db.commit()
            db.refresh(db_obj)
            return db_obj
        except IntegrityError:
            db.rollback()
            raise
    
    def delete(self, db: Session, obj_id: Union[str, int]) -> bool:
        """Delete record by ID."""
        db_obj = self.get_by_id(db, obj_id)
        if not db_obj:
            return False
        
        db.delete(db_obj)
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False
    
    def count(self, db: Session, filters: Optional[Dict] = None) -> int:
        """Count records matching filter."""
        query = db.query(self.model)
        
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    query = query.filter(getattr(self.model, key) == value)
        
        return query.count()
    
    def exists(self, db: Session, filters: Dict) -> bool:
        """Check if record exists."""
        query = db.query(self.model)
        
        for key, value in filters.items():
            if hasattr(self.model, key):
                query = query.filter(getattr(self.model, key) == value)
        
        return query.first() is not None

class UserCRUD(CRUDBase):
    """CRUD operations for User model."""

    def __init__(self):
        super().__init__(User)

    def get_by_email(self, db: Session, email: str) -> Optional[User]:
        return db.query(User).filter(User.email == email).first()

    def get_by_username(self, db: Session, username: str) -> Optional[User]:
        return db.query(User).filter(User.username == username).first()

    def _normalize_interests(self, interests):
        """Ensure interests is always a valid list before storing in DB."""
        if not interests:
            return []
        if isinstance(interests, str):
            try:
                return json.loads(interests)
            except json.JSONDecodeError:
                return []
        if isinstance(interests, list):
            return interests
        return []

    def create_user(self, db: Session, user_data: UserCreate) -> User:
        """Create a new user with password authentication."""
        if self.get_by_email(db, user_data.email):
            raise HTTPException(status_code=400, detail="Email already registered")

        hashed_password = SecurityUtils.get_password_hash(user_data.password)

        db_user = User(
            id=str(uuid.uuid4()),
            email=user_data.email,
            username=user_data.username,
            full_name=user_data.full_name,
            hashed_password=hashed_password,
            interests=self._normalize_interests(user_data.interests),
            role=UserRole.USER.value,
            is_active=True,
            is_verified=False
        )

        try:
            db.add(db_user)
            db.commit()  # ✅ commit instead of just flush
            db.refresh(db_user)
            return db_user
        except IntegrityError:
            db.rollback()
            raise

    def create_oauth_user(self, db: Session, user_data: UserCreateOAuth) -> User:
        """Create a user via OAuth (GitHub/Google/LinkedIn)."""
        db_user = User(
            id=str(uuid.uuid4()),
            email=user_data.email,
            username=user_data.username,
            full_name=user_data.full_name,
            hashed_password="",  # no password for OAuth
            interests=self._normalize_interests(user_data.interests),
            role=UserRole.USER.value,
            is_active=True,
            is_verified=True,
            oauth_provider=user_data.oauth_provider,
            oauth_id=user_data.oauth_id,
        )

        try:
            db.add(db_user)
            db.commit()
            db.refresh(db_user)
            return db_user
        except IntegrityError:
            db.rollback()
            raise
 
    def update_last_login(self, db: Session, user_id: str) -> None:
        user = self.get_by_id(db, user_id)
        if user:
            user.last_login = datetime.now(timezone.utc)
            db.commit()

    def update_skill_level(
        self,
        db: Session,
        user_id: Union[str, int],
        skill_level: SkillLevel
    ) -> bool:
        """Update user's skill level."""
        user = self.get_by_id(db, user_id)
        if not user:
            return False

        user.skill_level = skill_level
        user.updated_at = datetime.now(timezone.utc)

        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False

    def get_user_stats(self, db: Session, user_id: Union[str, int]) -> Dict[str, Any]:
        """Get user statistics."""
        user = self.get_by_id(db, user_id)
        if not user:
            return {}

        return {
            "total_study_time": getattr(user, "total_study_time", 0),
            "modules_completed": getattr(user, "modules_completed", 0),
            "tests_taken": getattr(user, "tests_taken", 0),
            "current_streak": getattr(user, "current_streak", 0),
            "longest_streak": getattr(user, "longest_streak", 0)
        }
class TestSessionCRUD(CRUDBase):
    """CRUD operations for TestSession model."""
    
    def __init__(self):
        super().__init__(TestSession)
    
    def get_active_session(self, db: Session, user_id: Union[str, int]) -> Optional[TestSession]:
        """Get user's active test session."""
        return db.query(TestSession).filter(
            and_(
                TestSession.user_id == user_id,
                TestSession.status.in_([TestStatus.NOT_STARTED, TestStatus.IN_PROGRESS])
            )
        ).first()
    
    def start_session(self, db: Session, user_id: Union[str, int]) -> TestSession:
        """Start a new test session."""
        # Check if user already has an active session
        active_session = self.get_active_session(db, user_id)
        if active_session:
            raise ValueError("User already has an active test session")
        
        session_data = {
            "user_id": user_id,
            "status": TestStatus.NOT_STARTED,
            "started_at": datetime.now(timezone.utc),
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=2)  # 2-hour expiry
        }
        
        return self.create(db, session_data)
    
    def update_session_progress(
        self,
        db: Session,
        session_id: Union[str, int],
        question_id: Union[str, int],
        answer: Dict[str, Any],
        time_taken: int
    ) -> bool:
        """Update session with new answer."""
        session = self.get_by_id(db, session_id)
        if not session:
            return False
        
        # You might need to create a separate TestAnswer model for this
        # or store answers as JSON in the TestSession model
        
        session.status = TestStatus.IN_PROGRESS
        session.current_question_index = (session.current_question_index or 0) + 1
        session.total_time = (session.total_time or 0) + time_taken
        session.updated_at = datetime.now(timezone.utc)
        
        # If you have a separate answers relationship/table:
        # answer_record = TestAnswer(
        #     session_id=session_id,
        #     question_id=question_id,
        #     answer=answer,
        #     time_taken=time_taken,
        #     answered_at=datetime.now(timezone.utc)
        # )
        # db.add(answer_record)
        
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False
    
    def complete_session(
        self,
        db: Session,
        session_id: Union[str, int],
        final_score: float,
        recommended_level: SkillLevel
    ) -> bool:
        """Complete a test session."""
        session = self.get_by_id(db, session_id)
        if not session:
            return False
        
        session.status = TestStatus.COMPLETED
        session.completed_at = datetime.now(timezone.utc)
        session.final_score = final_score
        session.recommended_level = recommended_level
        session.updated_at = datetime.now(timezone.utc)
        
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False


class QuestionCRUD(CRUDBase):
    """CRUD operations for Question model."""
    
    def __init__(self):
        super().__init__(Question)
    
    def get_questions_by_difficulty(
        self, 
        db: Session,
        difficulty: QuestionDifficulty, 
        topic: Optional[str] = None,
        limit: int = 10
    ) -> List[Question]:
        """Get questions by difficulty and optional topic."""
        query = db.query(Question).filter(
            and_(
                Question.difficulty == difficulty,
                Question.is_active == True
            )
        )
        
        if topic:
            query = query.filter(Question.topic == topic)
        
        return query.limit(limit).all()
    
    def get_adaptive_question(
        self,
        db: Session,
        difficulty_range: tuple,
        excluded_ids: List[int] = None,
        topic: Optional[str] = None
    ) -> Optional[Question]:
        """Get question for adaptive testing."""
        query = db.query(Question).filter(
            and_(
                Question.is_active == True,
                Question.difficulty_rating >= difficulty_range[0],
                Question.difficulty_rating <= difficulty_range[1]
            )
        )
        
        if excluded_ids:
            query = query.filter(~Question.id.in_(excluded_ids))
        
        if topic:
            query = query.filter(Question.topic == topic)
        
        # Get random question using PostgreSQL's RANDOM()
        return query.order_by(func.random()).first()
    
    def update_question_stats(
        self,
        db: Session,
        question_id: Union[str, int],
        was_correct: bool,
        time_taken: int
    ) -> bool:
        """Update question statistics."""
        question = self.get_by_id(db, question_id)
        if not question:
            return False
        
        # Update statistics
        question.times_asked = (question.times_asked or 0) + 1
        if was_correct:
            question.correct_answers = (question.correct_answers or 0) + 1
        
        # Update average time (simple moving average)
        current_avg = question.average_time or 0
        times_asked = question.times_asked
        question.average_time = ((current_avg * (times_asked - 1)) + time_taken) / times_asked
        question.updated_at = datetime.now(timezone.utc)
        
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False


class ProgressCRUD(CRUDBase):
    """CRUD operations for UserProgress model."""
    
    def __init__(self):
        super().__init__(UserProgress)
    
    def get_user_progress(
        self, 
        db: Session,
        user_id: Union[str, int]
    ) -> List[UserProgress]:
        """Get all progress records for a user."""
        return db.query(UserProgress).filter(UserProgress.user_id == user_id).all()
    
    def get_module_progress(
        self,
        db: Session,
        user_id: Union[str, int],
        module_id: Union[str, int]
    ) -> Optional[UserProgress]:
        """Get progress for specific user and module."""
        return db.query(UserProgress).filter(
            and_(
                UserProgress.user_id == user_id,
                UserProgress.module_id == module_id
            )
        ).first()
    
    def update_progress(
        self,
        db: Session,
        user_id: Union[str, int],
        module_id: Union[str, int],
        progress_data: Dict[str, Any]
    ) -> UserProgress:
        """Update or create progress record."""
        existing_progress = self.get_module_progress(db, user_id, module_id)
        
        if existing_progress:
            # Update existing progress
            progress_data["last_accessed"] = datetime.now(timezone.utc)
            progress_data["updated_at"] = datetime.now(timezone.utc)
            
            for key, value in progress_data.items():
                if hasattr(existing_progress, key):
                    setattr(existing_progress, key, value)
            
            try:
                db.commit()
                db.refresh(existing_progress)
                return existing_progress
            except IntegrityError:
                db.rollback()
                raise
        else:
            # Create new progress record
            progress_data.update({
                "user_id": user_id,
                "module_id": module_id,
                "started_at": datetime.now(timezone.utc),
                "last_accessed": datetime.now(timezone.utc)
            })
            return self.create(db, progress_data)
    
    def mark_module_complete(
        self,
        db: Session,
        user_id: Union[str, int],
        module_id: Union[str, int],
        final_score: Optional[float] = None
    ) -> bool:
        """Mark a module as completed."""
        progress = self.get_module_progress(db, user_id, module_id)
        if not progress:
            return False
        
        progress.status = "completed"
        progress.progress_percentage = 100.0
        progress.completed_at = datetime.now(timezone.utc)
        progress.last_accessed = datetime.now(timezone.utc)
        progress.updated_at = datetime.now(timezone.utc)
        
        if final_score is not None:
            progress.overall_score = final_score
        
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False


class ResourceCRUD(CRUDBase):
    """CRUD operations for Resource model."""
    
    def __init__(self):
        super().__init__(Resource)
    
    def get_resources_by_category(
        self,
        db: Session,
        category: str,
        level: Optional[SkillLevel] = None,
        resource_type: Optional[ResourceType] = None,
        skip: int = 0,
        limit: int = 20
    ) -> List[Resource]:
        """Get resources by category with optional filters."""
        query = db.query(Resource).filter(
            and_(
                Resource.category == category,
                Resource.is_active == True
            )
        )
        
        if level:
            query = query.filter(Resource.level == level)
        if resource_type:
            query = query.filter(Resource.resource_type == resource_type)
        
        return query.order_by(
            Resource.is_featured.desc(),
            Resource.rating.desc()
        ).offset(skip).limit(limit).all()
    
    def search_resources(
        self,
        db: Session,
        search_term: str,
        filters: Optional[Dict] = None,
        skip: int = 0,
        limit: int = 20
    ) -> List[Resource]:
        """Search resources by text."""
        # Using PostgreSQL full-text search or simple LIKE search
        query = db.query(Resource).filter(
            and_(
                Resource.is_active == True,
                or_(
                    Resource.title.ilike(f"%{search_term}%"),
                    Resource.description.ilike(f"%{search_term}%"),
                    Resource.tags.ilike(f"%{search_term}%")
                )
            )
        )
        
        if filters:
            for key, value in filters.items():
                if hasattr(Resource, key):
                    query = query.filter(getattr(Resource, key) == value)
        
        # Order by relevance (you might want to implement proper ranking)
        return query.order_by(Resource.rating.desc()).offset(skip).limit(limit).all()
    
    def get_featured_resources(self, db: Session, limit: int = 10) -> List[Resource]:
        """Get featured resources."""
        return db.query(Resource).filter(
            and_(
                Resource.is_featured == True,
                Resource.is_active == True
            )
        ).order_by(Resource.rating.desc()).limit(limit).all()
    
    def update_resource_stats(
        self,
        db: Session,
        resource_id: Union[str, int],
        interaction_type: str
    ) -> bool:
        """Update resource statistics based on interaction."""
        resource = self.get_by_id(db, resource_id)
        if not resource:
            return False
        
        # Update the appropriate counter based on interaction type
        current_count = getattr(resource, f"{interaction_type}_count", 0) or 0
        setattr(resource, f"{interaction_type}_count", current_count + 1)
        resource.updated_at = datetime.now(timezone.utc)
        
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False


# Initialize CRUD instances
user_crud = UserCRUD()
test_session_crud = TestSessionCRUD()
question_crud = QuestionCRUD()
progress_crud = ProgressCRUD()
resource_crud = ResourceCRUD()