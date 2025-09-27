# app/api/library.py
from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from typing import Optional, Dict, Any, List
import logging

from app.db.database import get_db
from app.db.models import Resource

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/resources")
def get_resources(
    category: Optional[str] = None,
    resource_type: Optional[str] = None,
    level: Optional[str] = None,
    is_free: Optional[bool] = None,
    featured: Optional[bool] = None,
    query: Optional[str] = None,
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db)
):
    """Get resources with filtering, pagination, and search"""
    try:
        # Base query
        db_query = db.query(Resource).filter(Resource.is_active == True)
        
        # Apply filters
        if category and category != "all":
            db_query = db_query.filter(Resource.category == category)
        if resource_type and resource_type != "all":
            db_query = db_query.filter(Resource.resource_type == resource_type)
        if level and level != "all":
            db_query = db_query.filter(Resource.level == level)
        if is_free is not None:
            db_query = db_query.filter(Resource.is_free == is_free)
        if featured:
            db_query = db_query.filter(Resource.is_featured == True)
        
        # Add text search if query provided
        if query:
            search_filter = or_(
                Resource.title.ilike(f"%{query}%"),
                Resource.description.ilike(f"%{query}%"),
                Resource.author.ilike(f"%{query}%"),
                Resource.provider.ilike(f"%{query}%")
            )
            db_query = db_query.filter(search_filter)
        
        # Get total count
        total = db_query.count()
        
        # Apply pagination and sorting
        resources = (
            db_query
            .order_by(Resource.is_featured.desc(), Resource.rating.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        
        # Convert to dictionaries
        items = [resource.to_dict() for resource in resources]
        
        # Calculate pagination info
        pages = (total + limit - 1) // limit if total > 0 else 1
        current_page = (skip // limit) + 1
        has_next = skip + limit < total
        has_prev = skip > 0
        
        return {
            "items": items,
            "total": total,
            "page": current_page,
            "per_page": limit,
            "pages": pages,
            "has_next": has_next,
            "has_prev": has_prev,
        }
        
    except Exception as e:
        logger.error(f"Get resources error: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get resources")

@router.get("/resources/search")
def search_resources(
    query: str = Query(..., min_length=1),
    category: Optional[str] = None,
    resource_type: Optional[str] = None,
    level: Optional[str] = None,
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db)
):
    """Search resources by text query"""
    return get_resources(
        category=category,
        resource_type=resource_type,
        level=level,
        query=query,
        skip=skip,
        limit=limit,
        db=db
    )

@router.get("/resources/featured")
def get_featured_resources(
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """Get featured resources"""
    try:
        resources = (
            db.query(Resource)
            .filter(Resource.is_featured == True, Resource.is_active == True)
            .order_by(Resource.rating.desc())
            .limit(limit)
            .all()
        )
        
        return [resource.to_dict() for resource in resources]
        
    except Exception as e:
        logger.error(f"Get featured resources error: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get featured resources")

@router.get("/resources/{resource_id}")
def get_resource(
    resource_id: str,
    db: Session = Depends(get_db)
):
    """Get single resource and increment view count"""
    try:
        resource = db.query(Resource).filter(Resource.id == resource_id).first()
        
        if not resource:
            raise HTTPException(status_code=404, detail="Resource not found")
        
        # Increment view count
        resource.view_count = (resource.view_count or 0) + 1
        db.commit()
        db.refresh(resource)
        
        return resource.to_dict()
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get resource error: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get resource")

@router.get("/categories")
def get_resource_categories(db: Session = Depends(get_db)):
    """Get available resource categories with counts"""
    try:
        # Get category statistics
        category_stats = (
            db.query(
                Resource.category,
                func.count(Resource.id).label('count'),
                func.sum(func.case([(Resource.is_free == True, 1)], else_=0)).label('free_count'),
                func.avg(Resource.rating).label('avg_rating')
            )
            .filter(Resource.is_active == True)
            .group_by(Resource.category)
            .all()
        )
        
        categories = []
        for stat in category_stats:
            categories.append({
                "_id": stat.category,
                "count": stat.count,
                "free_count": stat.free_count,
                "avg_rating": round(stat.avg_rating, 2) if stat.avg_rating else 0.0
            })
        
        # Get totals
        total_resources = db.query(Resource).filter(Resource.is_active == True).count()
        free_resources = db.query(Resource).filter(
            Resource.is_active == True, 
            Resource.is_free == True
        ).count()
        featured_resources = db.query(Resource).filter(
            Resource.is_active == True, 
            Resource.is_featured == True
        ).count()
        
        return {
            "categories": categories,
            "totals": {
                "total_resources": total_resources,
                "free_resources": free_resources,
                "featured_resources": featured_resources
            }
        }
        
    except Exception as e:
        logger.error(f"Get categories error: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get categories")