# app/main.py - Debug version with route inspection
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

import logging
import sys
import os
import secrets
from fastapi import FastAPI
from fastapi.responses import HTMLResponse


# Fix Windows encoding issues
if sys.platform.startswith('win'):
    os.environ['PYTHONIOENCODING'] = 'utf-8'

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="ML Learning Platform API",
    description="API for ML Learning Platform with adaptive testing and personalized learning paths",
    version="1.0.0"
)

# Add SessionMiddleware FIRST
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET_KEY", secrets.token_urlsafe(32)),
    max_age=14 * 24 * 60 * 60,  # 14 days
    same_site="lax",
    https_only=False
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for debugging
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database setup
@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    try:
        from app.db.database import create_tables, check_connection
        from app.db.seed_data import seed_database

        if not check_connection():
            logger.warning("Database connection failed, API will still work with errors")
        else:
            logger.info("Connected to database")
            create_tables()
            logger.info("Tables ensured")
            seed_database()
            logger.info("Database seeded")
    except Exception as e:
        logger.error(f"Database setup failed: {e}")

# Include auth router first to debug
try:
    logger.info("Attempting to load auth router...")
    from app.api.auth import router as auth_router
    app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
    logger.info("✅ Auth router loaded successfully")
    
    # Print all registered routes for debugging
    logger.info("Registered routes:")
    for route in app.routes:
        if hasattr(route, 'path') and hasattr(route, 'methods'):
            logger.info(f"  {route.methods} {route.path}")
    
except Exception as e:
    logger.error(f"❌ Failed to load auth router: {e}")
    import traceback
    logger.error(f"Full error: {traceback.format_exc()}")

# Load other routers with safe loading
def include_router_safely(router_module, prefix, tags, name):
    """Safely include router with error handling"""
    try:
        app.include_router(router_module, prefix=prefix, tags=tags)
        logger.info(f"✅ {name} router loaded successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to load {name} router: {e}")
        return False

# Load other routers
router_configs = [
    ("app.api.library", "/api/library", ["library"], "Library"),
    ("app.api.notebook", "/api/notebook", ["notebook"], "Notebook"),
    ("app.api.progress", "/api/progress", ["progress"], "Progress"),
    ("app.api.roadmap", "/api/roadmap", ["roadmap"], "Roadmap"),
]

for module_path, prefix, tags, name in router_configs:
    try:
        module = __import__(module_path, fromlist=['router'])
        router = getattr(module, 'router')
        include_router_safely(router, prefix, tags, name)
    except ImportError as e:
        logger.warning(f"⚠️  {name} router not available: {e}")
    except Exception as e:
        logger.error(f"❌ Error loading {name} router: {e}")

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "ML Learning Platform API is running!",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "auth_endpoints": [
            "/api/auth/login",
            "/api/auth/signup", 
            "/api/auth/github/login",
            "/api/auth/google/login",
            "/api/auth/linkedin/login"
        ]
    }

@app.get("/health")
async def health_check():
    """Enhanced health check"""
    return {"status": "healthy", "timestamp": "2024-01-01T00:00:00"}

@app.get("/debug/routes")
async def debug_routes():
    """Debug endpoint to show all registered routes"""
    routes = []
    for route in app.routes:
        if hasattr(route, 'path') and hasattr(route, 'methods'):
            routes.append({
                "path": route.path,
                "methods": list(route.methods),
                "name": getattr(route, 'name', 'Unknown')
            })
    return {"routes": routes}

if __name__ == "__main__":
    import uvicorn
    
    logger.info("🚀 Starting ML Learning Platform API...")
    logger.info("📚 API Documentation: http://127.0.0.1:8000/docs")
    logger.info("🔍 Route Debug: http://127.0.0.1:8000/debug/routes")
    logger.info("🔐 Auth endpoints should be available at:")
    logger.info("   - GitHub: http://127.0.0.1:8000/api/auth/github/login")
    logger.info("   - Google: http://127.0.0.1:8000/api/auth/google/login")
    logger.info("   - LinkedIn: http://127.0.0.1:8000/api/auth/linkedin/login")
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )