"""
Model deployment service - Generate API wrappers and deployment configs
"""
import os
import pickle
from typing import Dict, Any, List
from datetime import datetime

from app.core.logging import get_logger

logger = get_logger(__name__)


class ModelDeployment:
    """Service for generating deployment code and configurations"""
    
    def _sanitize_feature_name(self, name: str) -> str:
        """Sanitize feature name for Python variable"""
        return name.replace('-', '_').replace(' ', '_').replace('.', '_')
    
    def generate_fastapi_wrapper(self, model: Dict[str, Any]) -> str:
        """
        Generate FastAPI wrapper code for a trained model
        
        Args:
            model: Model document from database
            
        Returns:
            Python code as string for FastAPI application
        """
        model_type = model.get("model_type", "unknown")
        feature_names = model.get("preprocessing_metadata", {}).get("feature_names", [])
        task_type = model.get("task_type", "classification")
        
        # Generate feature schema
        feature_schema_fields = []
        for feature in feature_names:
            safe_feature = self._sanitize_feature_name(feature)
            feature_schema_fields.append(f"    {safe_feature}: float")
        
        feature_schema = "\n".join(feature_schema_fields) if feature_schema_fields else "    # Add feature fields here"
        
        # Generate feature mapping (original name -> safe name)
        feature_mapping = {self._sanitize_feature_name(f): f for f in feature_names}
        feature_mapping_str = str(feature_mapping)
        
        # Generate input data dict
        input_data_lines = []
        for feature in feature_names:
            safe_feature = self._sanitize_feature_name(feature)
            input_data_lines.append(f'            "{feature}": getattr(request, "{safe_feature}")')
        input_data_str = ",\n".join(input_data_lines)
        
        code = f'''"""
FastAPI wrapper for {model_type} model
Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict
import pickle
import pandas as pd
import numpy as np

app = FastAPI(
    title="ML Model API",
    description="API for {model_type} {task_type} model",
    version="1.0.0"
)

# Load model
MODEL_PATH = "model.pkl"
model = None

def load_model():
    """Load the trained model"""
    global model
    if model is None:
        with open(MODEL_PATH, 'rb') as f:
            model = pickle.load(f)
    return model

# Feature mapping: safe name -> original name
FEATURE_MAPPING = {feature_mapping_str}

# Request/Response schemas
class PredictionRequest(BaseModel):
{feature_schema}

class PredictionResponse(BaseModel):
    prediction: {"float" if task_type == "regression" else "str"}
    probabilities: Optional[Dict[str, float]] = None
    confidence: Optional[float] = None

class BatchPredictionRequest(BaseModel):
    instances: List[PredictionRequest]

class BatchPredictionResponse(BaseModel):
    predictions: List[PredictionResponse]

@app.get("/")
async def root():
    """Health check endpoint"""
    return {{
        "status": "healthy",
        "model_type": "{model_type}",
        "task_type": "{task_type}",
        "features": {feature_names}
    }}

@app.get("/health")
async def health():
    """Health check"""
    return {{"status": "healthy"}}

@app.post("/predict", response_model=PredictionResponse)
async def predict(request: PredictionRequest):
    """
    Make a single prediction
    """
    try:
        model = load_model()
        
        # Convert request to DataFrame with original feature names
        input_data = {{
{input_data_str}
        }}
        
        input_df = pd.DataFrame([input_data])
        
        # Ensure correct column order
        input_df = input_df[{feature_names}]
        
        # Make prediction
        prediction = model.predict(input_df)[0]
        
        # Get probabilities for classification
        probabilities = None
        confidence = None
        
        if "{task_type}" == "classification" and hasattr(model, 'predict_proba'):
            proba = model.predict_proba(input_df)[0]
            if hasattr(model, 'classes_'):
                class_names = model.classes_
                probabilities = {{str(cls): float(prob) for cls, prob in zip(class_names, proba)}}
                confidence = float(np.max(proba))
        
        result = {{
            "prediction": float(prediction) if isinstance(prediction, (np.integer, np.floating)) else str(prediction),
            "probabilities": probabilities,
            "confidence": confidence
        }}
        
        return PredictionResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {{str(e)}}")

@app.post("/predict/batch", response_model=BatchPredictionResponse)
async def predict_batch(request: BatchPredictionRequest):
    """
    Make batch predictions
    """
    try:
        model = load_model()
        
        predictions = []
        for instance in request.instances:
            # Convert request to DataFrame
            input_data = {{
{input_data_str}
            }}
            
            input_df = pd.DataFrame([input_data])
            input_df = input_df[{feature_names}]
            
            prediction = model.predict(input_df)[0]
            
            probabilities = None
            confidence = None
            
            if "{task_type}" == "classification" and hasattr(model, 'predict_proba'):
                proba = model.predict_proba(input_df)[0]
                if hasattr(model, 'classes_'):
                    class_names = model.classes_
                    probabilities = {{str(cls): float(prob) for cls, prob in zip(class_names, proba)}}
                    confidence = float(np.max(proba))
            
            predictions.append(PredictionResponse(
                prediction=float(prediction) if isinstance(prediction, (np.integer, np.floating)) else str(prediction),
                probabilities=probabilities,
                confidence=confidence
            ))
        
        return BatchPredictionResponse(predictions=predictions)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {{str(e)}}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
'''
        return code
    
    def generate_dockerfile(self, model: Dict[str, Any]) -> str:
        """Generate Dockerfile for model deployment"""
        return '''FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy model and API code
COPY model.pkl .
COPY main.py .

# Expose port
EXPOSE 8000

# Run the API
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
'''
    
    def generate_requirements(self, model: Dict[str, Any]) -> str:
        """Generate requirements.txt for deployment"""
        return '''fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.0
pandas==2.2.0
numpy==1.26.3
scikit-learn==1.4.0
'''
    
    def generate_docker_compose(self) -> str:
        """Generate docker-compose.yml for deployment"""
        return '''version: '3.8'

services:
  model-api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - ENVIRONMENT=production
    restart: unless-stopped
'''
    
    def generate_readme(self, model: Dict[str, Any]) -> str:
        """Generate README for deployment"""
        model_type = model.get("model_type", "unknown")
        task_type = model.get("task_type", "classification")
        feature_count = len(model.get("preprocessing_metadata", {}).get("feature_names", []))
        
        return f'''# ML Model API

FastAPI deployment for {model_type} {task_type} model.

## Quick Start

### Using Docker

```bash
# Build image
docker build -t model-api .

# Run container
docker run -p 8000:8000 model-api
```

### Using Docker Compose

```bash
docker-compose up
```

### Manual Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Run server
python main.py
```

## API Endpoints

- `GET /` - Health check and model info
- `GET /health` - Health check
- `POST /predict` - Single prediction
- `POST /predict/batch` - Batch predictions

## Example Usage

### Single Prediction

```bash
curl -X POST "http://localhost:8000/predict" \\
  -H "Content-Type: application/json" \\
  -d '{{"feature1": 1.0, "feature2": 2.0}}'
```

### Batch Prediction

```bash
curl -X POST "http://localhost:8000/predict/batch" \\
  -H "Content-Type: application/json" \\
  -d '{{"instances": [{{"feature1": 1.0, "feature2": 2.0}}]}}'
```

## Model Information

- **Type**: {model_type}
- **Task**: {task_type}
- **Features**: {feature_count} features

## Deployment

### Railway

1. Create new project on Railway
2. Connect GitHub repository
3. Railway will auto-detect and deploy

### Render

1. Create new Web Service on Render
2. Connect repository
3. Set build command: `pip install -r requirements.txt`
4. Set start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### Fly.io

```bash
fly launch
fly deploy
```
'''
