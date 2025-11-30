from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, List
from datetime import datetime

class DatasetCreate(BaseModel):
    name: str
    source: str  # "upload", "synthetic", "web_scrape"
    target_column: Optional[str] = None

class SyntheticDataConfig(BaseModel):
    rows: int = Field(1000, ge=100, le=100000)
    task_type: str = Field(..., pattern="^(classification|regression)$")
    n_features: int = Field(10, ge=2, le=100)
    n_classes: Optional[int] = Field(2, ge=2, le=10)
    noise: float = Field(0.1, ge=0.0, le=1.0)

class DatasetResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        ser_json_by_alias=False  # Use field name 'id' in JSON, not alias '_id'
    )
    
    id: str = Field(..., alias="_id")
    name: str
    source: str
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    rows: Optional[int] = None
    columns: Optional[int] = None
    column_names: List[str]
    column_types: Dict[str, str]
    target_column: Optional[str] = None
    created_at: datetime
    data_quality_report: Dict