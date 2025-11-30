from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any, List
from datetime import datetime

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    prompt: str = Field(..., min_length=10)

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class ProjectResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        ser_json_by_alias=False  # Use field name 'id' in JSON, not alias '_id'
    )
    
    id: str = Field(..., alias="_id")
    name: str
    description: Optional[str]
    prompt: str
    task_type: str
    model_type: str
    status: str
    dataset_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any]

class ProjectList(BaseModel):
    projects: List[ProjectResponse]
    total: int
    page: int
    page_size: int