from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, List, Any
from datetime import datetime

class ModelTrainRequest(BaseModel):
    project_id: str
    dataset_id: str
    model_type: str  # Single model type for training
    target_column: str
    test_size: float = Field(0.2, ge=0.1, le=0.5)
    random_state: int = 42
    auto_preprocess: bool = True

class ModelCompareRequest(BaseModel):
    project_id: str
    dataset_id: str
    model_types: List[str] = ["random_forest", "logistic_regression", "xgboost"]  # Multiple models for comparison
    target_column: str
    test_size: float = Field(0.2, ge=0.1, le=0.5)
    random_state: int = 42
    auto_preprocess: bool = True

class ModelPredictRequest(BaseModel):
    features: Dict[str, Any]  # Dictionary of feature names and values

class ModelBatchPredictRequest(BaseModel):
    rows: List[Dict[str, Any]]  # List of feature dictionaries

class ModelPredictResponse(BaseModel):
    prediction: Any  # Can be a class label or continuous value
    probabilities: Optional[Dict[str, float]] = None  # Class probabilities for classification
    confidence: Optional[float] = None  # Confidence score

class ModelBatchPredictResponse(BaseModel):
    predictions: List[Dict[str, Any]]  # List of predictions with input features
    total: int

class ModelResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        ser_json_by_alias=False
    )
    
    id: str = Field(..., alias="_id")
    project_id: str
    model_name: str
    model_type: str
    algorithm: str
    status: str
    training_time: Optional[float] = None
    dataset_id: str
    train_size: int
    test_size: int
    metrics: Dict[str, float]
    confusion_matrix: Optional[List[List[int]]] = None
    classification_report: Optional[Dict] = None
    feature_importance: Optional[Dict[str, float]] = None
    shap_values: Optional[Dict] = None
    model_path: Optional[str] = None
    model_size: Optional[int] = None
    training_code: Optional[str] = None
    prediction_code: Optional[str] = None
    created_at: datetime
    preprocessing_metadata: Optional[Dict] = None
    class_imbalance: Optional[Dict] = None

class ModelTrainSingleResponse(BaseModel):
    model: ModelResponse

class ModelComparisonResponse(BaseModel):
    models: List[ModelResponse]
    best_model_id: str
    comparison_metrics: Dict[str, List[float]]
    recommendation: str

class ModelRecommendationResponse(BaseModel):
    recommended_model: str
    alternative_models: List[str]
    reason: str
    confidence: str
