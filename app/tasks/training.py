"""
Background training tasks
"""
from app.core.celery_app import celery_app
from app.services.model_trainer import ModelTrainer
from app.services.data_processor import DataProcessor
from app.core.database import get_database
from app.core.config import settings
from bson import ObjectId
import pandas as pd
import os
import pickle
from datetime import datetime
from app.core.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(bind=True, name="train_model_task")
def train_model_task(
    self,
    project_id: str,
    dataset_id: str,
    model_type: str,
    target_column: str,
    test_size: float = 0.2,
    random_state: int = 42,
    user_id: str = None
):
    """
    Background task to train a model
    """
    try:
        db = get_database()
        
        # Update task state
        self.update_state(state='PROGRESS', meta={'step': 'loading_data', 'progress': 10})
        
        # Load dataset
        dataset = db.datasets.find_one({"_id": ObjectId(dataset_id)})
        if not dataset:
            raise ValueError(f"Dataset not found: {dataset_id}")
        
        df = pd.read_csv(dataset["file_path"])
        
        # Update task state
        self.update_state(state='PROGRESS', meta={'step': 'preprocessing', 'progress': 30})
        
        # Preprocess data
        processor = DataProcessor()
        project = db.projects.find_one({"_id": ObjectId(project_id)})
        task_type = project.get("task_type", "classification")
        
        X, y, preprocessing_metadata = processor.preprocess_data(df, target_column, task_type)
        
        # Update task state
        self.update_state(state='PROGRESS', meta={'step': 'training', 'progress': 50})
        
        # Train model
        trainer = ModelTrainer()
        training_results = trainer.train_models(
            X, y,
            [model_type],
            task_type=task_type,
            test_size=test_size,
            random_state=random_state
        )
        
        if not training_results["models"]:
            raise ValueError("Training failed - no results")
        
        model_type_result, result = next(iter(training_results["models"].items()))
        
        # Update task state
        self.update_state(state='PROGRESS', meta={'step': 'saving', 'progress': 80})
        
        # Save model
        model_dir = os.path.join(settings.UPLOAD_DIR, "models", project_id)
        os.makedirs(model_dir, exist_ok=True)
        model_filename = f"{model_type}_{datetime.now().timestamp()}.pkl"
        model_path = os.path.join(model_dir, model_filename)
        trainer.save_model(result["model"], model_path)
        
        # Generate code
        training_code = trainer.generate_training_code(
            model_type,
            preprocessing_metadata["feature_names"],
            target_column,
            preprocessing_metadata.get("preprocessing_steps", [])
        )
        
        prediction_code = trainer.generate_prediction_code(
            model_type,
            preprocessing_metadata["feature_names"]
        )
        
        # Save to database
        model_doc = {
            "project_id": project_id,
            "dataset_id": dataset_id,
            "user_id": ObjectId(user_id) if user_id else None,
            "model_name": f"{model_type.replace('_', ' ').title()} Model",
            "model_type": model_type,
            "algorithm": model_type,
            "status": "completed",
            "training_time": result["training_time"],
            "train_size": training_results["train_size"],
            "test_size": training_results["test_size"],
            "metrics": result["metrics"],
            "confusion_matrix": result.get("confusion_matrix"),
            "classification_report": result.get("classification_report"),
            "feature_importance": result.get("feature_importance"),
            "shap_values": result.get("shap_values"),
            "model_path": model_path,
            "training_code": training_code,
            "prediction_code": prediction_code,
            "created_at": datetime.utcnow(),
            "preprocessing_metadata": preprocessing_metadata,
            "target_column": target_column
        }
        
        db_result = db.models.insert_one(model_doc)
        model_id = str(db_result.inserted_id)
        
        # Update project status
        db.projects.update_one(
            {"_id": ObjectId(project_id)},
            {"$set": {
                "status": "completed",
                "updated_at": datetime.utcnow()
            }}
        )
        
        return {
            "model_id": model_id,
            "status": "completed",
            "message": "Model trained successfully"
        }
        
    except Exception as e:
        logger.error(f"Training task failed: {e}", exc_info=True)
        
        # Update project status to failed
        db = get_database()
        db.projects.update_one(
            {"_id": ObjectId(project_id)},
            {"$set": {
                "status": "failed",
                "metadata.error": str(e)
            }}
        )
        
        raise

