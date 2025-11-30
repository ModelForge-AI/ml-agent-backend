"""
User model for authentication
"""
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional
from datetime import datetime
from bson import ObjectId


# Simple approach: Just use str for ID fields in Pydantic models
# ObjectId conversion happens in the service layer
PyObjectId = str  # Alias for clarity, but we'll use str in models


class UserModel(BaseModel):
    """User model for MongoDB"""
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True
        # Pydantic v2 handles ObjectId and datetime serialization automatically
    )
    
    id: Optional[str] = Field(default=None, alias="_id")
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    hashed_password: Optional[str] = ""  # Empty for OAuth users
    full_name: Optional[str] = None
    is_active: bool = True
    is_superuser: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None
    oauth_providers: Optional[dict] = {}  # {"google": {"provider_id": "...", "connected_at": "..."}, "github": {...}}
    avatar_url: Optional[str] = None


class UserCreate(BaseModel):
    """Schema for user registration"""
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    """Schema for user login"""
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """Schema for user response (without password)"""
    model_config = ConfigDict(
        # Pydantic v2 handles datetime serialization automatically
    )
    
    id: str
    email: str
    username: str
    full_name: Optional[str] = None
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None
    oauth_providers: Optional[dict] = {}
    avatar_url: Optional[str] = None

