"""
Model ensembling service - Combine multiple models for better performance
"""
import pickle
import os
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
from datetime import datetime

from sklearn.ensemble import VotingClassifier, VotingRegressor, StackingClassifier, StackingRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.model_selection import cross_val_score

from app.core.logging import get_logger

logger = get_logger(__name__)


class ModelEnsembling:
    """Service for creating ensemble models"""
    
    def create_voting_ensemble(
        self,
        models: List[Dict[str, Any]],
        X_train: pd.DataFrame,
        y_train: pd.Series,
        task_type: str = "classification",
        voting: str = "soft"
    ) -> Dict[str, Any]:
        """
        Create a voting ensemble from multiple trained models
        
        Args:
            models: List of model documents with model_path
            X_train: Training features
            y_train: Training targets
            task_type: 'classification' or 'regression'
            voting: 'soft' or 'hard' (for classification only)
            
        Returns:
            Dictionary with ensemble model, metrics, and metadata
        """
        try:
            # Load all models
            loaded_models = []
            model_names = []
            
            for model_doc in models:
                model_path = model_doc.get("model_path")
                if not model_path or not os.path.exists(model_path):
                    logger.warning(f"Model file not found: {model_path}")
                    continue
                
                with open(model_path, 'rb') as f:
                    model = pickle.load(f)
                    loaded_models.append((model_doc.get("model_type", "unknown"), model))
                    model_names.append(model_doc.get("model_type", "unknown"))
            
            if len(loaded_models) < 2:
                raise ValueError("Need at least 2 models for ensemble")
            
            # Create voting ensemble
            if task_type == "classification":
                ensemble = VotingClassifier(
                    estimators=loaded_models,
                    voting=voting,
                    n_jobs=-1
                )
            else:
                ensemble = VotingRegressor(
                    estimators=loaded_models,
                    n_jobs=-1
                )
            
            # Train ensemble
            ensemble.fit(X_train, y_train)
            
            # Evaluate ensemble
            from sklearn.model_selection import cross_val_score
            scoring = 'accuracy' if task_type == 'classification' else 'r2'
            cv_scores = cross_val_score(ensemble, X_train, y_train, cv=5, scoring=scoring, n_jobs=-1)
            
            results = {
                "ensemble_model": ensemble,
                "ensemble_type": "voting",
                "voting": voting if task_type == "classification" else None,
                "base_models": model_names,
                "cv_score": float(cv_scores.mean()),
                "cv_std": float(cv_scores.std()),
                "n_models": len(loaded_models)
            }
            
            logger.info(f"Created voting ensemble with {len(loaded_models)} models")
            return results
            
        except Exception as e:
            logger.error(f"Voting ensemble creation failed: {e}", exc_info=True)
            raise
    
    def create_stacking_ensemble(
        self,
        models: List[Dict[str, Any]],
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_test: pd.DataFrame,
        y_test: pd.Series,
        task_type: str = "classification",
        final_estimator: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        Create a stacking ensemble from multiple trained models
        
        Args:
            models: List of model documents with model_path
            X_train: Training features
            y_train: Training targets
            X_test: Test features
            y_test: Test targets
            task_type: 'classification' or 'regression'
            final_estimator: Meta-learner (default: LogisticRegression/LinearRegression)
            
        Returns:
            Dictionary with ensemble model, metrics, and metadata
        """
        try:
            # Load all models
            loaded_models = []
            model_names = []
            
            for model_doc in models:
                model_path = model_doc.get("model_path")
                if not model_path or not os.path.exists(model_path):
                    logger.warning(f"Model file not found: {model_path}")
                    continue
                
                with open(model_path, 'rb') as f:
                    model = pickle.load(f)
                    loaded_models.append((model_doc.get("model_type", "unknown"), model))
                    model_names.append(model_doc.get("model_type", "unknown"))
            
            if len(loaded_models) < 2:
                raise ValueError("Need at least 2 models for ensemble")
            
            # Set default final estimator
            if final_estimator is None:
                if task_type == "classification":
                    final_estimator = LogisticRegression(random_state=42, max_iter=1000)
                else:
                    final_estimator = LinearRegression()
            
            # Create stacking ensemble
            if task_type == "classification":
                ensemble = StackingClassifier(
                    estimators=loaded_models,
                    final_estimator=final_estimator,
                    cv=5,
                    n_jobs=-1
                )
            else:
                ensemble = StackingRegressor(
                    estimators=loaded_models,
                    final_estimator=final_estimator,
                    cv=5,
                    n_jobs=-1
                )
            
            # Train ensemble
            ensemble.fit(X_train, y_train)
            
            # Evaluate ensemble
            from sklearn.model_selection import cross_val_score
            scoring = 'accuracy' if task_type == 'classification' else 'r2'
            cv_scores = cross_val_score(ensemble, X_train, y_train, cv=5, scoring=scoring, n_jobs=-1)
            
            # Test set evaluation
            from sklearn.metrics import accuracy_score, r2_score
            if task_type == "classification":
                test_score = accuracy_score(y_test, ensemble.predict(X_test))
            else:
                test_score = r2_score(y_test, ensemble.predict(X_test))
            
            results = {
                "ensemble_model": ensemble,
                "ensemble_type": "stacking",
                "base_models": model_names,
                "cv_score": float(cv_scores.mean()),
                "cv_std": float(cv_scores.std()),
                "test_score": float(test_score),
                "n_models": len(loaded_models)
            }
            
            logger.info(f"Created stacking ensemble with {len(loaded_models)} models")
            return results
            
        except Exception as e:
            logger.error(f"Stacking ensemble creation failed: {e}", exc_info=True)
            raise

