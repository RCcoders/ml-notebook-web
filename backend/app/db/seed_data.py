# app/db/seed_data.py
from sqlalchemy.orm import Session
from sqlalchemy import inspect
from app.db.database import SessionLocal, engine
from app.db.models import Resource
import logging
import json
import time

logger = logging.getLogger(__name__)

def seed_database(retries: int = 5, delay: int = 3):
    """Seed database with sample learning resources"""
    db = SessionLocal()
    try:
        # Use model's __tablename__ instead of hardcoding
        table_name = Resource.__tablename__
        
        # Ensure table exists (retry if not ready yet)
        attempt = 0
        while attempt < retries:
            # Create a new inspector instance to avoid stale state
            inspector = inspect(engine)
            if table_name in inspector.get_table_names(schema="ml_platform"):
                break
            logger.warning(f"Table '{table_name}' not found, retrying in {delay}s...")
            time.sleep(delay)
            attempt += 1

        if table_name not in inspector.get_table_names(schema="ml_platform"):
            logger.error(f"❌ Table '{table_name}' does not exist after {retries} retries. Skipping seed.")
            return

        # Check if resources already exist
        try:
            count = db.query(Resource).count()
            if count > 0:
                logger.info(f"ℹ️ Database already has {count} resources, skipping seeding")
                return
        except Exception as e:
            logger.error(f"Failed to check resource count: {e}")
            return

        # Sample resources data (unchanged, included for reference)
        resources_data = [
            {
                "title": "Machine Learning Specialization by Andrew Ng",
                "description": "Complete machine learning course covering supervised learning, unsupervised learning, and best practices. Perfect for beginners starting their ML journey.",
                "resource_type": "course",
                "category": "fundamentals",
                "level": "beginner",
                "url": "https://www.coursera.org/specializations/machine-learning-introduction",
                "author": "Andrew Ng",
              
              
              
                "provider": "Coursera",
                "is_free": False,
                "is_featured": True,
                "rating": 4.9,
                "view_count": 125000,
                "duration": "3 months",
                "tags": ["supervised-learning", "unsupervised-learning", "neural-networks", "python"]
            },
        ]

        # Create Resource objects and add to database
        resources = []
        for resource_data in resources_data:
            if isinstance(resource_data.get("tags"), list):
                resource_data["tags"] = json.dumps(resource_data["tags"])
            resource = Resource(**resource_data)
            resources.append(resource)

        db.add_all(resources)
        db.commit()
        
        logger.info(f"✅ Successfully seeded database with {len(resources)} resources")

    except Exception as e:
        logger.error(f"❌ Failed to seed database: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()