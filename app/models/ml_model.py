from datetime import datetime
from typing import Optional, Dict, List
from pydantic import BaseModel, Field, ConfigDict
from bson import ObjectId

class MLModelModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True
        # Pydantic v2 handles ObjectId and datetime serialization automatically
    )
    
    id: Optional[str] = Field(default=None, alias="_id")
    project_id: str
    model_name: str
    model_type: str  # random_forest, xgboost, etc.
    algorithm: str
    status: str = "training"  # training, completed, failed
    
    # Training metadata
    training_time: Optional[float] = None
    dataset_id: str
    train_size: int = 0
    test_size: int = 0
    
    # Model metrics
    metrics: Dict[str, float] = {}
    confusion_matrix: Optional[List[List[int]]] = None
    classification_report: Optional[Dict] = None
    feature_importance: Optional[Dict[str, float]] = None
    
    # SHAP values
    shap_values: Optional[Dict] = None
    
    # Model artifacts
    model_path: Optional[str] = None
    model_size: Optional[int] = None
    
    # Generated code
    training_code: Optional[str] = None
    prediction_code: Optional[str] = None
    
    created_at: datetime = Field(default_factory=datetime.utcnow)