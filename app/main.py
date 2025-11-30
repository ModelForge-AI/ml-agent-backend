from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.asyncio import AsyncioIntegration
from sentry_sdk.integrations.logging import LoggingIntegration

from app.core.config import settings
from app.core.database import connect_to_mongo, close_mongo_connection
from app.core.logging import setup_logging, get_logger
from app.core.db_indexes import create_indexes
from app.api.endpoints import health, projects, datasets, models, ai_conversation, sample_datasets, auth, oauth_debug

# Initialize structured logging
logger = setup_logging(
    log_level="DEBUG" if settings.DEBUG else "INFO",
    use_json=not settings.DEBUG  # Use JSON in production, readable format in dev
)

# Initialize Sentry error tracking
# Only initialize if DSN is provided and not empty
sentry_dsn = settings.SENTRY_DSN.strip() if settings.SENTRY_DSN else ""
if sentry_dsn and sentry_dsn.startswith("http"):
    try:
        sentry_sdk.init(
            dsn=sentry_dsn,
            # Add data like request headers and IP for users
            # See https://docs.sentry.io/platforms/python/data-management/data-collected/ for more info
            send_default_pii=True,
            integrations=[
                FastApiIntegration(transaction_style="endpoint"),
                AsyncioIntegration(),
                LoggingIntegration(level=logging.INFO, event_level=logging.ERROR),
            ],
            # Set traces_sample_rate to capture transactions for tracing
            # 100% in development, 10% in production for performance
            traces_sample_rate=1.0 if settings.DEBUG else 0.1,
            # Set profiles_sample_rate to profile sessions
            # 100% in development, 10% in production
            profiles_sample_rate=1.0 if settings.DEBUG else 0.1,
            environment=settings.ENVIRONMENT,
            debug=settings.DEBUG,
        )
        logger.info("Sentry error tracking initialized", extra={"environment": settings.ENVIRONMENT})
    except Exception as e:
        logger.warning(f"Failed to initialize Sentry: {e}. Continuing without error tracking.")
else:
    logger.info("Sentry DSN not configured, error tracking disabled")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    logger.info("Starting ML Agent Platform", extra={
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT
    })
    await connect_to_mongo()
    # Create database indexes
    await create_indexes()
    yield
    # Shutdown
    logger.info("Shutting down ML Agent Platform")
    await close_mongo_connection()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="AI-powered ML Agent Platform for automated machine learning",
    lifespan=lifespan
)

# CORS middleware - Important: CORS must come before WebSocket routes
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],  # Expose headers for WebSocket upgrades
)

# Include routers
app.include_router(health.router, prefix=settings.API_V1_PREFIX, tags=["Health"])
app.include_router(auth.router, prefix=f"{settings.API_V1_PREFIX}/auth", tags=["Authentication"])
app.include_router(oauth_debug.router, prefix=settings.API_V1_PREFIX, tags=["OAuth Debug"])
app.include_router(projects.router, prefix=f"{settings.API_V1_PREFIX}/projects", tags=["Projects"])
app.include_router(datasets.router, prefix=f"{settings.API_V1_PREFIX}/datasets", tags=["Datasets"])
app.include_router(sample_datasets.router, prefix=f"{settings.API_V1_PREFIX}/datasets/samples", tags=["Sample Datasets"])
app.include_router(models.router, prefix=f"{settings.API_V1_PREFIX}/models", tags=["Models"])
app.include_router(ai_conversation.router, prefix=f"{settings.API_V1_PREFIX}/ai", tags=["AI Conversation"])

# WebSocket routes - Add WebSocket routes directly to app (not via routers for better compatibility)
from app.api.endpoints.training_ws import websocket_train_model
from app.api.endpoints.ai_conversation import websocket_conversation

logger = get_logger(__name__)

try:
    app.add_api_websocket_route(
        path=f"{settings.API_V1_PREFIX}/training/train/{{project_id}}",
        endpoint=websocket_train_model,
        name="websocket_train_model"
    )
    logger.info("WebSocket route registered: /training/train/{project_id}")
except Exception as e:
    logger.error(f"Failed to register training WebSocket route: {e}")

try:
    app.add_api_websocket_route(
        path=f"{settings.API_V1_PREFIX}/ai/conversation/ws/{{session_id}}",
        endpoint=websocket_conversation,
        name="websocket_conversation"
    )
    logger.info(f"WebSocket route registered: {settings.API_V1_PREFIX}/ai/conversation/ws/{{session_id}}")
except Exception as e:
    logger.error(f"Failed to register conversation WebSocket route: {e}", exc_info=True)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to ML Agent Platform API",
        "version": settings.VERSION,
        "docs": "/docs",
        "health": f"{settings.API_V1_PREFIX}/health"
    }
