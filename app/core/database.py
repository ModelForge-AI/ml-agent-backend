from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

class MongoDB:
    client: AsyncIOMotorClient = None
    
mongodb = MongoDB()

async def connect_to_mongo():
    """Connect to MongoDB on startup"""
    try:
        mongodb.client = AsyncIOMotorClient(settings.MONGODB_URL)
        # Test connection
        await mongodb.client.admin.command('ping')
        logger.info(
            "Connected to MongoDB",
            extra={
                "mongodb_url": settings.MONGODB_URL,
                "database": settings.MONGODB_DB_NAME
            }
        )
    except Exception as e:
        logger.error(
            "Failed to connect to MongoDB",
            extra={"mongodb_url": settings.MONGODB_URL, "error": str(e)},
            exc_info=True
        )
        raise

async def close_mongo_connection():
    """Close MongoDB connection on shutdown"""
    if mongodb.client:
        mongodb.client.close()
        logger.info("Closed MongoDB connection")

def get_database():
    """Get database instance"""
    return mongodb.client[settings.MONGODB_DB_NAME]