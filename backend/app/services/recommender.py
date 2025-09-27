import asyncio
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime, timezone, timedelta

from app.db.crud import CRUDBase, user_crud, progress_crud
from app.db.models import SkillLevel, LearningModule
from app.core.config import settings

logger = logging.getLogger(__name__)

class RoadmapGenerator:
    """
    Generates personalized learning roadmaps based on user profile,
    skill level, and learning preferences.
    """
    
    def __init__(self):
        self.modules_crud = CRUDBase("learning_modules")
        self.paths_crud = CRUDBase("learning_paths")
        
    async def generate_roadmap(
        self,
        user_id: str,
        skill_level: SkillLevel,
        focus_areas: List[str],
        available_time_per_week: int,
        target_completion_weeks: Optional[int] = None,
        preferred_learning_style: Optional[str] = None,
        specific_goals: List[str] = None,
        current_progress: List[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Generate a comprehensive roadmap recommendation."""
        
        try:
            # Get relevant modules based on skill level and focus areas
            candidate_modules = await self._get_candidate_modules(
                skill_level=skill_level,
                focus_areas=focus_areas,
                current_progress=current_progress or []
            )
            
            # Order modules optimally
            ordered_modules = await self._order_modules(
                candidate_modules,
                skill_level,
                focus_areas
            )
            
            # Create main learning path
            main_path = await self._create_learning_path(
                user_id=user_id,
                title=f"Personalized {skill_level.value.title()} ML Path",
                modules=ordered_modules,
                target_skill_level=skill_level,
                focus_areas=focus_areas,
                available_time_per_week=available_time_per_week,
                target_completion_weeks=target_completion_weeks
            )
            
            # Generate alternative paths
            alternative_paths = await self._generate_alternative_paths(
                user_id=user_id,
                skill_level=skill_level,
                focus_areas=focus_areas,
                main_modules=ordered_modules
            )
            
            # Create timeline estimate
            timeline = self._calculate_timeline(
                ordered_modules,
                available_time_per_week,
                target_completion_weeks
            )
            
            # Assess difficulty
            difficulty_assessment = self._assess_difficulty(
                ordered_modules,
                skill_level
            )
            
            # Get resource recommendations
            resource_recommendations = await self._get_resource_recommendations(
                skill_level,
                focus_areas
            )
            
            return {
                "recommended_path": main_path,
                "alternative_paths": alternative_paths,
                "estimated_timeline": timeline,
                "difficulty_assessment": difficulty_assessment,
                "resource_recommendations": resource_recommendations
            }
            
        except Exception as e:
            logger.error(f"Generate roadmap error: {str(e)}")
            raise
    
    async def get_user_paths(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all learning paths for a user."""
        try:
            return await self.paths_crud.get_multiple(
                filter_dict={"user_id": user_id},
                sort_by=[("created_at", -1)]
            )
        except Exception as e:
            logger.error(f"Get user paths error: {str(e)}")
            return []
    
    async def get_learning_path(self, path_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed learning path information."""
        try:
            return await self.paths_crud.get_by_id(path_id)
        except Exception as e:
            logger.error(f"Get learning path error: {str(e)}")
            return None
    
    async def activate_learning_path(self, path_id: str, user_id: str) -> bool:
        """Activate a learning path for a user."""
        try:
            # Deactivate other paths
            await self.paths_crud.collection.update_many(
                {"user_id": user_id},
                {"$set": {"is_active": False}}
            )
            
            # Activate selected path
            result = await self.paths_crud.update(path_id, {"is_active": True})
            return result is not None
            
        except Exception as e:
            logger.error(f"Activate learning path error: {str(e)}")
            return False
    
    async def get_learning_modules(
        self, 
        filter_dict: Dict[str, Any] = None,
        skip: int = 0,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get learning modules with filtering."""
        try:
            return await self.modules_crud.get_multiple(
                filter_dict=filter_dict or {},
                skip=skip,
                limit=limit,
                sort_by=[("order_index", 1), ("created_at", 1)]
            )
        except Exception as e:
            logger.error(f"Get learning modules error: {str(e)}")
            return []
    
    async def count_learning_modules(self, filter_dict: Dict[str, Any] = None) -> int:
        """Count learning modules matching filter."""
        try:
            return await self.modules_crud.count(filter_dict or {})
        except Exception as e:
            logger.error(f"Count learning modules error: {str(e)}")
            return 0
    
    async def get_learning_module(self, module_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed learning module information."""
        try:
            return await self.modules_crud.get_by_id(module_id)
        except Exception as e:
            logger.error(f"Get learning module error: {str(e)}")
            return None
    
    async def create_learning_module(
        self, 
        module_data: Dict[str, Any],
        created_by: str
    ) -> Dict[str, Any]:
        """Create a new learning module."""
        try:
            module_data["created_by"] = created_by
            return await self.modules_crud.create(module_data)
        except Exception as e:
            logger.error(f"Create learning module error: {str(e)}")
            raise
    
    async def update_learning_module(
        self, 
        module_id: str, 
        update_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update a learning module."""
        try:
            return await self.modules_crud.update(module_id, update_data)
        except Exception as e:
            logger.error(f"Update learning module error: {str(e)}")
            return None
    
    # Private helper methods
    
    async def _get_candidate_modules(
        self,
        skill_level: SkillLevel,
        focus_areas: List[str],
        current_progress: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Get modules suitable for user's skill level and focus areas."""
        
        # Get completed module IDs
        completed_modules = {
            progress["module_id"] for progress in current_progress 
            if progress.get("status") == "completed"
        }
        
        # Build query for candidate modules
        query = {
            "is_active": True,
            "level": {"$in": [skill_level.value, "all"]}
        }
        
        if focus_areas:
            query["category"] = {"$in": focus_areas}
        
        # Get all matching modules
        all_modules = await self.modules_crud.get_multiple(
            filter_dict=query,
            limit=100  # Get more modules for selection
        )
        
        # Filter out completed modules
        candidate_modules = [
            module for module in all_modules
            if str(module["_id"]) not in completed_modules
        ]
        
        return candidate_modules
    
    async def _order_modules(
        self,
        modules: List[Dict[str, Any]],
        skill_level: SkillLevel,
        focus_areas: List[str]
    ) -> List[Dict[str, Any]]:
        """Order modules based on dependencies and learning progression."""
        
        if not modules:
            return []
        
        # Create dependency graph
        module_dict = {str(module["_id"]): module for module in modules}
        ordered = []
        visited = set()
        
        def can_add_module(module):
            """Check if module's prerequisites are satisfied."""
            prerequisites = module.get("prerequisites", [])
            return all(str(prereq) in visited for prereq in prerequisites)
        
        # Add modules level by level
        remaining_modules = list(modules)
        max_iterations = len(modules) * 2  # Prevent infinite loops
        iteration = 0
        
        while remaining_modules and iteration < max_iterations:
            iteration += 1
            added_in_iteration = False
            
            for module in remaining_modules[:]:  # Create copy to modify during iteration
                if can_add_module(module):
                    ordered.append(module)
                    visited.add(str(module["_id"]))
                    remaining_modules.remove(module)
                    added_in_iteration = True
            
            if not added_in_iteration:
                # Add remaining modules anyway (circular dependencies or missing prerequisites)
                ordered.extend(remaining_modules)
                break
        
        # Sort by order_index within each group
        ordered.sort(key=lambda x: (x.get("order_index", 0), x.get("difficulty_rating", 0)))
        
        return ordered
    
    async def _create_learning_path(
        self,
        user_id: str,
        title: str,
        modules: List[Dict[str, Any]],
        target_skill_level: SkillLevel,
        focus_areas: List[str],
        available_time_per_week: int,
        target_completion_weeks: Optional[int]
    ) -> Dict[str, Any]:
        """Create a learning path from ordered modules."""
        
        # Calculate estimated completion time
        total_hours = sum(module.get("estimated_duration", 8) for module in modules)
        estimated_weeks = max(1, total_hours // available_time_per_week)
        
        # Adjust if target completion is specified
        if target_completion_weeks:
            estimated_weeks = min(estimated_weeks, target_completion_weeks)
        
        # Create module sequence
        module_sequence = []
        for i, module in enumerate(modules):
            module_sequence.append({
                "module_id": str(module["_id"]),
                "order": i + 1,
                "status": "not_started",
                "estimated_start_week": i * (estimated_weeks // max(len(modules), 1)),
                "estimated_duration": module.get("estimated_duration", 8)
            })
        
        # Create learning path
        path_data = {
            "user_id": user_id,
            "title": title,
            "description": f"Personalized learning path for {target_skill_level.value} level ML",
            "target_skill_level": target_skill_level.value,
            "focus_areas": focus_areas,
            "modules": module_sequence,
            "estimated_completion": estimated_weeks * 7,  # Convert to days
            "target_completion_date": datetime.now(timezone.utc) + timedelta(weeks=estimated_weeks),
            "total_modules": len(modules),
            "is_active": True
        }
        
        return await self.paths_crud.create(path_data)
    
    async def _generate_alternative_paths(
        self,
        user_id: str,
        skill_level: SkillLevel,
        focus_areas: List[str],
        main_modules: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Generate alternative learning paths."""
        
        alternatives = []
        
        try:
            # Fast track path (fewer modules)
            if len(main_modules) > 3:
                fast_track_modules = main_modules[::2]  # Take every other module
                fast_track = await self._create_learning_path(
                    user_id=user_id,
                    title=f"Fast Track {skill_level.value.title()} ML Path",
                    modules=fast_track_modules,
                    target_skill_level=skill_level,
                    focus_areas=focus_areas,
                    available_time_per_week=20,  # Assume higher commitment
                    target_completion_weeks=None
                )
                alternatives.append(fast_track)
            
            # Comprehensive path (more modules if available)
            comprehensive_modules = await self._get_comprehensive_modules(
                skill_level, focus_areas
            )
            if len(comprehensive_modules) > len(main_modules):
                comprehensive = await self._create_learning_path(
                    user_id=user_id,
                    title=f"Comprehensive {skill_level.value.title()} ML Path",
                    modules=comprehensive_modules[:12],  # Limit to reasonable number
                    target_skill_level=skill_level,
                    focus_areas=focus_areas,
                    available_time_per_week=10,  # Assume lower commitment
                    target_completion_weeks=None
                )
                alternatives.append(comprehensive)
        
        except Exception as e:
            logger.error(f"Generate alternative paths error: {str(e)}")
        
        return alternatives
    
    async def _get_comprehensive_modules(
        self,
        skill_level: SkillLevel,
        focus_areas: List[str]
    ) -> List[Dict[str, Any]]:
        """Get comprehensive set of modules including related areas."""
        
        expanded_areas = list(focus_areas)
        
        # Add related areas based on focus
        if "machine-learning" in focus_areas:
            expanded_areas.extend(["data-science", "statistics"])
        if "deep-learning" in focus_areas:
            expanded_areas.extend(["machine-learning", "mathematics"])
        if "nlp" in focus_areas:
            expanded_areas.extend(["deep-learning", "linguistics"])
        
        query = {
            "is_active": True,
            "level": {"$in": [skill_level.value, "all"]},
            "category": {"$in": expanded_areas}
        }
        
        return await self.modules_crud.get_multiple(
            filter_dict=query,
            limit=20,
            sort_by=[("completion_rate", -1), ("average_rating", -1)]
        )
    
    def _calculate_timeline(
        self,
        modules: List[Dict[str, Any]],
        available_time_per_week: int,
        target_completion_weeks: Optional[int]
    ) -> Dict[str, Any]:
        """Calculate detailed timeline for learning path."""
        
        total_hours = sum(module.get("estimated_duration", 8) for module in modules)
        estimated_weeks = max(1, total_hours // max(available_time_per_week, 1))
        
        if target_completion_weeks:
            estimated_weeks = min(estimated_weeks, target_completion_weeks)
            required_hours_per_week = total_hours / target_completion_weeks
        else:
            required_hours_per_week = available_time_per_week
        
        # Create weekly breakdown
        weekly_breakdown = []
        current_week = 0
        hours_scheduled = 0
        
        for module in modules:
            module_hours = module.get("estimated_duration", 8)
            weeks_for_module = max(1, module_hours // max(available_time_per_week, 1))
            
            weekly_breakdown.append({
                "module": module.get("title", "Unknown Module"),
                "start_week": current_week + 1,
                "duration_weeks": weeks_for_module,
                "hours": module_hours
            })
            
            current_week += weeks_for_module
            hours_scheduled += module_hours
        
        return {
            "total_hours": total_hours,
            "estimated_weeks": estimated_weeks,
            "required_hours_per_week": required_hours_per_week,
            "intensity": self._calculate_intensity(required_hours_per_week),
            "weekly_breakdown": weekly_breakdown,
            "milestones": self._create_milestones(weekly_breakdown)
        }
    
    def _calculate_intensity(self, hours_per_week: float) -> str:
        """Calculate learning intensity level."""
        if hours_per_week <= 5:
            return "Light"
        elif hours_per_week <= 10:
            return "Moderate"
        elif hours_per_week <= 20:
            return "Intensive"
        else:
            return "Very Intensive"
    
    def _create_milestones(self, weekly_breakdown: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Create learning milestones."""
        milestones = []
        total_weeks = sum(item["duration_weeks"] for item in weekly_breakdown)
        
        # Create milestone every 25% of completion
        for percent in [25, 50, 75, 100]:
            milestone_week = int(total_weeks * percent / 100)
            completed_modules = sum(
                1 for item in weekly_breakdown 
                if item["start_week"] + item["duration_weeks"] <= milestone_week
            )
            
            milestones.append({
                "week": milestone_week,
                "completion_percentage": percent,
                "modules_completed": completed_modules,
                "description": f"{percent}% completion milestone"
            })
        
        return milestones
    
    def _assess_difficulty(
        self,
        modules: List[Dict[str, Any]],
        skill_level: SkillLevel
    ) -> Dict[str, Any]:
        """Assess overall difficulty of the learning path."""
        
        if not modules:
            return {"overall": "Unknown", "details": {}}
        
        avg_difficulty = sum(module.get("difficulty_rating", 0.5) for module in modules) / len(modules)
        
        # Adjust based on skill level
        if skill_level == SkillLevel.BEGINNER:
            adjusted_difficulty = avg_difficulty + 0.2
        elif skill_level == SkillLevel.ADVANCED:
            adjusted_difficulty = avg_difficulty - 0.2
        else:
            adjusted_difficulty = avg_difficulty
        
        if adjusted_difficulty < 0.3:
            overall = "Easy"
        elif adjusted_difficulty < 0.6:
            overall = "Moderate"
        elif adjusted_difficulty < 0.8:
            overall = "Challenging"
        else:
            overall = "Very Challenging"
        
        return {
            "overall": overall,
            "score": adjusted_difficulty,
            "details": {
                "average_module_difficulty": avg_difficulty,
                "skill_level_adjustment": adjusted_difficulty - avg_difficulty,
                "easiest_module": min(modules, key=lambda x: x.get("difficulty_rating", 0.5)).get("title"),
                "hardest_module": max(modules, key=lambda x: x.get("difficulty_rating", 0.5)).get("title")
            }
        }
    
    async def _get_resource_recommendations(
        self,
        skill_level: SkillLevel,
        focus_areas: List[str]
    ) -> List[str]:
        """Get resource recommendations for the learning path."""
        
        try:
            from app.db.crud import resource_crud
            
            # Get top resources for skill level and focus areas
            resources = await resource_crud.get_resources_by_category(
                category=focus_areas[0] if focus_areas else "fundamentals",
                level=skill_level,
                limit=5
            )
            
            return [str(resource["_id"]) for resource in resources]
            
        except Exception as e:
            logger.error(f"Get resource recommendations error: {str(e)}")
            return []
