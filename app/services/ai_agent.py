"""
AI Agent Service - Enhanced intelligent agent for ML platform
Uses Groq (Llama 3.1 8B) for advanced reasoning and suggestions
"""
import json
from typing import Dict, List, Optional
from datetime import datetime
from app.core.config import settings

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False


class AIAgent:
    """
    AI Agent for providing intelligent suggestions and assistance
    Uses Groq Llama 3.1 8B for fast, free AI capabilities
    """
    
    def __init__(self):
        self.groq_client = None
        if GROQ_AVAILABLE and settings.GROQ_API_KEY:
            try:
                self.groq_client = Groq(api_key=settings.GROQ_API_KEY)
            except Exception as e:
                print(f"Warning: Failed to initialize Groq client for AI Agent: {e}")
    
    async def explain_training_step(
        self,
        step: str,
        context: Dict,
        progress: Optional[int] = None
    ) -> str:
        """
        Explain what the AI agent is doing during training
        
        Args:
            step: Current training step (e.g., "loading_data", "preprocessing", "training", etc.)
            context: Context about the training (model_type, task_type, dataset_info, etc.)
            progress: Optional progress percentage (0-100)
        """
        if not self.groq_client:
            return self._default_step_explanation(step, context)
        
        model_type = context.get("model_type", "model")
        task_type = context.get("task_type", "classification")
        dataset_rows = context.get("dataset_rows", "unknown")
        dataset_features = context.get("dataset_features", "unknown")
        
        step_descriptions = {
            "loading_data": f"Loading the dataset with {dataset_rows} rows and {dataset_features} features",
            "preprocessing": "Cleaning and preparing the data for training",
            "splitting_data": "Dividing the dataset into training and testing sets",
            "training": f"Training the {model_type} model on the training data",
            "evaluating": "Calculating model performance metrics",
            "calculating_shap": "Computing SHAP values for model explainability",
            "generating_code": "Creating reusable code for your model",
            "saving_model": "Saving the trained model for future use",
            "complete": "Training completed successfully!"
        }
        
        system_prompt = """You are an AI assistant explaining machine learning training steps in a friendly, educational way.
Keep explanations concise (1-2 sentences) and explain WHY each step is important.
Use simple language that anyone can understand."""
        
        base_description = step_descriptions.get(step, f"Processing {step} step")
        progress_text = f" ({progress}% complete)" if progress is not None else ""
        
        user_prompt = f"""I'm currently at the "{step}" step of training a {model_type} model for {task_type}.

Context:
- Model: {model_type}
- Task: {task_type}
- Dataset: {dataset_rows} rows, {dataset_features} features
- Progress: {progress_text if progress else "in progress"}

Current step: {base_description}

Explain what's happening in this step and why it's important. Be concise and friendly (1-2 sentences max)."""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.5,
                    max_tokens=150
                )
            )
            
            explanation = response.choices[0].message.content.strip()
            return explanation
        
        except Exception as e:
            print(f"AI Agent explanation error: {e}")
            return self._default_step_explanation(step, context)
    
    def _default_step_explanation(self, step: str, context: Dict) -> str:
        """Fallback explanations when AI is unavailable"""
        model_type = context.get("model_type", "model")
        task_type = context.get("task_type", "classification")
        
        explanations = {
            "loading_data": f"Loading your dataset and preparing it for {model_type} training.",
            "preprocessing": "Cleaning the data by handling missing values, encoding categorical variables, and scaling features to ensure optimal model performance.",
            "splitting_data": f"Splitting your dataset into training and testing sets. This allows us to train the model on one portion and validate its performance on unseen data.",
            "training": f"Training the {model_type} model on your data. This is where the model learns patterns from your dataset to make accurate predictions.",
            "evaluating": f"Evaluating the model's performance using appropriate metrics for {task_type}. This tells us how well the model will perform on new data.",
            "calculating_shap": "Computing SHAP (SHapley Additive exPlanations) values to understand which features are most important for the model's predictions.",
            "generating_code": "Creating reusable Python code so you can easily reproduce this model or integrate it into other applications.",
            "saving_model": "Saving the trained model to disk so you can use it later for making predictions on new data.",
            "complete": f"Training completed! Your {model_type} model is ready to make predictions."
        }
        
        return explanations.get(step, f"Processing {step} step...")
    
    async def suggest_improvements(
        self,
        model_metrics: Dict,
        data_quality: Dict,
        project_context: Dict
    ) -> Dict:
        """
        Suggest improvements based on model performance and data quality
        Diagnoses common ML issues: overfitting, underfitting, class imbalance, data quality, etc.
        """
        if not self.groq_client:
            return self._default_suggestions(model_metrics, data_quality, project_context)
        
        task_type = project_context.get('task_type', 'classification')
        
        # Build comprehensive metrics string
        metrics_str = "Model Performance:\n"
        if task_type == "classification":
            metrics_str += f"- Accuracy: {model_metrics.get('accuracy', 'N/A')}\n"
            metrics_str += f"- Precision: {model_metrics.get('precision', 'N/A')}\n"
            metrics_str += f"- Recall: {model_metrics.get('recall', 'N/A')}\n"
            metrics_str += f"- F1 Score: {model_metrics.get('f1_score', 'N/A')}\n"
        else:  # regression
            metrics_str += f"- R² Score: {model_metrics.get('r2_score', 'N/A')}\n"
            metrics_str += f"- MAE: {model_metrics.get('mean_absolute_error', 'N/A')}\n"
            metrics_str += f"- RMSE: {model_metrics.get('root_mean_squared_error', 'N/A')}\n"
        
        # Build data quality string
        data_quality_str = "Data Quality Issues:\n"
        missing_values = data_quality.get('missing_values', {})
        if missing_values:
            missing_count = len(missing_values)
            missing_percentage = sum(v.get('percentage', 0) for v in missing_values.values()) / len(missing_values) if missing_values else 0
            data_quality_str += f"- Missing Values: {missing_count} columns with missing data (avg {missing_percentage:.1f}%)\n"
        else:
            data_quality_str += "- Missing Values: None detected\n"
        
        outliers = data_quality.get('outliers', {})
        if outliers:
            data_quality_str += f"- Outliers: {len(outliers)} columns have outliers\n"
        
        class_balance = data_quality.get('class_balance')
        if class_balance:
            data_quality_str += f"- Class Imbalance: {class_balance}\n"
        
        duplicates = data_quality.get('duplicates', 0)
        if duplicates > 0:
            data_quality_str += f"- Duplicate Rows: {duplicates}\n"
        
        prompt = f"""You are an expert ML consultant. Analyze this ML project and diagnose performance issues.

{metrics_str}

{data_quality_str}

Project Context:
- Task Type: {task_type}
- Model Type: {project_context.get('model_type', 'N/A')}
- Dataset Size: {project_context.get('dataset_rows', 'N/A')} rows, {project_context.get('dataset_features', 'N/A')} features
- Train/Test Split: {project_context.get('train_size', 'N/A')}/{project_context.get('test_size', 'N/A')}

DIAGNOSTIC TASKS:
1. Detect overfitting (high train accuracy, low test accuracy)
2. Detect underfitting (both accuracies low)
3. Identify class imbalance issues
4. Identify data quality problems
5. Suggest specific model improvements
6. Recommend hyperparameter tuning
7. Suggest feature engineering opportunities

Provide 3-5 specific, actionable suggestions with priority levels.
Respond in JSON format:
{{
    "suggestions": [
        {{
            "title": "Suggestion title",
            "description": "Detailed explanation",
            "priority": "high|medium|low",
            "action": "Specific action to take"
        }}
    ],
    "summary": "Brief summary of main issues"
}}"""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": "You are an expert ML consultant. Provide actionable, specific suggestions in JSON format."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=500,
                    response_format={"type": "json_object"}
                )
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
        
        except Exception as e:
            print(f"AI Agent suggestion error: {e}")
            return self._default_suggestions(model_metrics, data_quality)
    
    async def explain_model_decision(
        self,
        model_type: str,
        feature_importance: Dict,
        prediction: Optional[float] = None
    ) -> str:
        """
        Generate human-readable explanation of model decision
        """
        if not self.groq_client:
            return self._default_explanation(model_type, feature_importance)
        
        top_features = dict(list(feature_importance.items())[:5])
        
        prompt = f"""Explain how this {model_type} model makes predictions in simple, non-technical language.

Top Important Features:
{json.dumps(top_features, indent=2)}

Prediction: {prediction if prediction is not None else 'N/A'}

Provide a 2-3 sentence explanation that a non-technical person can understand."""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": "You are a data science educator. Explain ML concepts in simple, clear language."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.5,
                    max_tokens=200
                )
            )
            
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            print(f"AI Agent explanation error: {e}")
            return self._default_explanation(model_type, feature_importance)
    
    async def generate_project_description(self, prompt: str, parsed_intent: Dict) -> str:
        """
        Generate a professional project description from user prompt
        """
        if not self.groq_client:
            return f"ML project using {parsed_intent.get('model_type', 'random forest')} for {parsed_intent.get('task_type', 'classification')}"
        
        system_prompt = """You are a technical writer. Create a concise, professional project description for an ML platform."""
        
        user_prompt = f"""User's original request: "{prompt}"

Extracted intent:
- Model: {parsed_intent.get('model_type')}
- Task: {parsed_intent.get('task_type')}
- Features: {', '.join(parsed_intent.get('features', []))}

Generate a 2-3 sentence professional project description."""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.7,
                    max_tokens=150
                )
            )
            
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            print(f"AI Agent description error: {e}")
            return f"ML project using {parsed_intent.get('model_type', 'random forest')} for {parsed_intent.get('task_type', 'classification')}"
    
    def _default_suggestions(self, model_metrics: Dict, data_quality: Dict, project_context: Dict = None) -> Dict:
        """Fallback suggestions when AI is unavailable - uses rule-based diagnosis"""
        suggestions = []
        project_context = project_context or {}
        task_type = project_context.get('task_type', 'classification')
        
        # Classification diagnostics
        if task_type == "classification":
            accuracy = model_metrics.get('accuracy', 0)
            precision = model_metrics.get('precision', 0)
            recall = model_metrics.get('recall', 0)
            f1_score = model_metrics.get('f1_score', 0)
            
            # Low accuracy
            if accuracy < 0.7:
                suggestions.append({
                    "title": "Low Accuracy Detected",
                    "description": f"Model accuracy is {accuracy:.2%}, which may be too low for your use case.",
                    "priority": "high",
                    "action": "Try ensemble methods (XGBoost), feature engineering, or hyperparameter tuning",
                    "specific_recommendations": [
                        "Try XGBoost or Random Forest with more estimators",
                        "Perform feature engineering (create domain-specific features)",
                        "Use hyperparameter tuning (GridSearchCV or RandomizedSearchCV)"
                    ]
                })
            
            # Precision-Recall imbalance
            if precision > 0 and recall > 0:
                if precision > recall * 1.5:
                    suggestions.append({
                        "title": "High Precision, Low Recall",
                        "description": f"Model is conservative (precision {precision:.2%} vs recall {recall:.2%}). It misses many positive cases.",
                        "priority": "medium",
                        "action": "Adjust decision threshold or use class_weight='balanced'",
                        "specific_recommendations": [
                            "Lower the prediction threshold to increase recall",
                            "Use class_weight='balanced' during training",
                            "Consider precision-recall curve analysis"
                        ]
                    })
                elif recall > precision * 1.5:
                    suggestions.append({
                        "title": "High Recall, Low Precision",
                        "description": f"Model is too aggressive (recall {recall:.2%} vs precision {precision:.2%}). It has many false positives.",
                        "priority": "medium",
                        "action": "Increase prediction threshold or improve feature quality",
                        "specific_recommendations": [
                            "Raise the prediction threshold to increase precision",
                            "Improve feature quality or add more discriminative features",
                            "Consider using a more conservative model"
                        ]
                    })
            
            # Low F1 score
            if f1_score < 0.6:
                suggestions.append({
                    "title": "Low F1 Score",
                    "description": f"F1 score is {f1_score:.2%}, indicating poor balance between precision and recall.",
                    "priority": "high",
                    "action": "Focus on improving both precision and recall through better features or model selection",
                    "specific_recommendations": [
                        "Try XGBoost or ensemble methods",
                        "Check for class imbalance issues",
                        "Review feature importance and engineer better features"
                    ]
                })
        
        # Regression diagnostics
        else:
            r2_score = model_metrics.get('r2_score', 0)
            mae = model_metrics.get('mean_absolute_error', None)
            
            if r2_score < 0.5:
                suggestions.append({
                    "title": "Low R² Score",
                    "description": f"R² score is {r2_score:.2%}, meaning the model explains less than 50% of variance.",
                    "priority": "high",
                    "action": "Try more complex models or feature engineering",
                    "specific_recommendations": [
                        "Use XGBoost or Gradient Boosting for non-linear relationships",
                        "Perform feature engineering (polynomial features, interactions)",
                        "Check if target variable has non-linear relationships with features"
                    ]
                })
        
        # Data quality issues
        missing_values = data_quality.get('missing_values', {})
        if missing_values:
            missing_cols = len(missing_values)
            avg_missing = sum(v.get('percentage', 0) for v in missing_values.values()) / missing_cols if missing_cols > 0 else 0
            if avg_missing > 20:
                suggestions.append({
                    "title": "High Missing Values",
                    "description": f"{missing_cols} columns have an average of {avg_missing:.1f}% missing values.",
                    "priority": "high",
                    "action": "Use advanced imputation (KNN, iterative imputer) or collect more complete data",
                    "specific_recommendations": [
                        "Use sklearn.impute.IterativeImputer for better imputation",
                        "Or use KNNImputer for feature-aware imputation",
                        "Review data collection process to reduce missing values"
                    ]
                })
        
        outliers = data_quality.get('outliers', {})
        if outliers and len(outliers) > 0:
            suggestions.append({
                "title": "Outliers Detected",
                "description": f"{len(outliers)} columns contain outliers that may skew model performance.",
                "priority": "medium",
                "action": "Consider outlier treatment (capping, removal, or robust models)",
                "specific_recommendations": [
                    "Use RobustScaler for outlier-resistant scaling",
                    "Or cap outliers at 3 standard deviations",
                    "Consider models robust to outliers (Random Forest, XGBoost)"
                ]
            })
        
        class_balance = data_quality.get('class_balance')
        if class_balance and isinstance(class_balance, dict):
            # Check if imbalanced (ratio > 10:1)
            class_counts = class_balance.get('class_counts', {})
            if len(class_counts) >= 2:
                counts = list(class_counts.values())
                max_count = max(counts)
                min_count = min(counts)
                if max_count > min_count * 10:
                    suggestions.append({
                        "title": "Severe Class Imbalance",
                        "description": f"Class ratio is {max_count}:{min_count} ({max_count/min_count:.1f}:1). Model may favor majority class.",
                        "priority": "high",
                        "action": "Use class_weight='balanced', SMOTE, or stratified sampling",
                        "specific_recommendations": [
                            "Retrain with class_weight='balanced' parameter",
                            "Use SMOTE (Synthetic Minority Oversampling)",
                            "Use stratified cross-validation for evaluation"
                        ]
                    })
        
        # Default suggestion if no issues found
        if not suggestions:
            suggestions.append({
                "title": "Model Performance Looks Good",
                "description": "Your model metrics are satisfactory. Consider fine-tuning for even better results.",
                "priority": "low",
                "action": "Experiment with hyperparameter tuning or ensemble methods",
                "specific_recommendations": [
                    "Try hyperparameter tuning with GridSearchCV",
                    "Experiment with ensemble methods",
                    "Perform cross-validation for more reliable metrics"
                ]
            })
        
        return {
            "suggestions": suggestions,
            "summary": f"Found {len(suggestions)} potential improvement areas. Review suggestions above for specific actions.",
            "diagnosis_time": datetime.utcnow().isoformat()
        }
    
    def _default_explanation(self, model_type: str, feature_importance: Dict) -> str:
        """Fallback explanation when AI is unavailable"""
        top_feature = list(feature_importance.keys())[0] if feature_importance else "features"
        return f"This {model_type} model makes predictions based on the importance of features, with {top_feature} being the most influential factor."
    
    async def recommend_model(self, prompt: str, task_type: str, dataset_info: Optional[Dict] = None) -> Dict:
        """
        Recommend the best ML model for a given prompt and task type
        
        Returns:
        {
            "recommended_model": "xgboost",
            "alternative_models": ["random_forest", "gradient_boosting"],
            "reason": "Explanation of why this model is recommended",
            "confidence": "high|medium|low"
        }
        """
        if not self.groq_client:
            return self._default_model_recommendation(prompt, task_type)
        
        # Available models per task type
        classification_models = ["random_forest", "logistic_regression", "xgboost", "gradient_boosting", "decision_tree"]
        regression_models = ["random_forest", "xgboost", "linear_regression", "gradient_boosting", "decision_tree"]
        
        available_models = classification_models if task_type == "classification" else regression_models
        
        dataset_context = ""
        if dataset_info:
            dataset_context = f"""
Dataset Information:
- Rows: {dataset_info.get('rows', 'unknown')}
- Columns: {dataset_info.get('columns', 'unknown')}
- Missing Values: {dataset_info.get('missing_percentage', 0):.1f}%
- Estimated Size: {'Small' if dataset_info.get('rows', 0) < 1000 else 'Medium' if dataset_info.get('rows', 0) < 10000 else 'Large'}
"""
        
        system_prompt = """You are an expert ML consultant. Recommend the best machine learning model for the user's task.
Analyze the prompt, task type, and dataset characteristics to provide the best recommendation.

Consider:
- Task complexity and requirements
- Dataset size and characteristics
- Model interpretability needs
- Performance vs speed tradeoffs
- Common best practices for the task type

Available models for classification: random_forest, logistic_regression, xgboost, gradient_boosting, decision_tree
Available models for regression: random_forest, xgboost, linear_regression, gradient_boosting, decision_tree

Respond in JSON format:
{
    "recommended_model": "model_name",
    "alternative_models": ["model1", "model2"],
    "reason": "Clear explanation of why this model is recommended (2-3 sentences)",
    "confidence": "high|medium|low"
}"""
        
        user_prompt = f"""User's ML Task Request:
"{prompt}"

Task Type: {task_type}
{dataset_context}

Recommend the best model for this task and explain why."""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.1,  # Lower temperature for more deterministic results
                    max_tokens=300,
                    response_format={"type": "json_object"}
                )
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Validate recommended model is available
            if result.get("recommended_model") not in available_models:
                result["recommended_model"] = available_models[0]
            
            # Validate alternatives
            validated_alternatives = [
                m for m in result.get("alternative_models", []) 
                if m in available_models and m != result.get("recommended_model")
            ]
            result["alternative_models"] = validated_alternatives[:2]  # Max 2 alternatives
            
            return result
        
        except Exception as e:
            print(f"AI model recommendation error: {e}")
            return self._default_model_recommendation(prompt, task_type)
    
    def _default_model_recommendation(self, prompt: str, task_type: str) -> Dict:
        """Fallback recommendation when AI is unavailable"""
        prompt_lower = prompt.lower()
        
        if task_type == "classification":
            # Check for specific model mentions
            if "xgboost" in prompt_lower or "xgb" in prompt_lower:
                return {
                    "recommended_model": "xgboost",
                    "alternative_models": ["random_forest", "gradient_boosting"],
                    "reason": "XGBoost is excellent for classification tasks with strong performance and feature importance analysis.",
                    "confidence": "high"
                }
            elif "random forest" in prompt_lower or "rf" in prompt_lower:
                return {
                    "recommended_model": "random_forest",
                    "alternative_models": ["xgboost", "gradient_boosting"],
                    "reason": "Random Forest provides good balance of accuracy and interpretability for classification.",
                    "confidence": "high"
                }
            else:
                return {
                    "recommended_model": "xgboost",
                    "alternative_models": ["random_forest", "logistic_regression"],
                    "reason": "XGBoost is generally the best choice for classification tasks, offering strong performance and robustness.",
                    "confidence": "medium"
                }
        else:  # regression
            if "xgboost" in prompt_lower or "xgb" in prompt_lower:
                return {
                    "recommended_model": "xgboost",
                    "alternative_models": ["random_forest", "gradient_boosting"],
                    "reason": "XGBoost excels at regression tasks, especially with non-linear relationships.",
                    "confidence": "high"
                }
            elif "linear" in prompt_lower:
                return {
                    "recommended_model": "linear_regression",
                    "alternative_models": ["xgboost", "random_forest"],
                    "reason": "Linear regression is simple and interpretable for regression tasks with linear relationships.",
                    "confidence": "high"
                }
            else:
                return {
                    "recommended_model": "xgboost",
                    "alternative_models": ["random_forest", "linear_regression"],
                    "reason": "XGBoost is recommended for regression tasks due to its strong performance and ability to handle complex patterns.",
                    "confidence": "medium"
                }
