"""
Hyperparameter tuning schemas
"""
from pydantic import BaseModel
from typing import Optional, Dict, Any, List

class HyperparameterTuneRequest(BaseModel):
    """Request schema for hyperparameter tuning"""
    method: str = "grid_search"  # "grid_search" or "optuna"
    cv: int = 5  # Cross-validation folds
    n_trials: Optional[int] = 50  # For Optuna only
    timeout: Optional[int] = None  # For Optuna only (seconds)
    param_grid: Optional[Dict[str, Any]] = None  # Custom param grid for Grid Search
    
class HyperparameterTuneResponse(BaseModel):
    """Response schema for hyperparameter tuning"""
    model_id: str
    original_score: float
    tuned_score: float
    improvement: float
    best_params: Dict[str, Any]
    method: str
    n_iterations: int
    tuning_history: Optional[List[Dict[str, Any]]] = None

