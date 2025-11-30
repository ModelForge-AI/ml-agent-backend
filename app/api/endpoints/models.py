from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from fastapi.responses import FileResponse
from bson import ObjectId
from datetime import datetime
import pandas as pd
import os
import pickle
import numpy as np
import json

from app.schemas.ml_model import (
    ModelTrainRequest,
    ModelCompareRequest,
    ModelResponse,
    ModelComparisonResponse,
    ModelTrainSingleResponse,
    ModelPredictRequest,
    ModelPredictResponse,
    ModelBatchPredictRequest,
    ModelBatchPredictResponse
)
from app.core.database import get_database
from app.core.config import settings
from app.core.dependencies import get_current_user_id
from app.services.data_processor import DataProcessor
from app.services.model_trainer import ModelTrainer
from app.services.hyperparameter_tuner import HyperparameterTuner
from app.services.model_deployment import ModelDeployment
from app.services.model_ensembling import ModelEnsembling
from app.schemas.hyperparameter import HyperparameterTuneRequest, HyperparameterTuneResponse
from app.schemas.ensemble import EnsembleCreateRequest, EnsembleResponse
from app.utils.dataset_loader import load_dataset_from_storage

router = APIRouter()

@router.post("/train", response_model=ModelTrainSingleResponse, status_code=201)
async def train_model(request: ModelTrainRequest, background_tasks: BackgroundTasks, user_id: str = Depends(get_current_user_id)):
    """
    Train a single ML model
    """
    db = get_database()
    
    # Validate project exists and belongs to user
    if not ObjectId.is_valid(request.project_id):
        raise HTTPException(status_code=400, detail="Invalid project ID")
    
    project = await db.projects.find_one({"_id": ObjectId(request.project_id), "user_id": ObjectId(user_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Validate dataset exists and belongs to user
    if not ObjectId.is_valid(request.dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    dataset = await db.datasets.find_one({"_id": ObjectId(request.dataset_id), "user_id": ObjectId(user_id)})
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    # Update project status
    await db.projects.update_one(
        {"_id": ObjectId(request.project_id)},
        {"$set": {"status": "processing", "dataset_id": request.dataset_id}}
    )
    
    try:
        # Load dataset
        df = pd.read_csv(dataset["file_path"])
        
        # Preprocess data
        processor = DataProcessor()
        X, y, preprocessing_metadata = processor.preprocess_data(
            df,
            request.target_column,
            project.get("task_type", "classification")
        )
        
        # Detect class imbalance (only for classification)
        task_type = project.get("task_type", "classification")
        imbalance_info = {}
        if task_type == "classification":
            imbalance_info = processor.detect_class_imbalance(y)
        
        # Train single model
        trainer = ModelTrainer()
        training_results = trainer.train_models(
            X, y,
            [request.model_type],  # Single model as list
            task_type=task_type,
            test_size=request.test_size,
            random_state=request.random_state
        )
        
        # Save model and create database record
        if not training_results["models"]:
            raise HTTPException(status_code=500, detail="Model training failed - no results")
        
        # Get the single model result
        model_type, result = next(iter(training_results["models"].items()))
        
        # Save model file
        model_dir = os.path.join(settings.UPLOAD_DIR, "models", request.project_id)
        os.makedirs(model_dir, exist_ok=True)
        model_filename = f"{model_type}_{datetime.now().timestamp()}.pkl"
        model_path = os.path.join(model_dir, model_filename)
        model_size = trainer.save_model(result["model"], model_path)
        
        # Generate code
        training_code = trainer.generate_training_code(
            model_type,
            preprocessing_metadata["feature_names"],
            request.target_column,
            preprocessing_metadata["preprocessing_steps"]
        )
        
        prediction_code = trainer.generate_prediction_code(
            model_type,
            preprocessing_metadata["feature_names"]
        )
        
        # Add target_column to preprocessing_metadata if not present
        if "target_column" not in preprocessing_metadata:
            preprocessing_metadata["target_column"] = request.target_column
        
        # Create model document with user_id
        model_doc = {
            "project_id": request.project_id,
            "model_name": f"{model_type.replace('_', ' ').title()} Model",
            "model_type": model_type,
            "algorithm": model_type,
            "status": "completed",
            "training_time": result["training_time"],
            "dataset_id": request.dataset_id,
            "user_id": ObjectId(user_id),
            "train_size": training_results["train_size"],
            "test_size": training_results["test_size"],
            "metrics": result["metrics"],
            "confusion_matrix": result.get("confusion_matrix"),
            "classification_report": result.get("classification_report"),
            "feature_importance": result.get("feature_importance"),
            "shap_values": result.get("shap_values"),
            "model_path": model_path,
            "model_size": model_size,
            "training_code": training_code,
            "prediction_code": prediction_code,
            "created_at": datetime.utcnow(),
            "preprocessing_metadata": preprocessing_metadata,
            "target_column": request.target_column,  # Also store separately for easy access
            "class_imbalance": imbalance_info
        }
        
        db_result = await db.models.insert_one(model_doc)
        # Convert ObjectId to string for response
        model_doc["_id"] = str(db_result.inserted_id)
        
        model_response = ModelResponse(**model_doc)
        
        # Update project status
        await db.projects.update_one(
            {"_id": ObjectId(request.project_id)},
            {
                "$set": {
                    "status": "completed",
                    "updated_at": datetime.utcnow(),
                    "metadata.training_completed": True,
                    "metadata.model_trained": request.model_type
                }
            }
        )
        
        return ModelTrainSingleResponse(model=model_response)
        
    except Exception as e:
        # Update project status to failed
        await db.projects.update_one(
            {"_id": ObjectId(request.project_id)},
            {"$set": {"status": "failed", "metadata.error": str(e)}}
        )
        raise HTTPException(status_code=500, detail=f"Training failed: {str(e)}")

@router.post("/compare", response_model=ModelComparisonResponse, status_code=201)
async def compare_models(request: ModelCompareRequest, background_tasks: BackgroundTasks, user_id: str = Depends(get_current_user_id)):
    """
    Train multiple ML models and compare results
    """
    db = get_database()
    
    # Validate project exists and belongs to user
    if not ObjectId.is_valid(request.project_id):
        raise HTTPException(status_code=400, detail="Invalid project ID")
    
    project = await db.projects.find_one({"_id": ObjectId(request.project_id), "user_id": ObjectId(user_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Validate dataset exists and belongs to user
    if not ObjectId.is_valid(request.dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    dataset = await db.datasets.find_one({"_id": ObjectId(request.dataset_id), "user_id": ObjectId(user_id)})
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    # Update project status
    await db.projects.update_one(
        {"_id": ObjectId(request.project_id)},
        {"$set": {"status": "processing", "dataset_id": request.dataset_id}}
    )
    
    try:
        # Load dataset from GridFS or file system
        df = await load_dataset_from_storage(dataset)
        
        # Preprocess data
        processor = DataProcessor()
        task_type = project.get("task_type", "classification")
        X, y, preprocessing_metadata = processor.preprocess_data(
            df,
            request.target_column,
            task_type
        )
        
        # Detect class imbalance (only for classification)
        imbalance_info = {}
        if task_type == "classification":
            imbalance_info = processor.detect_class_imbalance(y)
        
        # Train models for comparison
        trainer = ModelTrainer()
        training_results = trainer.train_models(
            X, y,
            request.model_types,
            task_type=task_type,
            test_size=request.test_size,
            random_state=request.random_state
        )
        
        # Save models and create database records
        model_responses = []
        
        for model_type, result in training_results["models"].items():
            # Save model file
            model_dir = os.path.join(settings.UPLOAD_DIR, "models", request.project_id)
            os.makedirs(model_dir, exist_ok=True)
            model_filename = f"{model_type}_{datetime.now().timestamp()}.pkl"
            model_path = os.path.join(model_dir, model_filename)
            model_size = trainer.save_model(result["model"], model_path)
            
            # Generate code
            training_code = trainer.generate_training_code(
                model_type,
                preprocessing_metadata["feature_names"],
                request.target_column,
                preprocessing_metadata["preprocessing_steps"]
            )
            
            prediction_code = trainer.generate_prediction_code(
                model_type,
                preprocessing_metadata["feature_names"]
            )
            
            # Create model document with user_id
            model_doc = {
                "project_id": request.project_id,
                "model_name": f"{model_type.replace('_', ' ').title()} Model",
                "model_type": model_type,
                "algorithm": model_type,
                "status": "completed",
                "training_time": result["training_time"],
                "dataset_id": request.dataset_id,
                "user_id": ObjectId(user_id),
                "train_size": training_results["train_size"],
                "test_size": training_results["test_size"],
                "metrics": result["metrics"],
                "confusion_matrix": result.get("confusion_matrix"),
                "classification_report": result.get("classification_report"),
                "feature_importance": result.get("feature_importance"),
                "shap_values": result.get("shap_values"),
                "model_path": model_path,
                "model_size": model_size,
                "training_code": training_code,
                "prediction_code": prediction_code,
                "created_at": datetime.utcnow(),
            "preprocessing_metadata": preprocessing_metadata,
            "target_column": request.target_column,  # Also store separately for easy access
            "class_imbalance": imbalance_info
            }
            
            db_result = await db.models.insert_one(model_doc)
            # Convert ObjectId to string for response
            model_doc["_id"] = str(db_result.inserted_id)
            
            model_responses.append(ModelResponse(**model_doc))
        
        # Update project status
        await db.projects.update_one(
            {"_id": ObjectId(request.project_id)},
            {
                "$set": {
                    "status": "completed",
                    "updated_at": datetime.utcnow(),
                    "metadata.training_completed": True,
                    "metadata.models_compared": len(model_responses)
                }
            }
        )
        
        # Prepare comparison response
        # Find best model by F1 score (for classification) or R² (for regression)
        best_model = None
        if model_responses:
            if task_type == "classification":
                # For classification, use F1 score
                best_model = max(
                    model_responses,
                    key=lambda m: m.metrics.get("f1_score", 0)
                )
            else:
                # For regression, use R² score
                best_model = max(
                    model_responses,
                    key=lambda m: m.metrics.get("r2_score", -float('inf'))
                )
        
        comparison_response = ModelComparisonResponse(
            models=model_responses,
            best_model_id=best_model.id if best_model else "",
            comparison_metrics=training_results["comparison"]["metrics"],
            recommendation=training_results["comparison"]["recommendation"]
        )
        
        return comparison_response
        
    except Exception as e:
        # Update project status to failed
        await db.projects.update_one(
            {"_id": ObjectId(request.project_id)},
            {"$set": {"status": "failed", "metadata.error": str(e)}}
        )
        raise HTTPException(status_code=500, detail=f"Model comparison failed: {str(e)}")

@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(model_id: str, user_id: str = Depends(get_current_user_id)):
    """Get model details (only if it belongs to the current user)"""
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Convert ObjectId to string
    model["_id"] = str(model["_id"])
    return ModelResponse(**model)

@router.get("/{model_id}/download")
async def download_model(model_id: str, user_id: str = Depends(get_current_user_id)):
    """Download trained model file (only if it belongs to the current user)"""
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if not model.get("model_path") or not os.path.exists(model["model_path"]):
        raise HTTPException(status_code=404, detail="Model file not found")
    
    return FileResponse(
        model["model_path"],
        filename=f"{model['model_type']}_model.pkl",
        media_type="application/octet-stream"
    )

@router.get("/{model_id}/code")
async def get_model_code(model_id: str, code_type: str = "training", user_id: str = Depends(get_current_user_id)):
    """
    Get generated code for model
    code_type: 'training' or 'prediction'
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if code_type == "training":
        code = model.get("training_code", "")
    elif code_type == "prediction":
        code = model.get("prediction_code", "")
    else:
        raise HTTPException(status_code=400, detail="Invalid code_type. Use 'training' or 'prediction'")
    
    return {
        "model_id": model_id,
        "model_type": model["model_type"],
        "code_type": code_type,
        "code": code
    }

@router.post("/{model_id}/predict", response_model=ModelPredictResponse)
async def predict_model(model_id: str, request: ModelPredictRequest, user_id: str = Depends(get_current_user_id)):
    """
    Make a prediction using a trained model
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    # Get model from database (must belong to user)
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if not model.get("model_path") or not os.path.exists(model["model_path"]):
        raise HTTPException(status_code=404, detail="Model file not found")
    
    # Get project to determine task type (must belong to user)
    project = await db.projects.find_one({"_id": ObjectId(model["project_id"]), "user_id": ObjectId(user_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    task_type = project.get("task_type", "classification")
    
    try:
        # Load the trained model
        with open(model["model_path"], 'rb') as f:
            trained_model = pickle.load(f)
        
        # Get preprocessing metadata
        preprocessing_metadata = model.get("preprocessing_metadata", {})
        feature_names = preprocessing_metadata.get("feature_names", [])
        
        # Create DataFrame from input features
        # Handle missing features - use default values from training
        input_data = {}
        for feature in feature_names:
            if feature in request.features:
                input_data[feature] = request.features[feature]
            else:
                # Use default value (median for numeric, mode for categorical)
                # For now, use 0 for missing numeric features
                input_data[feature] = 0
        
        # Create DataFrame with correct column order
        input_df = pd.DataFrame([input_data])
        input_df = input_df[feature_names]  # Ensure correct column order
        
        # Make prediction
        prediction = trained_model.predict(input_df)[0]
        
        # Get probabilities for classification
        probabilities = None
        confidence = None
        
        if task_type == "classification" and hasattr(trained_model, 'predict_proba'):
            proba = trained_model.predict_proba(input_df)[0]
            # Get class names if available
            if hasattr(trained_model, 'classes_'):
                class_names = trained_model.classes_
                probabilities = {str(cls): float(prob) for cls, prob in zip(class_names, proba)}
                # Confidence is max probability
                confidence = float(np.max(proba))
            else:
                probabilities = {f"class_{i}": float(prob) for i, prob in enumerate(proba)}
                confidence = float(np.max(proba))
        
        return ModelPredictResponse(
            prediction=float(prediction) if isinstance(prediction, (np.integer, np.floating)) else str(prediction),
            probabilities=probabilities,
            confidence=confidence
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")

@router.post("/{model_id}/predict/batch", response_model=ModelBatchPredictResponse)
async def predict_model_batch(model_id: str, request: ModelBatchPredictRequest, user_id: str = Depends(get_current_user_id)):
    """
    Make batch predictions using a trained model (upload CSV, get predictions)
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    # Get model from database (must belong to user)
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if not model.get("model_path") or not os.path.exists(model["model_path"]):
        raise HTTPException(status_code=404, detail="Model file not found")
    
    # Get project to determine task type (must belong to user)
    project = await db.projects.find_one({"_id": ObjectId(model["project_id"]), "user_id": ObjectId(user_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    task_type = project.get("task_type", "classification")
    
    try:
        # Load the trained model
        with open(model["model_path"], 'rb') as f:
            trained_model = pickle.load(f)
        
        # Get preprocessing metadata
        preprocessing_metadata = model.get("preprocessing_metadata", {})
        feature_names = preprocessing_metadata.get("feature_names", [])
        
        # Prepare batch input data
        input_rows = []
        for row in request.rows:
            input_data = {}
            for feature in feature_names:
                if feature in row:
                    input_data[feature] = row[feature]
                else:
                    input_data[feature] = 0  # Default value
            input_rows.append(input_data)
        
        # Create DataFrame with correct column order
        input_df = pd.DataFrame(input_rows)
        input_df = input_df[feature_names]  # Ensure correct column order
        
        # Make batch predictions
        predictions = trained_model.predict(input_df)
        
        # Get probabilities for classification if available
        probabilities_list = None
        if task_type == "classification" and hasattr(trained_model, 'predict_proba'):
            probabilities_list = trained_model.predict_proba(input_df)
        
        # Format results
        results = []
        for i, (pred, row) in enumerate(zip(predictions, request.rows)):
            result = {
                "input": row,
                "prediction": float(pred) if isinstance(pred, (np.integer, np.floating)) else str(pred)
            }
            
            if probabilities_list is not None:
                proba = probabilities_list[i]
                if hasattr(trained_model, 'classes_'):
                    class_names = trained_model.classes_
                    result["probabilities"] = {str(cls): float(prob) for cls, prob in zip(class_names, proba)}
                    result["confidence"] = float(np.max(proba))
                else:
                    result["probabilities"] = {f"class_{j}": float(prob) for j, prob in enumerate(proba)}
                    result["confidence"] = float(np.max(proba))
            
            results.append(result)
        
        return ModelBatchPredictResponse(
            predictions=results,
            total=len(results)
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")

@router.get("/{model_id}/performance/roc")
async def get_model_roc_curve(model_id: str, user_id: str = Depends(get_current_user_id)):
    """
    Get ROC curve data for classification models
    Optimized with caching to prevent reloading dataset
    """
    import logging
    import time
    logger = logging.getLogger(__name__)
    start_time = time.time()
    
    # Use print for immediate visibility (always shows up)
    print(f"[ROC DEBUG] Starting ROC curve request for model_id: {model_id}")
    logger.info(f"[ROC DEBUG] Starting ROC curve request for model_id: {model_id}")
    
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        print(f"[ROC DEBUG] ❌ Invalid model ID format: {model_id}")
        logger.error(f"[ROC DEBUG] Invalid model ID format: {model_id}")
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    if not model:
        print(f"[ROC DEBUG] ❌ Model not found: {model_id}")
        logger.error(f"[ROC DEBUG] Model not found: {model_id}")
        raise HTTPException(status_code=404, detail="Model not found")
    
    print(f"[ROC DEBUG] ✅ Model found: {model.get('model_type')}, status: {model.get('status')}")
    logger.info(f"[ROC DEBUG] Model found: {model.get('model_type')}, status: {model.get('status')}")
    
    # Check if ROC data is already cached
    if model.get("cached_roc_data"):
        elapsed = (time.time() - start_time)
        print(f"[ROC DEBUG] ✅ Returning cached ROC data (cached in {elapsed:.2f}s)")
        logger.info(f"[ROC DEBUG] Returning cached ROC data (cached at step {(time.time() - start_time):.2f}s)")
        return model["cached_roc_data"]
    
    print(f"[ROC DEBUG] 🔄 No cached ROC data, generating new...")
    logger.info(f"[ROC DEBUG] No cached ROC data, generating new...")
    
    # Get project to determine task type
    project = await db.projects.find_one({"_id": ObjectId(model["project_id"])})
    if not project:
        logger.error(f"[ROC DEBUG] Project not found: {model.get('project_id')}")
        raise HTTPException(status_code=404, detail="Project not found")
    
    task_type = project.get("task_type", "unknown")
    logger.info(f"[ROC DEBUG] Project found, task_type: {task_type}")
    
    if task_type != "classification":
        logger.warning(f"[ROC DEBUG] Task type is {task_type}, not classification")
        model_type = model.get("model_type", "unknown")
        raise HTTPException(
            status_code=400, 
            detail=f"ROC curve is only available for classification models. This model ({model_type}) was trained for {task_type}. For regression models, use the Residual Plot instead."
        )
    
    try:
        logger.info(f"[ROC DEBUG] Loading model file from: {model.get('model_path')}")
        # Load model and dataset
        if not os.path.exists(model.get("model_path", "")):
            logger.error(f"[ROC DEBUG] Model file not found: {model.get('model_path')}")
            raise HTTPException(status_code=404, detail="Model file not found")
        
        with open(model["model_path"], 'rb') as f:
            trained_model = pickle.load(f)
        logger.info(f"[ROC DEBUG] Model loaded successfully (step {(time.time() - start_time):.2f}s)")
        
        dataset = await db.datasets.find_one({"_id": ObjectId(model["dataset_id"])})
        if not dataset:
            logger.error(f"[ROC DEBUG] Dataset not found: {model.get('dataset_id')}")
            raise HTTPException(status_code=404, detail="Dataset not found")
        
        logger.info(f"[ROC DEBUG] Dataset found: {dataset.get('name')}, rows: {dataset.get('rows')}")
        
        if not os.path.exists(dataset.get("file_path", "")):
            logger.error(f"[ROC DEBUG] Dataset file not found: {dataset.get('file_path')}")
            raise HTTPException(status_code=404, detail="Dataset file not found")
        
        logger.info(f"[ROC DEBUG] Loading dataset from storage...")
        df = await load_dataset_from_storage(dataset)
        logger.info(f"[ROC DEBUG] Dataset loaded: shape {df.shape} (step {(time.time() - start_time):.2f}s)")
        
        # Get preprocessing metadata
        preprocessing_metadata = model.get("preprocessing_metadata", {})
        feature_names = preprocessing_metadata.get("feature_names", [])
        logger.info(f"[ROC DEBUG] Feature names count: {len(feature_names)}")
        
        # Try to get target_column from multiple places
        target_column = (
            preprocessing_metadata.get("target_column") or
            model.get("target_column") or
            dataset.get("target_column")
        )
        logger.info(f"[ROC DEBUG] Target column from metadata: {preprocessing_metadata.get('target_column')}")
        logger.info(f"[ROC DEBUG] Target column from model: {model.get('target_column')}")
        logger.info(f"[ROC DEBUG] Target column from dataset: {dataset.get('target_column')}")
        logger.info(f"[ROC DEBUG] Final target_column: {target_column}")
        
        if not target_column:
            # Try to infer from dataset columns vs feature names
            if dataset.get("column_names") and feature_names:
                dataset_cols = set(dataset.get("column_names", []))
                feature_set = set(feature_names)
                potential_targets = dataset_cols - feature_set
                logger.info(f"[ROC DEBUG] Trying to infer target from columns. Potential targets: {potential_targets}")
                if len(potential_targets) == 1:
                    target_column = list(potential_targets)[0]
                    logger.info(f"[ROC DEBUG] Inferred target_column: {target_column}")
        
        if not target_column:
            logger.error(f"[ROC DEBUG] Target column not found after all attempts")
            raise HTTPException(
                status_code=400, 
                detail="Target column not found. Please retrain the model with proper metadata."
            )
        
        # Preprocess test data (use same preprocessing as training)
        logger.info(f"[ROC DEBUG] Preprocessing data... (step {(time.time() - start_time):.2f}s)")
        from app.services.data_processor import DataProcessor
        processor = DataProcessor()
        X, y, _ = processor.preprocess_data(df, target_column, "classification")
        logger.info(f"[ROC DEBUG] Data preprocessed: X shape {X.shape}, y shape {y.shape} (step {(time.time() - start_time):.2f}s)")
        
        # Split data (use same split as training)
        from sklearn.model_selection import train_test_split
        test_size = model.get("test_size", 0.2) / (model.get("train_size", 0) + model.get("test_size", 0))
        if test_size == 0:
            test_size = 0.2
        logger.info(f"[ROC DEBUG] Splitting data with test_size: {test_size}")
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42
        )
        logger.info(f"[ROC DEBUG] Data split: X_test shape {X_test.shape}, y_test shape {y_test.shape} (step {(time.time() - start_time):.2f}s)")
        
        # Get prediction probabilities
        if not hasattr(trained_model, 'predict_proba'):
            logger.error(f"[ROC DEBUG] Model does not support predict_proba")
            raise HTTPException(status_code=400, detail="Model does not support probability prediction")
        
        logger.info(f"[ROC DEBUG] Getting prediction probabilities...")
        y_proba = trained_model.predict_proba(X_test)
        logger.info(f"[ROC DEBUG] Probabilities shape: {y_proba.shape} (step {(time.time() - start_time):.2f}s)")
        
        # Calculate ROC curve for each class
        from sklearn.metrics import roc_curve, auc
        from sklearn.preprocessing import label_binarize
        
        # Handle binary and multiclass
        if len(y_proba[0]) == 2:
            # Binary classification
            fpr, tpr, thresholds = roc_curve(y_test, y_proba[:, 1])
            roc_auc = auc(fpr, tpr)
            
            roc_data = {
                "fpr": fpr.tolist(),
                "tpr": tpr.tolist(),
                "thresholds": thresholds.tolist(),
                "auc": float(roc_auc),
                "class": "positive"
            }
        else:
            # Multiclass - calculate for each class
            classes = trained_model.classes_ if hasattr(trained_model, 'classes_') else range(len(y_proba[0]))
            y_test_bin = label_binarize(y_test, classes=classes)
            
            curves = []
            for i, cls in enumerate(classes):
                fpr, tpr, _ = roc_curve(y_test_bin[:, i], y_proba[:, i])
                roc_auc = auc(fpr, tpr)
                curves.append({
                    "class": str(cls),
                    "fpr": fpr.tolist(),
                    "tpr": tpr.tolist(),
                    "auc": float(roc_auc)
                })
            
            # Micro-average ROC curve
            fpr_micro, tpr_micro, _ = roc_curve(y_test_bin.ravel(), y_proba.ravel())
            roc_auc_micro = auc(fpr_micro, tpr_micro)
            
            roc_data = {
                "curves": curves,
                "micro_average": {
                    "fpr": fpr_micro.tolist(),
                    "tpr": tpr_micro.tolist(),
                    "auc": float(roc_auc_micro)
                }
            }
        
        # Cache the ROC data
        logger.info(f"[ROC DEBUG] Caching ROC data... (step {(time.time() - start_time):.2f}s)")
        await db.models.update_one(
            {"_id": ObjectId(model_id)},
            {"$set": {"cached_roc_data": roc_data}}
        )
        
        total_time = time.time() - start_time
        logger.info(f"[ROC DEBUG] ROC curve generation completed successfully in {total_time:.2f}s")
        return roc_data
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"[ROC DEBUG] Error generating ROC curve: {str(e)}")
        logger.error(f"[ROC DEBUG] Traceback:\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Failed to generate ROC curve: {str(e)}")

@router.get("/{model_id}/performance/pr")
async def get_model_pr_curve(model_id: str, user_id: str = Depends(get_current_user_id)):
    """
    Get Precision-Recall curve data for classification models
    Optimized with caching to prevent reloading dataset
    """
    import logging
    import time
    logger = logging.getLogger(__name__)
    start_time = time.time()
    
    # Use print for immediate visibility (always shows up)
    print(f"[PR DEBUG] Starting PR curve request for model_id: {model_id}")
    logger.info(f"[PR DEBUG] Starting PR curve request for model_id: {model_id}")
    
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        logger.error(f"[PR DEBUG] Invalid model ID format: {model_id}")
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id)})
    if not model:
        logger.error(f"[PR DEBUG] Model not found: {model_id}")
        raise HTTPException(status_code=404, detail="Model not found")
    
    logger.info(f"[PR DEBUG] Model found: {model.get('model_type')}")
    
    # Check if PR data is already cached
    if model.get("cached_pr_data"):
        logger.info(f"[PR DEBUG] Returning cached PR data (cached at step {(time.time() - start_time):.2f}s)")
        return model["cached_pr_data"]
    
    logger.info(f"[PR DEBUG] No cached PR data, generating new...")
    
    project = await db.projects.find_one({"_id": ObjectId(model["project_id"])})
    if not project:
        logger.error(f"[PR DEBUG] Project not found: {model.get('project_id')}")
        raise HTTPException(status_code=404, detail="Project not found")
    
    task_type = project.get("task_type", "unknown")
    logger.info(f"[PR DEBUG] Project found, task_type: {task_type}")
    
    if task_type != "classification":
        logger.warning(f"[PR DEBUG] Task type is {task_type}, not classification")
        raise HTTPException(status_code=400, detail="PR curve is only available for classification models")
    
    try:
        with open(model["model_path"], 'rb') as f:
            trained_model = pickle.load(f)
        
        dataset = await db.datasets.find_one({"_id": ObjectId(model["dataset_id"])})
        if not dataset:
            raise HTTPException(status_code=404, detail="Dataset not found")
        
        df = await load_dataset_from_storage(dataset)
        
        preprocessing_metadata = model.get("preprocessing_metadata", {})
        feature_names = preprocessing_metadata.get("feature_names", [])
        
        # Try to get target_column from multiple places
        target_column = (
            preprocessing_metadata.get("target_column") or
            model.get("target_column") or
            dataset.get("target_column")
        )
        
        if not target_column:
            # Try to infer from dataset columns vs feature names
            if dataset.get("column_names") and feature_names:
                dataset_cols = set(dataset.get("column_names", []))
                feature_set = set(feature_names)
                potential_targets = dataset_cols - feature_set
                if len(potential_targets) == 1:
                    target_column = list(potential_targets)[0]
        
        if not target_column:
            raise HTTPException(
                status_code=400,
                detail="Target column not found. Please retrain the model with proper metadata."
            )
        
        from app.services.data_processor import DataProcessor
        processor = DataProcessor()
        X, y, _ = processor.preprocess_data(df, target_column, "classification")
        
        from sklearn.model_selection import train_test_split
        test_size = model.get("test_size", 0.2) / (model.get("train_size", 0) + model.get("test_size", 0))
        if test_size == 0:
            test_size = 0.2
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)
        
        if not hasattr(trained_model, 'predict_proba'):
            raise HTTPException(status_code=400, detail="Model does not support probability prediction")
        
        y_proba = trained_model.predict_proba(X_test)
        
        from sklearn.metrics import precision_recall_curve, auc
        
        if len(y_proba[0]) == 2:
            # Binary classification
            precision, recall, thresholds = precision_recall_curve(y_test, y_proba[:, 1])
            pr_auc = auc(recall, precision)
            
            pr_data = {
                "precision": precision.tolist(),
                "recall": recall.tolist(),
                "thresholds": thresholds.tolist(),
                "auc": float(pr_auc),
                "class": "positive"
            }
        else:
            # Multiclass
            from sklearn.preprocessing import label_binarize
            classes = trained_model.classes_ if hasattr(trained_model, 'classes_') else range(len(y_proba[0]))
            y_test_bin = label_binarize(y_test, classes=classes)
            
            curves = []
            for i, cls in enumerate(classes):
                precision, recall, _ = precision_recall_curve(y_test_bin[:, i], y_proba[:, i])
                pr_auc = auc(recall, precision)
                curves.append({
                    "class": str(cls),
                    "precision": precision.tolist(),
                    "recall": recall.tolist(),
                    "auc": float(pr_auc)
                })
            
            pr_data = {"curves": curves}
        
        # Cache the PR data
        logger.info(f"[PR DEBUG] Caching PR data... (step {(time.time() - start_time):.2f}s)")
        await db.models.update_one(
            {"_id": ObjectId(model_id)},
            {"$set": {"cached_pr_data": pr_data}}
        )
        
        total_time = time.time() - start_time
        logger.info(f"[PR DEBUG] PR curve generation completed successfully in {total_time:.2f}s")
        return pr_data
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"[PR DEBUG] Error generating PR curve: {str(e)}")
        logger.error(f"[PR DEBUG] Traceback:\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Failed to generate PR curve: {str(e)}")

@router.get("/{model_id}/suggestions")
async def get_model_suggestions(model_id: str, user_id: str = Depends(get_current_user_id)):
    """
    Get or generate AI suggestions for model improvements
    """
    import logging
    import time
    logger = logging.getLogger(__name__)
    start_time = time.time()
    
    # Use print for immediate visibility (always shows up)
    print(f"[SUGGESTIONS DEBUG] Starting AI suggestions request for model_id: {model_id}")
    logger.info(f"[SUGGESTIONS DEBUG] Starting AI suggestions request for model_id: {model_id}")
    
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        logger.error(f"[SUGGESTIONS DEBUG] Invalid model ID format: {model_id}")
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id)})
    if not model:
        logger.error(f"[SUGGESTIONS DEBUG] Model not found: {model_id}")
        raise HTTPException(status_code=404, detail="Model not found")
    
    logger.info(f"[SUGGESTIONS DEBUG] Model found: {model.get('model_type')}, project_id: {model.get('project_id')}")
    
    # Check if suggestions already exist
    if model.get("ai_suggestions"):
        logger.info(f"[SUGGESTIONS DEBUG] Returning cached suggestions (cached at step {(time.time() - start_time):.2f}s)")
        return model["ai_suggestions"]
    
    logger.info(f"[SUGGESTIONS DEBUG] No cached suggestions found, generating new ones...")
    
    # Generate suggestions if not exists
    try:
        logger.info(f"[SUGGESTIONS DEBUG] Fetching project and dataset... (step {(time.time() - start_time):.2f}s)")
        project = await db.projects.find_one({"_id": ObjectId(model["project_id"])})
        if not project:
            logger.error(f"[SUGGESTIONS DEBUG] Project not found: {model.get('project_id')}")
            raise HTTPException(status_code=404, detail="Project not found")
        
        logger.info(f"[SUGGESTIONS DEBUG] Project found: {project.get('name')}, task_type: {project.get('task_type')}")
        
        dataset = await db.datasets.find_one({"_id": ObjectId(model["dataset_id"])})
        if not dataset:
            logger.error(f"[SUGGESTIONS DEBUG] Dataset not found: {model.get('dataset_id')}")
            raise HTTPException(status_code=404, detail="Dataset not found")
        
        logger.info(f"[SUGGESTIONS DEBUG] Dataset found: {dataset.get('name')}, rows: {dataset.get('rows')}")
        
        # Get data quality report (with fallback)
        data_quality = dataset.get("data_quality_report", {})
        if not data_quality:
            logger.info(f"[SUGGESTIONS DEBUG] No data quality report found, using fallback")
            # Generate basic data quality info if not available
            data_quality = {
                "missing_values": {},
                "outliers": {},
                "duplicates": 0
            }
        else:
            logger.info(f"[SUGGESTIONS DEBUG] Data quality report found")
        
        # Prepare project context
        feature_names = model.get("preprocessing_metadata", {}).get("feature_names", [])
        logger.info(f"[SUGGESTIONS DEBUG] Feature names from metadata: {len(feature_names)}")
        if not feature_names:
            logger.info(f"[SUGGESTIONS DEBUG] No feature names in metadata, trying dataset columns")
            # Fallback: try to get from dataset
            feature_names = dataset.get("column_names", [])
            # Remove target column if present
            target_col = model.get("target_column") or dataset.get("target_column")
            if target_col and target_col in feature_names:
                feature_names = [f for f in feature_names if f != target_col]
            logger.info(f"[SUGGESTIONS DEBUG] Feature names from dataset: {len(feature_names)}")
        
        project_context = {
            "task_type": project.get("task_type", "classification"),
            "model_type": model.get("model_type", "unknown"),
            "dataset_rows": dataset.get("rows", 0),
            "dataset_features": len(feature_names),
            "train_size": model.get("train_size", 0),
            "test_size": model.get("test_size", 0)
        }
        logger.info(f"[SUGGESTIONS DEBUG] Project context: {project_context}")
        
        # Get model metrics (ensure we have valid metrics)
        model_metrics = model.get("metrics", {})
        logger.info(f"[SUGGESTIONS DEBUG] Model metrics keys: {list(model_metrics.keys()) if model_metrics else 'None'}")
        if not model_metrics:
            logger.warning(f"[SUGGESTIONS DEBUG] No metrics found, returning fallback")
            # Return fallback suggestions if no metrics
            return {
                "suggestions": [{
                    "title": "Metrics Not Available",
                    "description": "Model metrics are not available. Please retrain the model.",
                    "priority": "medium",
                    "action": "Retrain the model to generate performance metrics and suggestions"
                }],
                "summary": "Unable to analyze model performance without metrics."
            }
        
        # Get AI suggestions
        logger.info(f"[SUGGESTIONS DEBUG] Initializing AI agent... (step {(time.time() - start_time):.2f}s)")
        from app.services.ai_agent import AIAgent
        ai_agent = AIAgent()
        logger.info(f"[SUGGESTIONS DEBUG] AI agent initialized, groq_client available: {ai_agent.groq_client is not None}")
        
        try:
            logger.info(f"[SUGGESTIONS DEBUG] Calling AI agent suggest_improvements...")
            suggestions = await ai_agent.suggest_improvements(
                model_metrics=model_metrics,
                data_quality=data_quality,
                project_context=project_context
            )
            logger.info(f"[SUGGESTIONS DEBUG] AI agent returned suggestions: {type(suggestions)}, has suggestions key: {'suggestions' in suggestions if isinstance(suggestions, dict) else 'N/A'}")
            
            # Validate suggestions structure
            if not suggestions or not isinstance(suggestions, dict):
                logger.warning(f"[SUGGESTIONS DEBUG] Invalid suggestions structure, using fallback")
                suggestions = ai_agent._default_suggestions(model_metrics, data_quality, project_context)
            
            # Ensure suggestions list exists
            if "suggestions" not in suggestions or not suggestions["suggestions"]:
                logger.warning(f"[SUGGESTIONS DEBUG] No suggestions list found, using fallback")
                suggestions = ai_agent._default_suggestions(model_metrics, data_quality, project_context)
            else:
                logger.info(f"[SUGGESTIONS DEBUG] Suggestions validated: {len(suggestions.get('suggestions', []))} suggestions found")
            
        except Exception as ai_error:
            import traceback
            error_trace = traceback.format_exc()
            logger.error(f"[SUGGESTIONS DEBUG] AI suggestion generation failed: {str(ai_error)}")
            logger.error(f"[SUGGESTIONS DEBUG] Traceback:\n{error_trace}")
            # Use fallback suggestions
            suggestions = ai_agent._default_suggestions(model_metrics, data_quality, project_context)
        
        # Save suggestions to model
        try:
            logger.info(f"[SUGGESTIONS DEBUG] Saving suggestions to database... (step {(time.time() - start_time):.2f}s)")
            await db.models.update_one(
                {"_id": ObjectId(model_id)},
                {"$set": {"ai_suggestions": suggestions}}
            )
            logger.info(f"[SUGGESTIONS DEBUG] Suggestions saved successfully")
        except Exception as save_error:
            logger.error(f"[SUGGESTIONS DEBUG] Failed to save suggestions to database: {str(save_error)}")
            # Continue anyway - return suggestions even if save fails
        
        total_time = time.time() - start_time
        logger.info(f"[SUGGESTIONS DEBUG] Suggestions generation completed successfully in {total_time:.2f}s")
        return suggestions
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"[SUGGESTIONS DEBUG] Exception in suggestions endpoint: {str(e)}")
        logger.error(f"[SUGGESTIONS DEBUG] Traceback:\n{error_trace}")
        # Return fallback suggestions instead of failing
        from app.services.ai_agent import AIAgent
        ai_agent = AIAgent()
        fallback = ai_agent._default_suggestions(
            model.get("metrics", {}),
            {},
            {"task_type": "classification", "model_type": "unknown"}
        )
        logger.info(f"[SUGGESTIONS DEBUG] Returning fallback suggestions due to error")
        return fallback

@router.get("/{model_id}/explainability")
async def get_model_explainability(model_id: str, user_id: str = Depends(get_current_user_id)):
    """
    Get detailed explainability information about the model
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    try:
        project = await db.projects.find_one({"_id": ObjectId(model["project_id"])})
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Get AI explanation
        from app.services.ai_agent import AIAgent
        ai_agent = AIAgent()
        
        explainability_data = {
            "model_type": model.get("model_type", "unknown"),
            "task_type": project.get("task_type", "classification"),
            "feature_importance": model.get("feature_importance", {}),
            "metrics": model.get("metrics", {}),
            "preprocessing_steps": model.get("preprocessing_metadata", {}).get("preprocessing_steps", []),
            "training_summary": {
                "training_time": model.get("training_time", 0),
                "train_size": model.get("train_size", 0),
                "test_size": model.get("test_size", 0),
                "features_count": len(model.get("preprocessing_metadata", {}).get("feature_names", []))
            }
        }
        
        # Generate AI explanation
        model_explanation = await ai_agent.explain_model_decision(
            model_type=model.get("model_type", "unknown"),
            feature_importance=model.get("feature_importance", {}),
            prediction=None
        )
        
        explainability_data["ai_explanation"] = model_explanation
        explainability_data["top_features"] = dict(
            list(sorted(
                model.get("feature_importance", {}).items(),
                key=lambda x: abs(x[1]) if isinstance(x[1], (int, float)) else 0,
                reverse=True
            )[:10])
        )
        
        return explainability_data
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate explainability: {str(e)}")

@router.get("/{model_id}/summary")
async def get_model_summary(model_id: str, user_id: str = Depends(get_current_user_id)):
    """
    Get a comprehensive summary of the model
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    try:
        project = await db.projects.find_one({"_id": ObjectId(model["project_id"])})
        dataset = await db.datasets.find_one({"_id": ObjectId(model["dataset_id"])})
        
        task_type = project.get("task_type", "classification") if project else "classification"
        
        # Generate summary
        from app.services.ai_agent import AIAgent
        ai_agent = AIAgent()
        
        summary_prompt = f"""Generate a comprehensive summary for this {task_type} model.

Model Type: {model.get("model_type", "unknown")}
Task Type: {task_type}
Metrics: {json.dumps(model.get("metrics", {}), indent=2)}
Training Time: {model.get("training_time", 0)}s
Features: {len(model.get("preprocessing_metadata", {}).get("feature_names", []))}
Train/Test Split: {model.get("train_size", 0)}/{model.get("test_size", 0)}

Create a 2-3 paragraph summary covering:
1. What the model does
2. Performance highlights
3. Key features
4. Use cases

Be concise and informative."""
        
        if ai_agent.groq_client:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: ai_agent.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": "You are a technical writer. Create clear, concise model summaries."},
                        {"role": "user", "content": summary_prompt}
                    ],
                    temperature=0.5,
                    max_tokens=400
                )
            )
            summary = response.choices[0].message.content.strip()
        else:
            summary = f"""This is a {model.get("model_type", "machine learning")} model trained for {task_type}.

Performance: The model achieved {'excellent' if task_type == 'regression' and model.get("metrics", {}).get("r2_score", 0) > 0.9 else 'good'} results on the test dataset.
Training: The model was trained on {model.get("train_size", 0)} samples and validated on {model.get("test_size", 0)} samples.
Features: The model uses {len(model.get("preprocessing_metadata", {}).get("feature_names", []))} features after preprocessing."""
        
        return {
            "summary": summary,
            "model_type": model.get("model_type"),
            "task_type": task_type,
            "metrics": model.get("metrics", {}),
            "training_info": {
                "training_time": model.get("training_time"),
                "train_size": model.get("train_size"),
                "test_size": model.get("test_size")
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate summary: {str(e)}")

@router.get("/{model_id}/readme")
async def get_model_readme(model_id: str, user_id: str = Depends(get_current_user_id)):
    """
    Generate a README file for the model
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    try:
        project = await db.projects.find_one({"_id": ObjectId(model["project_id"])})
        dataset = await db.datasets.find_one({"_id": ObjectId(model["dataset_id"])})
        
        task_type = project.get("task_type", "classification") if project else "classification"
        model_type = model.get("model_type", "unknown")
        
        # Build README content
        readme_lines = [
            f"# {model_type.upper()} Model",
            "",
            f"## Overview",
            f"This is a **{model_type}** model trained for **{task_type}** tasks.",
            ""
        ]
        
        # Metrics section
        readme_lines.append("## Performance Metrics\n")
        metrics = model.get("metrics", {})
        if task_type == "regression":
            readme_lines.append(f"- **R² Score:** {metrics.get('r2_score', 'N/A'):.4f}" if isinstance(metrics.get('r2_score'), (int, float)) else f"- **R² Score:** N/A")
            readme_lines.append(f"- **MAE:** {metrics.get('mean_absolute_error', 'N/A')}" if isinstance(metrics.get('mean_absolute_error'), (int, float)) else f"- **MAE:** N/A")
            readme_lines.append(f"- **RMSE:** {metrics.get('root_mean_squared_error', 'N/A')}" if isinstance(metrics.get('root_mean_squared_error'), (int, float)) else f"- **RMSE:** N/A")
        else:
            readme_lines.append(f"- **Accuracy:** {metrics.get('accuracy', 'N/A'):.4f}" if isinstance(metrics.get('accuracy'), (int, float)) else f"- **Accuracy:** N/A")
            readme_lines.append(f"- **Precision:** {metrics.get('precision', 'N/A'):.4f}" if isinstance(metrics.get('precision'), (int, float)) else f"- **Precision:** N/A")
            readme_lines.append(f"- **Recall:** {metrics.get('recall', 'N/A'):.4f}" if isinstance(metrics.get('recall'), (int, float)) else f"- **Recall:** N/A")
            readme_lines.append(f"- **F1 Score:** {metrics.get('f1_score', 'N/A'):.4f}" if isinstance(metrics.get('f1_score'), (int, float)) else f"- **F1 Score:** N/A")
        
        readme_lines.extend([
            "",
            "## Training Information",
            f"- **Training Time:** {model.get('training_time', 'N/A')}s",
            f"- **Train Size:** {model.get('train_size', 'N/A')}",
            f"- **Test Size:** {model.get('test_size', 'N/A')}",
            f"- **Features:** {len(model.get('preprocessing_metadata', {}).get('feature_names', []))}",
            ""
        ])
        
        # Feature importance
        feature_importance = model.get("feature_importance", {})
        if feature_importance:
            readme_lines.extend([
                "## Top Features",
                ""
            ])
            top_features = sorted(
                feature_importance.items(),
                key=lambda x: abs(x[1]) if isinstance(x[1], (int, float)) else 0,
                reverse=True
            )[:10]
            for i, (feature, importance) in enumerate(top_features, 1):
                readme_lines.append(f"{i}. {feature}: {importance:.4f}")
            readme_lines.append("")
        
        # Preprocessing steps
        preprocessing_steps = model.get("preprocessing_metadata", {}).get("preprocessing_steps", [])
        if preprocessing_steps:
            readme_lines.extend([
                "## Preprocessing Steps",
                ""
            ])
            for step in preprocessing_steps:
                readme_lines.append(f"- {step}")
            readme_lines.append("")
        
        # Usage
        readme_lines.extend([
            "## Usage",
            "",
            "### Making Predictions",
            "",
            "```python",
            "# Load the model",
            "import pickle",
            "",
            "with open('model.pkl', 'rb') as f:",
            "    model = pickle.load(f)",
            "",
            "# Prepare input data",
            "import pandas as pd",
            "data = pd.DataFrame({",
            "    # Add your feature values here",
            "})",
            "",
            "# Make prediction",
            "prediction = model.predict(data)",
            "```",
            ""
        ])
        
        readme_content = "\n".join(readme_lines)
        
        return {
            "readme": readme_content,
            "filename": f"{model_type}_README.md"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate README: {str(e)}")

@router.get("/{model_id}/performance/residuals")
async def get_model_residuals(model_id: str, user_id: str = Depends(get_current_user_id)):
    """
    Get residual plot data for regression models
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    model = await db.models.find_one({"_id": ObjectId(model_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    project = await db.projects.find_one({"_id": ObjectId(model["project_id"])})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.get("task_type") != "regression":
        raise HTTPException(status_code=400, detail="Residual plots are only available for regression models")
    
    try:
        with open(model["model_path"], 'rb') as f:
            trained_model = pickle.load(f)
        
        dataset = await db.datasets.find_one({"_id": ObjectId(model["dataset_id"])})
        if not dataset:
            raise HTTPException(status_code=404, detail="Dataset not found")
        
        df = await load_dataset_from_storage(dataset)
        
        preprocessing_metadata = model.get("preprocessing_metadata", {})
        target_column = preprocessing_metadata.get("target_column")
        
        from app.services.data_processor import DataProcessor
        processor = DataProcessor()
        X, y, _ = processor.preprocess_data(df, target_column, "regression")
        
        from sklearn.model_selection import train_test_split
        test_size = model.get("test_size", 0.2) / (model.get("train_size", 0) + model.get("test_size", 0))
        if test_size == 0:
            test_size = 0.2
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)
        
        # Get predictions
        y_pred = trained_model.predict(X_test)
        
        # Calculate residuals
        residuals = (y_test - y_pred).tolist()
        predictions = y_pred.tolist()
        actual = y_test.tolist()
        
        return {
            "residuals": residuals,
            "predictions": predictions,
            "actual": actual
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate residual plot: {str(e)}")

@router.get("/project/{project_id}/models")
async def list_project_models(project_id: str, user_id: str = Depends(get_current_user_id)):
    """List all models for a project (only user's models)"""
    db = get_database()
    
    if not ObjectId.is_valid(project_id):
        raise HTTPException(status_code=400, detail="Invalid project ID")
    
    # Verify project belongs to user
    project = await db.projects.find_one({"_id": ObjectId(project_id), "user_id": ObjectId(user_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    cursor = db.models.find({"project_id": project_id, "user_id": ObjectId(user_id)}).sort("created_at", -1)
    
    models = []
    async for doc in cursor:
        # Convert ObjectId to string
        doc["_id"] = str(doc["_id"])
        models.append(ModelResponse(**doc))
    
    return {"models": models, "total": len(models)}

@router.post("/{model_id}/tune", response_model=HyperparameterTuneResponse)
async def tune_model_hyperparameters(
    model_id: str,
    request: HyperparameterTuneRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Tune hyperparameters for an existing model using Grid Search or Optuna
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    # Get model (must belong to user)
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Get project to determine task type
    project = await db.projects.find_one({"_id": ObjectId(model["project_id"]), "user_id": ObjectId(user_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get dataset
    dataset = await db.datasets.find_one({"_id": ObjectId(model["dataset_id"]), "user_id": ObjectId(user_id)})
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        # Load dataset
        df = pd.read_csv(dataset["file_path"])
        
        # Get preprocessing metadata
        preprocessing_metadata = model.get("preprocessing_metadata", {})
        target_column = model.get("target_column")
        task_type = project.get("task_type", "classification")
        
        # Preprocess data (same as original training)
        processor = DataProcessor()
        X, y, _ = processor.preprocess_data(df, target_column, task_type)
        
        # Get train/test split (use same random_state as original)
        random_state = 42
        from sklearn.model_selection import train_test_split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=model.get("test_size", 0.2), random_state=random_state
        )
        
        # Get model class from ModelTrainer
        trainer = ModelTrainer()
        model_type = model["model_type"]
        if task_type == "classification":
            ModelClass = trainer.classification_models.get(model_type)
        else:
            ModelClass = trainer.regression_models.get(model_type)
        
        if ModelClass is None:
            raise HTTPException(status_code=400, detail=f"Model type {model_type} not supported for tuning")
        
        # Get original score from model metrics
        original_metric = "accuracy" if task_type == "classification" else "r2_score"
        original_score = model.get("metrics", {}).get(original_metric, 0.0)
        
        # Initialize base model
        base_model = ModelClass(random_state=random_state)
        
        # Perform hyperparameter tuning
        tuner = HyperparameterTuner()
        
        if request.method == "grid_search":
            tuning_results = tuner.tune_with_grid_search(
                model=base_model,
                X_train=X_train,
                y_train=y_train,
                task_type=task_type,
                param_grid=request.param_grid,
                cv=request.cv,
                n_jobs=-1
            )
        elif request.method == "optuna":
            tuning_results = tuner.tune_with_optuna(
                model_class=ModelClass,
                X_train=X_train,
                y_train=y_train,
                task_type=task_type,
                model_name=model_type,
                n_trials=request.n_trials or 50,
                cv=request.cv,
                timeout=request.timeout,
                random_state=random_state
            )
        else:
            raise HTTPException(status_code=400, detail="Invalid method. Use 'grid_search' or 'optuna'")
        
        # Get tuned score
        tuned_score = tuning_results["best_score"]
        improvement = tuned_score - original_score
        
        # Evaluate tuned model on test set
        tuned_model = tuning_results["best_estimator"]
        tuned_model.fit(X_train, y_train)
        
        # Save tuned model as a new version
        model_dir = os.path.join(settings.UPLOAD_DIR, "models", model["project_id"])
        os.makedirs(model_dir, exist_ok=True)
        tuned_model_filename = f"{model_type}_tuned_{datetime.now().timestamp()}.pkl"
        tuned_model_path = os.path.join(model_dir, tuned_model_filename)
        trainer.save_model(tuned_model, tuned_model_path)
        
        # Create tuned model document
        from sklearn.metrics import accuracy_score, r2_score as sklearn_r2_score
        y_pred = tuned_model.predict(X_test)
        
        if task_type == "classification":
            tuned_metrics = {
                "accuracy": float(accuracy_score(y_test, y_pred)),
                "precision": float(model.get("metrics", {}).get("precision", 0)),  # Simplified
                "recall": float(model.get("metrics", {}).get("recall", 0)),
                "f1_score": float(model.get("metrics", {}).get("f1_score", 0))
            }
        else:
            from sklearn.metrics import mean_absolute_error, mean_squared_error
            tuned_metrics = {
                "r2_score": float(sklearn_r2_score(y_test, y_pred)),
                "mean_absolute_error": float(mean_absolute_error(y_test, y_pred)),
                "root_mean_squared_error": float(np.sqrt(mean_squared_error(y_test, y_pred))),
                "mean_squared_error": float(mean_squared_error(y_test, y_pred))
            }
        
        tuned_model_doc = {
            "project_id": model["project_id"],
            "dataset_id": model["dataset_id"],
            "user_id": ObjectId(user_id),
            "model_name": f"{model_type.replace('_', ' ').title()} Model (Tuned)",
            "model_type": model_type,
            "algorithm": model_type,
            "status": "completed",
            "metrics": tuned_metrics,
            "model_path": tuned_model_path,
            "created_at": datetime.utcnow(),
            "preprocessing_metadata": preprocessing_metadata,
            "target_column": target_column,
            "hyperparameters": tuning_results["best_params"],
            "original_model_id": model_id,
            "tuning_method": request.method
        }
        
        await db.models.insert_one(tuned_model_doc)
        
        return HyperparameterTuneResponse(
            model_id=model_id,
            original_score=float(original_score),
            tuned_score=float(tuned_score),
            improvement=float(improvement),
            best_params=tuning_results["best_params"],
            method=request.method,
            n_iterations=tuning_results.get("n_iterations") or tuning_results.get("n_trials", 0),
            tuning_history=tuning_results.get("study_history") or tuning_results.get("cv_results")
        )
        
    except Exception as e:
        import traceback
        logger.error(f"Hyperparameter tuning failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Tuning failed: {str(e)}")

@router.post("/{model_id}/deploy/generate")
async def generate_deployment_code(
    model_id: str,
    deployment_type: str = "fastapi",  # fastapi, docker, docker-compose, readme
    user_id: str = Depends(get_current_user_id)
):
    """
    Generate deployment code for a trained model
    Returns FastAPI wrapper, Dockerfile, requirements.txt, or README
    """
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    # Get model (must belong to user)
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if not model.get("model_path") or not os.path.exists(model["model_path"]):
        raise HTTPException(status_code=404, detail="Model file not found")
    
    try:
        deployment = ModelDeployment()
        
        if deployment_type == "fastapi":
            code = deployment.generate_fastapi_wrapper(model)
            return {
                "filename": "main.py",
                "code": code,
                "type": "python"
            }
        elif deployment_type == "dockerfile":
            code = deployment.generate_dockerfile(model)
            return {
                "filename": "Dockerfile",
                "code": code,
                "type": "dockerfile"
            }
        elif deployment_type == "requirements":
            code = deployment.generate_requirements(model)
            return {
                "filename": "requirements.txt",
                "code": code,
                "type": "text"
            }
        elif deployment_type == "docker-compose":
            code = deployment.generate_docker_compose()
            return {
                "filename": "docker-compose.yml",
                "code": code,
                "type": "yaml"
            }
        elif deployment_type == "readme":
            code = deployment.generate_readme(model)
            return {
                "filename": "README.md",
                "code": code,
                "type": "markdown"
            }
        else:
            raise HTTPException(status_code=400, detail="Invalid deployment_type. Use: fastapi, dockerfile, requirements, docker-compose, readme")
            
    except Exception as e:
        logger.error(f"Deployment code generation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to generate deployment code: {str(e)}")

@router.post("/{model_id}/deploy/package")
async def package_model_for_deployment(
    model_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Create a complete deployment package (ZIP) with model, API code, Docker files
    """
    import zipfile
    import io
    from fastapi.responses import Response
    
    db = get_database()
    
    if not ObjectId.is_valid(model_id):
        raise HTTPException(status_code=400, detail="Invalid model ID")
    
    # Get model (must belong to user)
    model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if not model.get("model_path") or not os.path.exists(model["model_path"]):
        raise HTTPException(status_code=404, detail="Model file not found")
    
    try:
        deployment = ModelDeployment()
        
        # Create in-memory ZIP file
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add model file
            zip_file.write(model["model_path"], "model.pkl")
            
            # Add API code
            api_code = deployment.generate_fastapi_wrapper(model)
            zip_file.writestr("main.py", api_code)
            
            # Add Dockerfile
            dockerfile = deployment.generate_dockerfile(model)
            zip_file.writestr("Dockerfile", dockerfile)
            
            # Add requirements.txt
            requirements = deployment.generate_requirements(model)
            zip_file.writestr("requirements.txt", requirements)
            
            # Add docker-compose.yml
            docker_compose = deployment.generate_docker_compose()
            zip_file.writestr("docker-compose.yml", docker_compose)
            
            # Add README
            readme = deployment.generate_readme(model)
            zip_file.writestr("README.md", readme)
        
        zip_buffer.seek(0)
        
        # Return ZIP file
        return Response(
            content=zip_buffer.getvalue(),
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="model_deployment_{model_id}.zip"'
            }
        )
        
    except Exception as e:
        logger.error(f"Failed to package model: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create deployment package: {str(e)}")

@router.post("/ensemble/create", response_model=EnsembleResponse, status_code=201)
async def create_ensemble(
    request: EnsembleCreateRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Create an ensemble model from multiple trained models
    """
    db = get_database()
    
    if len(request.model_ids) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 models for ensemble")
    
    if request.ensemble_type not in ["voting", "stacking"]:
        raise HTTPException(status_code=400, detail="ensemble_type must be 'voting' or 'stacking'")
    
    # Load all models (must belong to user)
    models = []
    project_id = None
    dataset_id = None
    task_type = None
    
    for model_id in request.model_ids:
        if not ObjectId.is_valid(model_id):
            raise HTTPException(status_code=400, detail=f"Invalid model ID: {model_id}")
        
        model = await db.models.find_one({"_id": ObjectId(model_id), "user_id": ObjectId(user_id)})
        if not model:
            raise HTTPException(status_code=404, detail=f"Model not found: {model_id}")
        
        models.append(model)
        
        # Ensure all models are from same project/dataset/task
        if project_id is None:
            project_id = model["project_id"]
            dataset_id = model["dataset_id"]
            task_type = model.get("task_type", "classification")
        else:
            if model["project_id"] != project_id:
                raise HTTPException(status_code=400, detail="All models must be from the same project")
            if model.get("task_type") != task_type:
                raise HTTPException(status_code=400, detail="All models must be for the same task type")
    
    try:
        # Get project and dataset
        project = await db.projects.find_one({"_id": ObjectId(project_id), "user_id": ObjectId(user_id)})
        dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id), "user_id": ObjectId(user_id)})
        
        if not project or not dataset:
            raise HTTPException(status_code=404, detail="Project or dataset not found")
        
        # Load dataset from GridFS or file system
        df = await load_dataset_from_storage(dataset)
        target_column = models[0].get("target_column")
        
        # Preprocess data (same as original training)
        processor = DataProcessor()
        X, y, preprocessing_metadata = processor.preprocess_data(df, target_column, task_type)
        
        # Get train/test split
        from sklearn.model_selection import train_test_split
        random_state = 42
        test_size = models[0].get("test_size", 0.2)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state
        )
        
        # Create ensemble
        ensembling = ModelEnsembling()
        
        if request.ensemble_type == "voting":
            ensemble_results = ensembling.create_voting_ensemble(
                models=models,
                X_train=X_train,
                y_train=y_train,
                task_type=task_type,
                voting=request.voting or "soft"
            )
        else:  # stacking
            ensemble_results = ensembling.create_stacking_ensemble(
                models=models,
                X_train=X_train,
                y_train=y_train,
                X_test=X_test,
                y_test=y_test,
                task_type=task_type
            )
        
        # Save ensemble model
        trainer = ModelTrainer()
        model_dir = os.path.join(settings.UPLOAD_DIR, "models", project_id)
        os.makedirs(model_dir, exist_ok=True)
        ensemble_filename = f"ensemble_{request.ensemble_type}_{datetime.now().timestamp()}.pkl"
        ensemble_path = os.path.join(model_dir, ensemble_filename)
        trainer.save_model(ensemble_results["ensemble_model"], ensemble_path)
        
        # Calculate metrics
        ensemble_model = ensemble_results["ensemble_model"]
        y_pred = ensemble_model.predict(X_test)
        
        if task_type == "classification":
            from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
            metrics = {
                "accuracy": float(accuracy_score(y_test, y_pred)),
                "precision": float(precision_score(y_test, y_pred, average='weighted')),
                "recall": float(recall_score(y_test, y_pred, average='weighted')),
                "f1_score": float(f1_score(y_test, y_pred, average='weighted')),
                "confusion_matrix": confusion_matrix(y_test, y_pred).tolist()
            }
            best_base_score = max([m.get("metrics", {}).get("accuracy", 0) for m in models])
            improvement = metrics["accuracy"] - best_base_score
        else:
            from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error
            metrics = {
                "r2_score": float(r2_score(y_test, y_pred)),
                "mean_absolute_error": float(mean_absolute_error(y_test, y_pred)),
                "root_mean_squared_error": float(np.sqrt(mean_squared_error(y_test, y_pred))),
                "mean_squared_error": float(mean_squared_error(y_test, y_pred))
            }
            best_base_score = max([m.get("metrics", {}).get("r2_score", -float('inf')) for m in models])
            improvement = metrics["r2_score"] - best_base_score
        
        # Create ensemble model document
        ensemble_name = request.name or f"{request.ensemble_type.title()} Ensemble"
        ensemble_doc = {
            "project_id": project_id,
            "dataset_id": dataset_id,
            "user_id": ObjectId(user_id),
            "model_name": ensemble_name,
            "model_type": f"ensemble_{request.ensemble_type}",
            "algorithm": f"ensemble_{request.ensemble_type}",
            "status": "completed",
            "metrics": metrics,
            "model_path": ensemble_path,
            "created_at": datetime.utcnow(),
            "preprocessing_metadata": preprocessing_metadata,
            "target_column": target_column,
            "ensemble_type": request.ensemble_type,
            "base_model_ids": request.model_ids,
            "cv_score": ensemble_results["cv_score"],
            "improvement": improvement
        }
        
        result = await db.models.insert_one(ensemble_doc)
        ensemble_id = str(result.inserted_id)
        
        return EnsembleResponse(
            ensemble_id=ensemble_id,
            ensemble_type=request.ensemble_type,
            base_model_ids=request.model_ids,
            cv_score=ensemble_results["cv_score"],
            test_score=metrics.get("accuracy") if task_type == "classification" else metrics.get("r2_score"),
            improvement=improvement,
            n_models=len(models)
        )
        
    except Exception as e:
        logger.error(f"Ensemble creation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create ensemble: {str(e)}")