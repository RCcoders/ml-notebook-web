# app/db/database.py
from sqlalchemy import create_engine, MetaData
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy import inspect
import os
import logging
from sqlalchemy import text
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# Database URL - uses SQLite by default for easy setup
DATABASE_URL = os.getenv("DATABASE_URL")

# Create engine

engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    echo=True  # optional: logs SQL queries for debugging
)


# Create SessionLocal class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create Base class
Base = declarative_base()

def get_database():
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
get_db = get_database

def create_tables():
    """Create all tables if they don't exist"""
    try:
        inspector = inspect(engine)
        if 'resources' not in inspector.get_table_names():
            Base.metadata.create_all(bind=engine)
            logger.info("Database tables created successfully")
        else:
            logger.info("Database tables already exist, skipping creation")
        # Ensure schema is refreshed
        engine.dispose()
    except Exception as e:
        logger.error(f"Failed to create tables: {e}")
        raise

def check_connection():
    """Check if database connection works"""
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        logger.info("Database connection successful")
        return True
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return False