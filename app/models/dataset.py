from datetime import datetime
from typing import Optional, Dict, List
from pydantic import BaseModel, Field, ConfigDict
from bson import ObjectId

class DatasetModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True
        # Pydantic v2 handles ObjectId and datetime serialization automatically
    )
    
    id: Optional[str] = Field(default=None, alias="_id")
    name: str
    source: str  # upload, synthetic, web_scrape
    file_id: Optional[str] = None  # GridFS file ID
    file_path: Optional[str] = None  # Deprecated: kept for backward compatibility
    file_size: Optional[int] = None
    rows: Optional[int] = None
    columns: Optional[int] = None
    column_names: List[str] = []
    column_types: Dict[str, str] = {}
    target_column: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    data_quality_report: Dict = {}