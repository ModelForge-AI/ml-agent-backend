"""
Model ensembling schemas
"""
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class EnsembleCreateRequest(BaseModel):
    """Request schema for creating an ensemble"""
    model_ids: List[str]
    ensemble_type: str = "voting"  # "voting" or "stacking"
    voting: Optional[str] = "soft"  # "soft" or "hard" (for voting classification)
    name: Optional[str] = None

class EnsembleResponse(BaseModel):
    """Response schema for ensemble creation"""
    ensemble_id: str
    ensemble_type: str
    base_model_ids: List[str]
    cv_score: float
    test_score: Optional[float] = None
    improvement: Optional[float] = None
    n_models: int

