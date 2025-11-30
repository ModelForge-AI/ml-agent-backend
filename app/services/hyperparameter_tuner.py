"""
Hyperparameter tuning service using Grid Search and Optuna
"""
from typing import Dict, List, Any, Optional
import numpy as np
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, r2_score, mean_absolute_error, mean_squared_error
import optuna
from optuna.samplers import TPESampler
import logging

from app.core.logging import get_logger

logger = get_logger(__name__)


class HyperparameterTuner:
    """Hyperparameter tuning service"""
    
    def __init__(self):
        self.supported_models = {
            "random_forest": self._get_rf_param_grid,
            "xgboost": self._get_xgb_param_grid,
            "gradient_boosting": self._get_gb_param_grid,
            "logistic_regression": self._get_lr_param_grid,
            "decision_tree": self._get_dt_param_grid,
        }
    
    def tune_with_grid_search(
        self,
        model,
        X_train,
        y_train,
        task_type: str,
        param_grid: Optional[Dict] = None,
        cv: int = 5,
        scoring: Optional[str] = None,
        n_jobs: int = -1
    ) -> Dict[str, Any]:
        """
        Tune hyperparameters using Grid Search
        
        Args:
            model: Base model instance
            X_train: Training features
            y_train: Training targets
            task_type: 'classification' or 'regression'
            param_grid: Parameter grid (if None, uses default for model)
            cv: Number of cross-validation folds
            scoring: Scoring metric (if None, uses default for task)
            n_jobs: Number of parallel jobs
            
        Returns:
            Dictionary with best parameters, best score, and grid search results
        """
        try:
            # Get default param grid if not provided
            model_name = type(model).__name__.lower()
            if param_grid is None:
                param_grid = self._get_default_param_grid(model_name)
            
            # Set default scoring if not provided
            if scoring is None:
                scoring = 'accuracy' if task_type == 'classification' else 'r2'
            
            logger.info(f"Starting Grid Search for {model_name} with {len(param_grid)} parameter combinations")
            
            # Perform grid search
            grid_search = GridSearchCV(
                estimator=model,
                param_grid=param_grid,
                cv=cv,
                scoring=scoring,
                n_jobs=n_jobs,
                verbose=1,
                return_train_score=True
            )
            
            grid_search.fit(X_train, y_train)
            
            results = {
                "best_params": grid_search.best_params_,
                "best_score": float(grid_search.best_score_),
                "best_estimator": grid_search.best_estimator_,
                "cv_results": {
                    "mean_test_score": grid_search.cv_results_['mean_test_score'].tolist(),
                    "std_test_score": grid_search.cv_results_['std_test_score'].tolist(),
                    "params": grid_search.cv_results_['params']
                },
                "n_iterations": len(grid_search.cv_results_['params']),
                "method": "grid_search"
            }
            
            logger.info(f"Grid Search completed. Best score: {results['best_score']:.4f}")
            return results
            
        except Exception as e:
            logger.error(f"Grid Search failed: {e}", exc_info=True)
            raise
    
    def tune_with_optuna(
        self,
        model_class,
        X_train,
        y_train,
        task_type: str,
        model_name: str,
        n_trials: int = 50,
        cv: int = 5,
        timeout: Optional[int] = None,
        random_state: int = 42
    ) -> Dict[str, Any]:
        """
        Tune hyperparameters using Optuna (Bayesian Optimization)
        
        Args:
            model_class: Model class (e.g., RandomForestClassifier)
            X_train: Training features
            y_train: Training targets
            task_type: 'classification' or 'regression'
            model_name: Name of the model (e.g., 'random_forest')
            n_trials: Number of optimization trials
            cv: Number of cross-validation folds
            timeout: Maximum time in seconds (None for no limit)
            random_state: Random state for reproducibility
            
        Returns:
            Dictionary with best parameters, best score, and study results
        """
        try:
            from sklearn.model_selection import cross_val_score
            
            logger.info(f"Starting Optuna optimization for {model_name} with {n_trials} trials")
            
            # Create study
            study = optuna.create_study(
                direction='maximize' if task_type == 'classification' else 'maximize',
                sampler=TPESampler(seed=random_state)
            )
            
            # Define objective function
            def objective(trial):
                # Get parameter suggestions based on model type
                params = self._suggest_params(trial, model_name, task_type)
                
                # Create model with suggested parameters
                model = model_class(**params, random_state=random_state)
                
                # Cross-validation
                scoring = 'accuracy' if task_type == 'classification' else 'r2'
                scores = cross_val_score(model, X_train, y_train, cv=cv, scoring=scoring, n_jobs=-1)
                
                return scores.mean()
            
            # Optimize
            study.optimize(objective, n_trials=n_trials, timeout=timeout)
            
            # Get best parameters
            best_params = study.best_params.copy()
            # Ensure random_state is set
            best_params['random_state'] = random_state
            
            # Create best model
            best_model = model_class(**best_params)
            best_model.fit(X_train, y_train)
            
            # Calculate final score
            from sklearn.model_selection import cross_val_score
            scoring = 'accuracy' if task_type == 'classification' else 'r2'
            final_scores = cross_val_score(best_model, X_train, y_train, cv=cv, scoring=scoring, n_jobs=-1)
            
            results = {
                "best_params": best_params,
                "best_score": float(study.best_value),
                "best_estimator": best_model,
                "n_trials": len(study.trials),
                "study_history": [
                    {
                        "trial": t.number,
                        "value": float(t.value) if t.value is not None else None,
                        "params": t.params
                    }
                    for t in study.trials
                ],
                "method": "optuna"
            }
            
            logger.info(f"Optuna optimization completed. Best score: {results['best_score']:.4f}")
            return results
            
        except Exception as e:
            logger.error(f"Optuna optimization failed: {e}", exc_info=True)
            raise
    
    def _get_default_param_grid(self, model_name: str) -> Dict:
        """Get default parameter grid for a model"""
        model_key = model_name.lower()
        if model_key in self.supported_models:
            return self.supported_models[model_key]()
        return {}
    
    def _get_rf_param_grid(self) -> Dict:
        """Random Forest parameter grid"""
        return {
            'n_estimators': [50, 100, 200],
            'max_depth': [10, 20, 30, None],
            'min_samples_split': [2, 5, 10],
            'min_samples_leaf': [1, 2, 4],
            'max_features': ['sqrt', 'log2']
        }
    
    def _get_xgb_param_grid(self) -> Dict:
        """XGBoost parameter grid"""
        return {
            'n_estimators': [50, 100, 200],
            'max_depth': [3, 5, 7],
            'learning_rate': [0.01, 0.1, 0.2],
            'subsample': [0.8, 1.0],
            'colsample_bytree': [0.8, 1.0]
        }
    
    def _get_gb_param_grid(self) -> Dict:
        """Gradient Boosting parameter grid"""
        return {
            'n_estimators': [50, 100, 200],
            'max_depth': [3, 5, 7],
            'learning_rate': [0.01, 0.1, 0.2],
            'subsample': [0.8, 1.0]
        }
    
    def _get_lr_param_grid(self) -> Dict:
        """Logistic Regression parameter grid"""
        return {
            'C': [0.001, 0.01, 0.1, 1, 10, 100],
            'penalty': ['l1', 'l2'],
            'solver': ['liblinear', 'lbfgs']
        }
    
    def _get_dt_param_grid(self) -> Dict:
        """Decision Tree parameter grid"""
        return {
            'max_depth': [5, 10, 20, None],
            'min_samples_split': [2, 5, 10],
            'min_samples_leaf': [1, 2, 4],
            'max_features': ['sqrt', 'log2', None]
        }
    
    def _suggest_params(self, trial, model_name: str, task_type: str) -> Dict:
        """Suggest parameters for Optuna trial"""
        model_key = model_name.lower()
        
        if model_key == 'random_forest':
            params = {
                'n_estimators': trial.suggest_int('n_estimators', 50, 300),
                'max_depth': trial.suggest_int('max_depth', 5, 50) if trial.suggest_categorical('use_max_depth', [True, False]) else None,
                'min_samples_split': trial.suggest_int('min_samples_split', 2, 20),
                'min_samples_leaf': trial.suggest_int('min_samples_leaf', 1, 10),
                'max_features': trial.suggest_categorical('max_features', ['sqrt', 'log2', None])
            }
        elif model_key == 'xgboost':
            params = {
                'n_estimators': trial.suggest_int('n_estimators', 50, 300),
                'max_depth': trial.suggest_int('max_depth', 3, 10),
                'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3, log=True),
                'subsample': trial.suggest_float('subsample', 0.6, 1.0),
                'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0)
            }
        elif model_key == 'gradient_boosting':
            params = {
                'n_estimators': trial.suggest_int('n_estimators', 50, 300),
                'max_depth': trial.suggest_int('max_depth', 3, 10),
                'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3, log=True),
                'subsample': trial.suggest_float('subsample', 0.6, 1.0)
            }
        elif model_key == 'logistic_regression':
            params = {
                'C': trial.suggest_float('C', 0.001, 100, log=True),
                'penalty': trial.suggest_categorical('penalty', ['l1', 'l2']),
                'solver': trial.suggest_categorical('solver', ['liblinear', 'lbfgs', 'saga'])
            }
        elif model_key == 'decision_tree':
            params = {
                'max_depth': trial.suggest_int('max_depth', 5, 50) if trial.suggest_categorical('use_max_depth', [True, False]) else None,
                'min_samples_split': trial.suggest_int('min_samples_split', 2, 20),
                'min_samples_leaf': trial.suggest_int('min_samples_leaf', 1, 10),
                'max_features': trial.suggest_categorical('max_features', ['sqrt', 'log2', None])
            }
        else:
            params = {}
        
        return params

