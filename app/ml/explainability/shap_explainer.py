import shap
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
import base64
import io
import matplotlib.pyplot as plt

class SHAPExplainer:
    """
    Generate SHAP explanations for model predictions
    """
    
    def __init__(self):
        self.explainer = None
        self.shap_values = None
    
    def explain_model(
        self,
        model,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        model_type: str,
        max_samples: int = 100
    ) -> Dict[str, Any]:
        """
        Generate SHAP values and explanations
        """
        # Limit samples for performance
        X_test_sample = X_test.sample(min(max_samples, len(X_test)), random_state=42)
        
        try:
            # Choose appropriate explainer based on model type
            if model_type in ["random_forest", "xgboost", "gradient_boosting", "decision_tree"]:
                # Tree-based explainer (faster)
                self.explainer = shap.TreeExplainer(model)
            else:
                # Kernel explainer (slower but works for any model)
                X_train_sample = X_train.sample(min(100, len(X_train)), random_state=42)
                self.explainer = shap.KernelExplainer(model.predict, X_train_sample)
            
            # Calculate SHAP values
            self.shap_values = self.explainer.shap_values(X_test_sample)
            
            # For binary classification, extract positive class SHAP values
            if isinstance(self.shap_values, list):
                shap_vals = self.shap_values[1] if len(self.shap_values) > 1 else self.shap_values[0]
            else:
                shap_vals = self.shap_values
            
            # Calculate feature importance from SHAP
            feature_importance = np.abs(shap_vals).mean(axis=0)
            shap_importance = dict(zip(X_test_sample.columns, feature_importance))
            shap_importance = dict(sorted(shap_importance.items(), key=lambda x: x[1], reverse=True))
            
            # Generate summary plot
            summary_plot = self._generate_summary_plot(X_test_sample, shap_vals)
            
            # Generate force plot for first prediction
            force_plot = self._generate_force_plot(X_test_sample, shap_vals, index=0)
            
            result = {
                "shap_importance": {k: round(float(v), 4) for k, v in shap_importance.items()},
                "summary_plot": summary_plot,
                "force_plot": force_plot,
                "num_samples_explained": len(X_test_sample)
            }
            
            return result
            
        except Exception as e:
            print(f"Error generating SHAP values: {str(e)}")
            return {
                "error": str(e),
                "shap_importance": {},
                "summary_plot": None,
                "force_plot": None
            }
    
    def _generate_summary_plot(self, X: pd.DataFrame, shap_values: np.ndarray) -> Optional[str]:
        """Generate SHAP summary plot as base64 image"""
        try:
            plt.figure(figsize=(10, 6))
            shap.summary_plot(shap_values, X, show=False, max_display=10)
            
            # Save to base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', bbox_inches='tight', dpi=100)
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.read()).decode()
            plt.close()
            
            return f"data:image/png;base64,{image_base64}"
        except Exception as e:
            print(f"Error generating summary plot: {e}")
            return None
    
    def _generate_force_plot(self, X: pd.DataFrame, shap_values: np.ndarray, index: int = 0) -> Optional[str]:
        """Generate SHAP force plot for a single prediction"""
        try:
            shap.initjs()
            
            expected_value = self.explainer.expected_value
            if isinstance(expected_value, list):
                expected_value = expected_value[1] if len(expected_value) > 1 else expected_value[0]
            
            # Create force plot
            force_plot = shap.force_plot(
                expected_value,
                shap_values[index],
                X.iloc[index],
                matplotlib=True,
                show=False
            )
            
            # Save to base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', bbox_inches='tight', dpi=100)
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.read()).decode()
            plt.close()
            
            return f"data:image/png;base64,{image_base64}"
        except Exception as e:
            print(f"Error generating force plot: {e}")
            return None
    
    def explain_prediction(self, model, X_sample: pd.DataFrame, feature_names: List[str]) -> Dict:
        """
        Explain a single prediction
        """
        try:
            shap_values = self.explainer.shap_values(X_sample)
            
            if isinstance(shap_values, list):
                shap_vals = shap_values[1] if len(shap_values) > 1 else shap_values[0]
            else:
                shap_vals = shap_values
            
            # Create explanation dictionary
            explanation = {}
            for i, feature in enumerate(feature_names):
                explanation[feature] = {
                    "value": float(X_sample.iloc[0, i]),
                    "shap_value": float(shap_vals[0][i]),
                    "impact": "positive" if shap_vals[0][i] > 0 else "negative"
                }
            
            # Sort by absolute SHAP value
            explanation = dict(sorted(explanation.items(), key=lambda x: abs(x[1]["shap_value"]), reverse=True))
            
            return explanation
        except Exception as e:
            return {"error": str(e)}