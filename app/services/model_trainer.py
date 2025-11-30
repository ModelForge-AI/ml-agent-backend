import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import time
import pickle
import os

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report, roc_auc_score,
    mean_squared_error, mean_absolute_error, r2_score
)
from xgboost import XGBClassifier, XGBRegressor

# SHAP will be imported lazily when needed
SHAP_AVAILABLE = None

def _check_shap_available():
    """Check if SHAP is available (lazy check)"""
    global SHAP_AVAILABLE
    if SHAP_AVAILABLE is None:
        try:
            import shap
            SHAP_AVAILABLE = True
        except (ImportError, OSError) as e:
            SHAP_AVAILABLE = False
            print(f"Warning: SHAP not available. SHAP values will be skipped. ({e})")
    return SHAP_AVAILABLE

from app.core.config import settings

class ModelTrainer:
    """
    Handle model training, evaluation, and explainability
    """
    
    def __init__(self):
        # Classification models
        self.classification_models = {
            "random_forest": RandomForestClassifier,
            "logistic_regression": LogisticRegression,
            "decision_tree": DecisionTreeClassifier,
            "xgboost": XGBClassifier,
            "gradient_boosting": GradientBoostingClassifier
        }
        # Regression models
        self.regression_models = {
            "random_forest": RandomForestRegressor,
            "xgboost": XGBRegressor,
            "decision_tree": DecisionTreeRegressor,
            "gradient_boosting": GradientBoostingRegressor,
            "linear_regression": LinearRegression
        }
        
        # Combined registry
        self.model_registry = {**self.classification_models, **self.regression_models}
    
    def train_models(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        model_types: List[str],
        task_type: str = "classification",
        test_size: float = 0.2,
        random_state: int = 42
    ) -> Dict:
        """
        Train multiple models and compare results
        
        Args:
            task_type: "classification" or "regression"
        """
        # Split data - only use stratify for classification
        if task_type == "classification":
            # Check if we can stratify (need at least 2 samples per class)
            unique_classes = y.unique()
            min_samples = min([(y == cls).sum() for cls in unique_classes])
            if min_samples >= 2:
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=test_size, random_state=random_state, stratify=y
                )
            else:
                # Can't stratify with small classes
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=test_size, random_state=random_state
                )
        else:
            # Regression - no stratify
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=test_size, random_state=random_state
            )
        
        results = {
            "train_size": len(X_train),
            "test_size": len(X_test),
            "models": {},
            "comparison": {},
            "best_model": None
        }
        
        best_score = 0
        best_model_name = None
        
        for model_type in model_types:
            # Check if model is suitable for task type
            if task_type == "classification":
                if model_type not in self.classification_models:
                    print(f"Warning: {model_type} not supported for classification, skipping...")
                    continue
            else:  # regression
                if model_type not in self.regression_models:
                    print(f"Warning: {model_type} not supported for regression, skipping...")
                    continue
            
            print(f"Training {model_type}...")
            model_result = self._train_single_model(
                model_type,
                X_train, X_test, y_train, y_test,
                task_type=task_type
            )
            
            results["models"][model_type] = model_result
            
            # Track best model - use F1 for classification, R² for regression
            if task_type == "classification":
                score = model_result["metrics"].get("f1_score", 0)
            else:
                score = model_result["metrics"].get("r2_score", -float('inf'))
            
            if score > best_score:
                best_score = score
                best_model_name = model_type
        
        results["best_model"] = best_model_name
        
        # Generate comparison metrics (pass task_type)
        results["comparison"] = self._generate_comparison(results["models"], task_type)
        
        return results
    
    def _train_single_model(
        self,
        model_type: str,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        y_train: pd.Series,
        y_test: pd.Series,
        task_type: str = "classification"
    ) -> Dict:
        """
        Train a single model and evaluate
        """
        # Get model class based on task type
        if task_type == "classification":
            ModelClass = self.classification_models.get(model_type)
        else:
            ModelClass = self.regression_models.get(model_type)
        
        if ModelClass is None:
            raise ValueError(f"Model {model_type} not supported for {task_type}")
        
        # Initialize model with default parameters
        if model_type == "random_forest":
            if task_type == "regression":
                model = ModelClass(n_estimators=100, random_state=42, n_jobs=-1)
            else:
                model = ModelClass(n_estimators=100, random_state=42, n_jobs=-1)
        elif model_type == "xgboost":
            if task_type == "regression":
                model = ModelClass(n_estimators=100, random_state=42)
            else:
                model = ModelClass(n_estimators=100, random_state=42, eval_metric='logloss')
        elif model_type == "logistic_regression":
            model = ModelClass(random_state=42, max_iter=1000)
        elif model_type == "gradient_boosting":
            model = ModelClass(n_estimators=100, random_state=42)
        elif model_type == "linear_regression":
            model = ModelClass()
        else:
            model = ModelClass(random_state=42)
        
        # Train model
        start_time = time.time()
        model.fit(X_train, y_train)
        training_time = time.time() - start_time
        
        # Make predictions
        y_pred = model.predict(X_test)
        y_pred_proba = model.predict_proba(X_test) if hasattr(model, 'predict_proba') else None
        
        # Calculate metrics based on task type
        if task_type == "classification":
            metrics = {
                "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
                "precision": round(float(precision_score(y_test, y_pred, average='weighted', zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, y_pred, average='weighted', zero_division=0)), 4),
                "f1_score": round(float(f1_score(y_test, y_pred, average='weighted', zero_division=0)), 4)
            }
            
            # Add ROC AUC for binary classification
            if len(np.unique(y_test)) == 2 and y_pred_proba is not None:
                metrics["roc_auc"] = round(float(roc_auc_score(y_test, y_pred_proba[:, 1])), 4)
        else:
            # Regression metrics
            metrics = {
                "r2_score": round(float(r2_score(y_test, y_pred)), 4),
                "mean_absolute_error": round(float(mean_absolute_error(y_test, y_pred)), 4),
                "mean_squared_error": round(float(mean_squared_error(y_test, y_pred)), 4),
                "root_mean_squared_error": round(float(np.sqrt(mean_squared_error(y_test, y_pred))), 4)
            }
        
        # Confusion matrix and classification report (only for classification)
        cm = None
        clf_report = None
        if task_type == "classification":
            cm = confusion_matrix(y_test, y_pred)
            clf_report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
        
        # Feature importance
        feature_importance = self._get_feature_importance(model, X_train.columns)
        
        # SHAP values (only for tree-based models to save time)
        shap_values = None
        if _check_shap_available() and model_type in ["random_forest", "xgboost", "gradient_boosting", "decision_tree"]:
            try:
                shap_values = self._calculate_shap_values(model, X_test, model_type)
            except Exception as e:
                print(f"Warning: Could not calculate SHAP values: {e}")
        
        return {
            "model_type": model_type,
            "model": model,
            "training_time": round(training_time, 2),
            "metrics": metrics,
            "confusion_matrix": cm.tolist() if cm is not None else None,
            "classification_report": clf_report,
            "feature_importance": feature_importance,
            "shap_values": shap_values
        }
    
    def _get_feature_importance(self, model, feature_names: List[str]) -> Dict[str, float]:
        """
        Extract feature importance from model
        """
        if hasattr(model, 'feature_importances_'):
            importances = model.feature_importances_
            feature_importance = {
                feature: round(float(importance), 4)
                for feature, importance in zip(feature_names, importances)
            }
            # Sort by importance
            feature_importance = dict(sorted(
                feature_importance.items(),
                key=lambda x: x[1],
                reverse=True
            ))
            return feature_importance
        elif hasattr(model, 'coef_'):
            # For linear models like Logistic Regression
            coefficients = model.coef_[0] if len(model.coef_.shape) > 1 else model.coef_
            feature_importance = {
                feature: round(float(abs(coef)), 4)
                for feature, coef in zip(feature_names, coefficients)
            }
            feature_importance = dict(sorted(
                feature_importance.items(),
                key=lambda x: x[1],
                reverse=True
            ))
            return feature_importance
        else:
            return {}
    
    def _calculate_shap_values(self, model, X_test: pd.DataFrame, model_type: str) -> Dict:
        """
        Calculate SHAP values for model explainability
        """
        if not _check_shap_available():
            return None
        
        import shap
        
        # Limit to first 100 samples for speed
        X_sample = X_test.head(100)
        
        if model_type in ["random_forest", "gradient_boosting", "decision_tree"]:
            explainer = shap.TreeExplainer(model)
        elif model_type == "xgboost":
            explainer = shap.TreeExplainer(model)
        else:
            # Use KernelExplainer for other models (slower)
            explainer = shap.KernelExplainer(model.predict_proba, X_sample)
        
        shap_vals = explainer.shap_values(X_sample)
        
        # For binary classification, shap_values might be a list
        if isinstance(shap_vals, list):
            shap_vals = shap_vals[1]  # Use positive class
        
        # Calculate mean absolute SHAP values
        mean_shap = np.abs(shap_vals).mean(axis=0)
        
        shap_importance = {
            feature: round(float(val), 4)
            for feature, val in zip(X_test.columns, mean_shap)
        }
        
        shap_importance = dict(sorted(
            shap_importance.items(),
            key=lambda x: x[1],
            reverse=True
        ))
        
        return {
            "mean_shap_values": shap_importance,
            "sample_size": len(X_sample)
        }
    
    def _generate_comparison(self, models: Dict, task_type: str = "classification") -> Dict:
        """
        Generate comparison table for all trained models
        """
        comparison = {
            "metrics": {},
            "recommendation": ""
        }
        
        # Select appropriate metrics based on task type
        if task_type == "classification":
            metric_names = ["accuracy", "precision", "recall", "f1_score"]
            primary_metric = "f1_score"
            metric_label = "F1 Score"
        else:
            metric_names = ["r2_score", "mean_absolute_error", "mean_squared_error", "root_mean_squared_error"]
            primary_metric = "r2_score"
            metric_label = "R² Score"
        
        for metric in metric_names:
            # Convert to list format: [value1, value2, ...] for each model
            comparison["metrics"][metric] = [
                result["metrics"].get(metric, 0)
                for model_type, result in models.items()
            ]
        
        # Generate recommendation based on task type
        if not models:
            comparison["recommendation"] = "No models were successfully trained."
        else:
            if task_type == "classification":
                best_model_tuple = max(models.items(), key=lambda x: x[1]["metrics"].get("f1_score", 0))
                best_score = best_model_tuple[1]["metrics"].get("f1_score", 0)
            else:
                best_model_tuple = max(models.items(), key=lambda x: x[1]["metrics"].get("r2_score", -float('inf')))
                best_score = best_model_tuple[1]["metrics"].get("r2_score", 0)
            
            fastest_model = min(models.items(), key=lambda x: x[1].get("training_time", float('inf')))
            
            comparison["recommendation"] = (
                f"Best Performance: {best_model_tuple[0]} ({metric_label}: {best_score:.4f}). "
                f"Fastest Training: {fastest_model[0]} ({fastest_model[1].get('training_time', 0):.2f}s). "
            )
        
        return comparison
    
    def save_model(self, model, file_path: str) -> int:
        """
        Save trained model to disk
        """
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        with open(file_path, 'wb') as f:
            pickle.dump(model, f)
        
        return os.path.getsize(file_path)
    
    def generate_training_code(
        self,
        model_type: str,
        feature_names: List[str],
        target_name: str,
        preprocessing_steps: List[str]
    ) -> str:
        """
        Generate Python code that replicates the training process
        """
        code_template = f'''"""
Auto-generated training code for {model_type}
Generated by ML Agent Platform
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.impute import SimpleImputer

# Import model
{self._get_model_import(model_type)}

# Load your data
df = pd.read_csv('your_data.csv')

# Preprocessing steps:
{chr(10).join(f"# - {step}" for step in preprocessing_steps)}

# Separate features and target
X = df.drop(columns=['{target_name}'])
y = df['{target_name}']

# Handle missing values
imputer = SimpleImputer(strategy='median')
X = pd.DataFrame(imputer.fit_transform(X), columns=X.columns)

# Encode categorical variables
label_encoders = {{}}
for col in X.select_dtypes(include=['object']).columns:
    le = LabelEncoder()
    X[col] = le.fit_transform(X[col])
    label_encoders[col] = le

# Scale features
scaler = StandardScaler()
X = pd.DataFrame(scaler.fit_transform(X), columns=X.columns)

# Split data
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Train model
{self._get_model_initialization(model_type)}
model.fit(X_train, y_train)

# Make predictions
y_pred = model.predict(X_test)

# Evaluate
from sklearn.metrics import accuracy_score, classification_report
print(f"Accuracy: {{accuracy_score(y_test, y_pred):.4f}}")
print("\\nClassification Report:")
print(classification_report(y_test, y_pred))

# Save model
import pickle
with open('trained_model.pkl', 'wb') as f:
    pickle.dump(model, f)

print("Model saved successfully!")
'''
        return code_template
    
    def _get_model_import(self, model_type: str) -> str:
        """Get import statement for model"""
        imports = {
            "random_forest": "from sklearn.ensemble import RandomForestClassifier",
            "logistic_regression": "from sklearn.linear_model import LogisticRegression",
            "decision_tree": "from sklearn.tree import DecisionTreeClassifier",
            "xgboost": "from xgboost import XGBClassifier",
            "gradient_boosting": "from sklearn.ensemble import GradientBoostingClassifier"
        }
        return imports.get(model_type, "")
    
    def _get_model_initialization(self, model_type: str) -> str:
        """Get model initialization code"""
        inits = {
            "random_forest": "model = RandomForestClassifier(n_estimators=100, random_state=42)",
            "logistic_regression": "model = LogisticRegression(random_state=42, max_iter=1000)",
            "decision_tree": "model = DecisionTreeClassifier(random_state=42)",
            "xgboost": "model = XGBClassifier(n_estimators=100, random_state=42)",
            "gradient_boosting": "model = GradientBoostingClassifier(n_estimators=100, random_state=42)"
        }
        return inits.get(model_type, "")
    
    def generate_prediction_code(
        self,
        model_type: str,
        feature_names: List[str]
    ) -> str:
        """
        Generate code for making predictions with saved model
        """
        code_template = f'''"""
Prediction code for trained {model_type} model
"""

import pandas as pd
import pickle

# Load the trained model
with open('trained_model.pkl', 'rb') as f:
    model = pickle.load(f)

# Load new data for prediction
new_data = pd.read_csv('new_data.csv')

# Make predictions
predictions = model.predict(new_data)
prediction_probabilities = model.predict_proba(new_data)

# Display results
results_df = pd.DataFrame({{
    'Prediction': predictions,
    'Probability': prediction_probabilities.max(axis=1)
}})

print(results_df.head())

# Save predictions
results_df.to_csv('predictions.csv', index=False)
print("Predictions saved to predictions.csv")
'''
        return code_template