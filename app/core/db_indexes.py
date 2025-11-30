"""
Database index creation for performance optimization
"""
from app.core.database import get_database
from app.core.logging import get_logger
from pymongo import IndexModel, ASCENDING, DESCENDING

logger = get_logger(__name__)


async def create_indexes():
    """Create database indexes for better query performance"""
    db = get_database()
    
    try:
        # Users collection indexes
        await db.users.create_indexes([
            IndexModel([("email", ASCENDING)], unique=True),
            IndexModel([("username", ASCENDING)], unique=True),
            IndexModel([("created_at", DESCENDING)]),
        ])
        logger.info("Created indexes for users collection")
        
        # Projects collection indexes
        await db.projects.create_indexes([
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel([("user_id", ASCENDING), ("status", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
        ])
        logger.info("Created indexes for projects collection")
        
        # Datasets collection indexes
        await db.datasets.create_indexes([
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel([("user_id", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
        ])
        logger.info("Created indexes for datasets collection")
        
        # Models collection indexes
        await db.models.create_indexes([
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel([("user_id", ASCENDING), ("project_id", ASCENDING)]),
            IndexModel([("project_id", ASCENDING)]),
            IndexModel([("status", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
        ])
        logger.info("Created indexes for models collection")
        
        logger.info("All database indexes created successfully")
        
    except Exception as e:
        logger.error(f"Failed to create indexes: {e}", exc_info=True)
        # Don't raise - indexes are optional for functionality

