"""
WebSocket endpoint for real-time training progress with AI explanations
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from bson import ObjectId
from datetime import datetime
import pandas as pd
import os
import asyncio
import json

from app.core.database import get_database
from app.core.config import settings
from app.core.logging import get_logger
from app.services.data_processor import DataProcessor
from app.services.model_trainer import ModelTrainer
from app.services.ai_agent import AIAgent

router = APIRouter()
logger = get_logger(__name__)


async def send_progress(websocket: WebSocket, step: str, progress: int, explanation: str, data: dict = None):
    """Send progress update to WebSocket client"""
    message = {
        "type": "progress",
        "step": step,
        "progress": progress,
        "explanation": explanation,
        "data": data or {}
    }
    await websocket.send_json(message)


async def send_error(websocket: WebSocket, error: str):
    """Send error message to WebSocket client"""
    message = {
        "type": "error",
        "error": error
    }
    await websocket.send_json(message)


async def send_complete(websocket: WebSocket, model_id: str, training_code: str = None, prediction_code: str = None):
    """Send completion message to WebSocket client"""
    message = {
        "type": "complete",
        "model_id": model_id,
        "message": "Training completed successfully!",
        "data": {}
    }
    if training_code:
        message["data"]["training_code"] = training_code
    if prediction_code:
        message["data"]["prediction_code"] = prediction_code
    await websocket.send_json(message)


class TrainingProgressCallback:
    """Callback class to send progress updates via WebSocket"""
    
    def __init__(self, websocket: WebSocket, ai_agent: AIAgent, context: dict):
        self.websocket = websocket
        self.ai_agent = ai_agent
        self.context = context
        self.current_progress = 0
    
    async def update(self, step: str, progress: int, data: dict = None):
        """Update progress and send explanation"""
        self.current_progress = progress
        
        # Get AI explanation for this step
        explanation = await self.ai_agent.explain_training_step(
            step=step,
            context=self.context,
            progress=progress
        )
        
        await send_progress(
            self.websocket,
            step=step,
            progress=progress,
            explanation=explanation,
            data=data or {}
        )


async def websocket_train_model(websocket: WebSocket, project_id: str):
    """
    WebSocket endpoint for real-time model training with progress updates
    Registered directly in main.py, so no router decorator needed
    """
    logger.info("WebSocket connection request for training", extra={"project_id": project_id})
    
    try:
        await websocket.accept()
        logger.info("WebSocket connection accepted for training", extra={"project_id": project_id})
    except Exception as e:
        logger.error(
            "Failed to accept WebSocket connection for training",
            extra={"project_id": project_id, "error": str(e)},
            exc_info=True
        )
        return
    
    try:
        # Receive initial training parameters
        logger.debug("Waiting for initial training parameters", extra={"project_id": project_id})
        initial_message = await websocket.receive_json()
        logger.info("Received training parameters", extra={"project_id": project_id, "params": initial_message})
        
        dataset_id = initial_message.get("dataset_id")
        model_type = initial_message.get("model_type")
        target_column = initial_message.get("target_column")
        test_size = initial_message.get("test_size", 0.2)
        random_state = initial_message.get("random_state", 42)
        
        if not all([dataset_id, model_type, target_column]):
            await send_error(websocket, "Missing required parameters: dataset_id, model_type, target_column")
            return
        
        db = get_database()
        
        # Validate project
        if not ObjectId.is_valid(project_id):
            await send_error(websocket, "Invalid project ID")
            return
        
        project = await db.projects.find_one({"_id": ObjectId(project_id)})
        if not project:
            await send_error(websocket, "Project not found")
            return
        
        # Validate dataset
        if not ObjectId.is_valid(dataset_id):
            await send_error(websocket, "Invalid dataset ID")
            return
        
        dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id)})
        if not dataset:
            await send_error(websocket, "Dataset not found")
            return
        
        # Update project status
        await db.projects.update_one(
            {"_id": ObjectId(project_id)},
            {"$set": {"status": "processing", "dataset_id": dataset_id}}
        )
        
        # Initialize AI agent and context
        ai_agent = AIAgent()
        task_type = project.get("task_type", "classification")
        
        context = {
            "model_type": model_type,
            "task_type": task_type,
            "project_id": project_id,
            "dataset_id": dataset_id
        }
        
        callback = TrainingProgressCallback(websocket, ai_agent, context)
        
        try:
            # Step 1: Loading data
            loading_code = """# Load dataset
import pandas as pd

df = pd.read_csv('dataset.csv')
print(f"Dataset loaded: {len(df)} rows, {len(df.columns)} columns")"""
            
            await callback.update("loading_data", 5, {
                "message": "Loading dataset...",
                "code_snippet": loading_code
            })
            
            df = await load_dataset_from_storage(dataset)
            context["dataset_rows"] = len(df)
            context["dataset_features"] = len(df.columns) - 1  # Excluding target
            
            loading_code_complete = f"""# Load dataset
import pandas as pd

df = pd.read_csv('{dataset["file_path"].split('/')[-1]}')
print(f"Dataset loaded: {len(df)} rows, {len(df.columns)} columns")
print(f"Columns: {', '.join(df.columns.tolist()[:5])}...")"""
            
            await callback.update("loading_data", 10, {
                "message": f"Dataset loaded: {len(df)} rows, {len(df.columns)} columns",
                "rows": len(df),
                "columns": len(df.columns),
                "code_snippet": loading_code_complete
            })
            
            # Step 2: Preprocessing
            preprocessing_code = f"""# Data Preprocessing
from app.services.data_processor import DataProcessor

processor = DataProcessor()
X, y, preprocessing_metadata = processor.preprocess_data(
    df,
    '{target_column}',
    '{task_type}'
)

# Steps performed:
# - Handle missing values
# - Encode categorical variables  
# - Scale numeric features
# - Feature selection"""
            
            await callback.update("preprocessing", 15, {
                "message": "Starting data preprocessing...",
                "code_snippet": preprocessing_code
            })
            
            processor = DataProcessor()
            X, y, preprocessing_metadata = processor.preprocess_data(
                df,
                target_column,
                task_type
            )
            
            await callback.update("preprocessing", 30, {
                "message": "Data preprocessing complete",
                "features": len(X.columns),
                "preprocessing_steps": preprocessing_metadata.get("preprocessing_steps", []),
                "code_snippet": preprocessing_code
            })
            
            # Detect class imbalance (only for classification)
            imbalance_info = {}
            if task_type == "classification":
                imbalance_info = processor.detect_class_imbalance(y)
            
            # Step 3: Splitting data
            splitting_code = f"""# Split data into training and testing sets
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    X, y, 
    test_size={test_size}, 
    random_state={random_state},
    {'stratify=y' if task_type == "classification" else ''}
)

print(f"Training samples: {{len(X_train)}}")
print(f"Testing samples: {{len(X_test)}}")"""
            
            await callback.update("splitting_data", 40, {
                "message": "Splitting dataset into train/test sets...",
                "code_snippet": splitting_code
            })
            
            from sklearn.model_selection import train_test_split
            
            if task_type == "classification":
                unique_classes = y.unique()
                min_samples = min([(y == cls).sum() for cls in unique_classes])
                if min_samples >= 2:
                    X_train, X_test, y_train, y_test = train_test_split(
                        X, y, test_size=test_size, random_state=random_state, stratify=y
                    )
                else:
                    X_train, X_test, y_train, y_test = train_test_split(
                        X, y, test_size=test_size, random_state=random_state
                    )
            else:
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=test_size, random_state=random_state
                )
            
            await callback.update("splitting_data", 50, {
                "message": f"Data split complete: {len(X_train)} training, {len(X_test)} testing",
                "train_size": len(X_train),
                "test_size": len(X_test),
                "code_snippet": splitting_code
            })
            
            # Step 4: Training model
            trainer = ModelTrainer()
            
            # Generate training code snippet
            model_import = trainer._get_model_import(model_type)
            model_init = trainer._get_model_initialization(model_type)
            
            training_code_snippet = f"""# Train {model_type} model
{model_import}

{model_init}
model.fit(X_train, y_train)

# Make predictions
y_pred = model.predict(X_test)

print("Model training in progress...")"""
            
            await callback.update("training", 55, {
                "message": f"Training {model_type} model...",
                "code_snippet": training_code_snippet
            })
            
            # Train single model with progress updates
            model_result = await asyncio.to_thread(
                trainer._train_single_model,
                model_type,
                X_train, X_test, y_train, y_test,
                task_type=task_type
            )
            
            training_time = model_result.get("training_time", 0)
            await callback.update("training", 75, {
                "message": f"{model_type} training complete",
                "training_time": training_time,
                "metrics": model_result.get("metrics", {}),
                "code_snippet": f"""# Train {model_type} model
{model_import}

{model_init}
model.fit(X_train, y_train)

# Make predictions
y_pred = model.predict(X_test)

print(f"Model trained in {training_time:.2f} seconds")"""
            })
            
            # Step 5: Evaluating
            metrics = model_result.get("metrics", {})
            evaluation_code = f"""# Evaluate model performance
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

# Calculate metrics
{chr(10).join(f"{k} = {v:.4f}" if isinstance(v, (int, float)) else f"{k} = {v}" for k, v in list(metrics.items())[:4])}

print("Model evaluation complete!")
print(f"Performance metrics: {metrics}")"""
            
            await callback.update("evaluating", 80, {
                "message": "Evaluating model performance...",
                "code_snippet": evaluation_code
            })
            
            # Metrics are already calculated in _train_single_model
            await callback.update("evaluating", 85, {
                "message": "Evaluation complete",
                "metrics": metrics,
                "code_snippet": evaluation_code
            })
            
            # Step 6: Calculating SHAP (if applicable)
            if model_result.get("shap_values"):
                await callback.update("calculating_shap", 88, {"message": "Computing SHAP values..."})
                await callback.update("calculating_shap", 92, {"message": "SHAP values calculated"})
            
            # Step 7: Generating code
            await callback.update("generating_code", 93, {
                "message": "Generating reusable training and prediction code...",
                "code_snippet": "# Generating complete training and prediction code..."
            })
            
            training_code = trainer.generate_training_code(
                model_type,
                preprocessing_metadata["feature_names"],
                target_column,
                preprocessing_metadata["preprocessing_steps"]
            )
            
            prediction_code = trainer.generate_prediction_code(
                model_type,
                preprocessing_metadata["feature_names"]
            )
            
            await callback.update("generating_code", 96, {
                "message": "Code generation complete",
                "training_code": training_code,
                "prediction_code": prediction_code,
                "code_snippet": f"""# ✅ Generated reusable code!

# Training Code: {len(training_code)} characters
# - Complete training pipeline
# - Data preprocessing steps
# - Model training and evaluation

# Prediction Code: {len(prediction_code)} characters  
# - Load saved model
# - Make predictions on new data
# - Ready for production use

print("Code files generated successfully!")"""
            })
            
            # Step 8: Saving model
            saving_code = """# Save trained model
import pickle

with open('trained_model.pkl', 'wb') as f:
    pickle.dump(model, f)

print("Model saved successfully!")"""
            
            await callback.update("saving_model", 97, {
                "message": "Saving trained model...",
                "code_snippet": saving_code
            })
            
            model_dir = os.path.join(settings.UPLOAD_DIR, "models", project_id)
            os.makedirs(model_dir, exist_ok=True)
            model_filename = f"{model_type}_{datetime.now().timestamp()}.pkl"
            model_path = os.path.join(model_dir, model_filename)
            model_size = trainer.save_model(model_result["model"], model_path)
            
            # Create model document
            model_doc = {
                "project_id": project_id,
                "model_name": f"{model_type.replace('_', ' ').title()} Model",
                "model_type": model_type,
                "algorithm": model_type,
                "status": "completed",
                "training_time": model_result["training_time"],
                "dataset_id": dataset_id,
                "train_size": len(X_train),
                "test_size": len(X_test),
                "metrics": model_result["metrics"],
                "confusion_matrix": model_result.get("confusion_matrix"),
                "classification_report": model_result.get("classification_report"),
                "feature_importance": model_result.get("feature_importance"),
                "shap_values": model_result.get("shap_values"),
                "model_path": model_path,
                "model_size": model_size,
                "training_code": training_code,
                "prediction_code": prediction_code,
                "created_at": datetime.utcnow(),
                "preprocessing_metadata": preprocessing_metadata,
                "class_imbalance": imbalance_info
            }
            
            db_result = await db.models.insert_one(model_doc)
            model_id = str(db_result.inserted_id)
            
            await callback.update("saving_model", 99, {"message": "Model saved successfully"})
            
            # Step 9: AI Diagnosis - Analyze model performance and suggest improvements
            await callback.update("analyzing_performance", 99, {"message": "Analyzing model performance and generating improvement suggestions..."})
            
            try:
                ai_agent = AIAgent()
                
                # Get data quality report from dataset
                dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id)})
                data_quality = dataset.get("data_quality_report", {}) if dataset else {}
                
                # Get project context
                project = await db.projects.find_one({"_id": ObjectId(project_id)})
                project_context = {
                    "task_type": project.get("task_type", "classification") if project else task_type,
                    "model_type": model_type,
                    "dataset_rows": len(df),
                    "dataset_features": len(feature_names),
                    "train_size": len(X_train),
                    "test_size": len(X_test)
                }
                
                # Get AI suggestions for improvements
                ai_suggestions = await ai_agent.suggest_improvements(
                    model_metrics=model_result["metrics"],
                    data_quality={
                        "missing_values": data_quality.get("missing_values", {}),
                        "outliers": data_quality.get("outliers", {}),
                        "class_balance": imbalance_info if task_type == "classification" else None,
                        "duplicates": data_quality.get("duplicates", 0)
                    },
                    project_context=project_context
                )
                
                # Update model with AI suggestions
                await db.models.update_one(
                    {"_id": ObjectId(model_id)},
                    {"$set": {"ai_suggestions": ai_suggestions}}
                )
                
                logger.info(
                    "AI diagnosis completed",
                    extra={
                        "model_id": model_id,
                        "suggestions_count": len(ai_suggestions.get("suggestions", [])),
                        "summary": ai_suggestions.get("summary", "")
                    }
                )
                
                # Send diagnosis to client via WebSocket
                await websocket.send_json({
                    "type": "diagnosis",
                    "suggestions": ai_suggestions,
                    "model_id": model_id
                })
                
            except Exception as e:
                logger.warning(
                    "AI diagnosis failed, continuing without suggestions",
                    extra={"model_id": model_id, "error": str(e)},
                    exc_info=True
                )
                # Don't fail training if diagnosis fails - it's optional
            
            # Step 10: Complete
            await callback.update("complete", 100, {"message": "Training completed successfully!"})
            
            # Update project status
            await db.projects.update_one(
                {"_id": ObjectId(project_id)},
                {
                    "$set": {
                        "status": "completed",
                        "updated_at": datetime.utcnow(),
                        "metadata.training_completed": True,
                        "metadata.model_trained": model_type
                    }
                }
            )
            
            await send_complete(websocket, model_id, training_code, prediction_code)
        
        except Exception as e:
            error_msg = str(e)
            logger.error(
                "Training error",
                extra={"project_id": project_id, "error": error_msg},
                exc_info=True
            )
            await send_error(websocket, f"Training failed: {error_msg}")
            
            # Update project status to failed
            await db.projects.update_one(
                {"_id": ObjectId(project_id)},
                {"$set": {"status": "failed", "metadata.error": error_msg}}
            )
    
    except WebSocketDisconnect:
        logger.info("Client disconnected from training WebSocket", extra={"project_id": project_id})
    except Exception as e:
        error_msg = f"WebSocket error: {str(e)}"
        logger.error(
            "WebSocket error during training",
            extra={"project_id": project_id, "error": error_msg},
            exc_info=True
        )
        try:
            await send_error(websocket, error_msg)
        except:
            pass  # Connection may be closed

