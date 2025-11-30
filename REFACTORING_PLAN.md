# Model Training Refactoring Plan

## Changes Needed:

1. ✅ Added AI model recommendation service in `ai_agent.py`
2. ✅ Updated schemas:
   - `ModelTrainRequest` - now trains single model (model_type: str)
   - `ModelCompareRequest` - for comparing multiple models
   - `ModelRecommendationResponse` - for AI recommendations
   - `ModelTrainSingleResponse` - response for single model training

3. ✅ Added `/projects/{project_id}/recommend-model` endpoint

4. TODO: Refactor `/models/train` endpoint to train single model
5. TODO: Add `/models/compare` endpoint for model comparison
6. TODO: Update frontend to use new endpoints

## Next Steps:
Continue with endpoint refactoring in next message.

