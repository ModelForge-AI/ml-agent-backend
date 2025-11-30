from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from bson import ObjectId

# Simple approach: Use str for ID fields (Pydantic v2 compatible)
PyObjectId = str

class ProjectModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True
        # Pydantic v2 handles ObjectId and datetime serialization automatically
    )
    
    id: Optional[str] = Field(default=None, alias="_id")
    name: str
    description: Optional[str] = None
    prompt: str
    task_type: str  # classification, regression
    model_type: str  # random_forest, xgboost, etc.
    status: str = "created"  # created, processing, completed, failed
    dataset_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = {}