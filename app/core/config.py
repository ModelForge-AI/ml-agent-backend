try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings
from typing import List
import os

class Settings(BaseSettings):
    # App
    APP_NAME: str = "ML Agent Platform"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    
    # API
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS - Read as string, will be parsed to list
    ALLOWED_ORIGINS_STR: str = "http://localhost:3000,http://localhost:5173"
    
    # Database
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "ml_agent_db"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Storage
    STORAGE_PROVIDER: str = "local"  # local, aws, digitalocean
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE: int = 100 * 1024 * 1024  # 100MB
    
    # DigitalOcean Spaces
    DO_SPACES_KEY: str = ""
    DO_SPACES_SECRET: str = ""
    DO_SPACES_REGION: str = "nyc3"
    DO_SPACES_BUCKET: str = "ml-agent-storage"
    
    # LLM Provider Settings
    LLM_PROVIDER: str = "groq"  # groq, openai, or rule_based
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.1-8b-instant"  # Fast and free
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-3.5-turbo"
    
    # ML Settings
    SUPPORTED_MODELS: List[str] = [
        "random_forest",
        "logistic_regression",
        "decision_tree",
        "xgboost",
        "gradient_boosting"
    ]
    DEFAULT_TEST_SIZE: float = 0.2
    DEFAULT_RANDOM_STATE: int = 42
    
    # Sentry
    SENTRY_DSN: str = os.getenv("SENTRY_DSN", "")
    
    # OAuth Settings
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    GITHUB_CLIENT_ID: str = os.getenv("GITHUB_CLIENT_ID", "")
    GITHUB_CLIENT_SECRET: str = os.getenv("GITHUB_CLIENT_SECRET", "")
    
    # OAuth Redirect URLs (set in OAuth provider settings)
    OAUTH_REDIRECT_BASE_URL: str = os.getenv("OAUTH_REDIRECT_BASE_URL", "http://localhost:5173")
    BACKEND_BASE_URL: str = os.getenv("BACKEND_BASE_URL", "http://localhost:8000")
    
    @property
    def ALLOWED_ORIGINS(self) -> List[str]:
        """Parse comma-separated origins string to list"""
        # Get from environment or use default
        env_value = os.getenv('ALLOWED_ORIGINS', self.ALLOWED_ORIGINS_STR)
        if not env_value or not env_value.strip():
            return ["http://localhost:3000", "http://localhost:5173"]
        # Split by comma and strip whitespace
        origins = [origin.strip() for origin in env_value.split(',') if origin.strip()]
        return origins if origins else ["http://localhost:3000", "http://localhost:5173"]
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        # Allow reading ALLOWED_ORIGINS from env even though we use ALLOWED_ORIGINS_STR
        extra = "ignore"

settings = Settings()

# Create upload directory if doesn't exist
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
