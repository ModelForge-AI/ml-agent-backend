import re
import json
from typing import Dict, List, Optional
from app.core.config import settings

# Try importing LLM clients
try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False


class PromptParser:
    """
    Advanced prompt parser using Groq (Llama 3.1 8B) with intelligent fallbacks
    Parses natural language prompts to extract ML task intent
    """
    
    def __init__(self):
        self.model_keywords = {
            "random_forest": ["random forest", "rf", "random tree", "forest"],
            "logistic_regression": ["logistic regression", "logit", "lr", "logistic"],
            "decision_tree": ["decision tree", "dt", "tree", "single tree"],
            "xgboost": ["xgboost", "xgb", "extreme gradient", "extreme gradient boosting"],
            "gradient_boosting": ["gradient boosting", "gbm", "gradient boost"],
            "svm": ["svm", "support vector", "support vector machine"],
            "knn": ["knn", "k-nearest", "k nearest neighbors", "nearest neighbors"],
            "naive_bayes": ["naive bayes", "nb", "gaussian naive bayes"]
        }
        
        self.task_keywords = {
            "classification": [
                "classify", "classification", "predict class", "categorize",
                "fraud detection", "spam detection", "binary classification",
                "multi-class", "multiclass", "predict category", "label"
            ],
            "regression": [
                "regression", "predict value", "forecast", "estimate",
                "predict number", "continuous", "predict price", "predict amount"
            ]
        }
        
        # Initialize LLM clients based on provider
        self.groq_client = None
        self.openai_client = None
        self._initialize_clients()
    
    def _initialize_clients(self):
        """Initialize LLM clients based on configuration"""
        if settings.LLM_PROVIDER == "groq" and GROQ_AVAILABLE:
            if settings.GROQ_API_KEY:
                try:
                    self.groq_client = Groq(api_key=settings.GROQ_API_KEY)
                except Exception as e:
                    print(f"Warning: Failed to initialize Groq client: {e}")
        
        if settings.LLM_PROVIDER == "openai" and OPENAI_AVAILABLE:
            if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.startswith("sk-"):
                try:
                    self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                except Exception as e:
                    print(f"Warning: Failed to initialize OpenAI client: {e}")
    
    async def parse_prompt(self, prompt: str) -> Dict:
        """
        Parse prompt using intelligent multi-stage approach:
        1. Try LLM (Groq/OpenAI) for intelligent parsing
        2. Fallback to enhanced rule-based parsing
        3. Merge results for best accuracy
        """
        prompt_lower = prompt.lower()
        
        # Stage 1: Rule-based extraction (fast, always works)
        rule_based_result = {
            "model_type": self._extract_model_type(prompt_lower),
            "task_type": self._extract_task_type(prompt_lower),
            "features": self._extract_features(prompt_lower),
            "confidence": "medium"
        }
        
        # Stage 2: Try LLM parsing (intelligent, may fail)
        llm_result = None
        if settings.LLM_PROVIDER == "groq" and self.groq_client:
            try:
                llm_result = await self._parse_with_groq(prompt)
                rule_based_result["confidence"] = "high"
            except Exception as e:
                print(f"Groq parsing failed, using rule-based: {e}")
        
        elif settings.LLM_PROVIDER == "openai" and self.openai_client:
            try:
                llm_result = await self._parse_with_openai(prompt)
                rule_based_result["confidence"] = "high"
            except Exception as e:
                print(f"OpenAI parsing failed, using rule-based: {e}")
        
        # Stage 3: Merge results (prefer LLM, validate with rules)
        if llm_result:
            final_result = self._merge_results(llm_result, rule_based_result)
        else:
            final_result = rule_based_result
        
        # Add metadata
        final_result["original_prompt"] = prompt
        final_result["parsing_method"] = "llm" if llm_result else "rule_based"
        
        return final_result
    
    async def _parse_with_groq(self, prompt: str) -> Dict:
        """
        Parse prompt using Groq (Llama 3.1 8B) - Fast and free
        Note: Groq client is synchronous, so we run it in executor
        """
        import asyncio
        
        system_prompt = """You are an expert ML assistant specialized in parsing natural language requests for machine learning tasks.

Your task is to extract structured information from user prompts:
1. model_type: The ML algorithm requested (must be one of: random_forest, logistic_regression, decision_tree, xgboost, gradient_boosting, svm, knn, naive_bayes)
2. task_type: Either "classification" or "regression"
3. features: List of requested features/analyses (e.g., feature_importance, shap, confusion_matrix, accuracy, precision, recall)

IMPORTANT RULES:
- model_type MUST be one of the exact values listed above (use underscores, lowercase)
- task_type MUST be either "classification" or "regression"
- If model type is unclear, default to "random_forest"
- If task type is unclear, default to "classification"
- features should be a list of strings

Respond ONLY with valid JSON in this exact format (no markdown, no code blocks):
{"model_type": "random_forest", "task_type": "classification", "features": ["feature_importance", "shap"]}"""
        
        try:
            # Run synchronous Groq client in executor (it's fast enough)
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,  # Low temperature for consistent parsing
                    max_tokens=300,
                    response_format={"type": "json_object"}  # Force JSON response
                )
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # Parse JSON response
            try:
                result = json.loads(result_text)
                # Validate and normalize
                return self._validate_llm_result(result)
            except json.JSONDecodeError as e:
                # Try to extract JSON from markdown code blocks
                json_match = re.search(r'\{[^{}]*\}', result_text)
                if json_match:
                    result = json.loads(json_match.group())
                    return self._validate_llm_result(result)
                raise ValueError(f"Invalid JSON response: {result_text[:100]}")
        
        except Exception as e:
            print(f"Groq API error: {e}")
            raise
    
    async def _parse_with_openai(self, prompt: str) -> Dict:
        """
        Parse prompt using OpenAI (fallback option)
        """
        system_prompt = """You are an expert ML assistant. Parse the user's request and extract:
1. model_type: which ML algorithm they want (random_forest, logistic_regression, decision_tree, xgboost, gradient_boosting, svm, knn, naive_bayes)
2. task_type: classification or regression
3. features: list of specific features they want (e.g., feature_importance, shap, confusion_matrix)

Respond ONLY with valid JSON in this exact format:
{"model_type": "random_forest", "task_type": "classification", "features": ["feature_importance", "shap"]}"""
        
        response = await self.openai_client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=200
        )
        
        result_text = response.choices[0].message.content.strip()
        
        try:
            result = json.loads(result_text)
            return self._validate_llm_result(result)
        except json.JSONDecodeError:
            return {}
    
    def _validate_llm_result(self, result: Dict) -> Dict:
        """
        Validate and normalize LLM parsing result
        """
        validated = {
            "model_type": "random_forest",
            "task_type": "classification",
            "features": []
        }
        
        # Validate model_type
        model_type = result.get("model_type", "").lower().replace(" ", "_")
        if model_type in self.model_keywords.keys():
            validated["model_type"] = model_type
        elif any(model_type in keywords for keywords in self.model_keywords.values()):
            # Find matching model
            for model, keywords in self.model_keywords.items():
                if any(kw in model_type for kw in keywords):
                    validated["model_type"] = model
                    break
        
        # Validate task_type
        task_type = result.get("task_type", "").lower()
        if task_type in ["classification", "regression"]:
            validated["task_type"] = task_type
        
        # Validate features
        features = result.get("features", [])
        if isinstance(features, list):
            validated["features"] = [str(f).lower() for f in features if f]
        
        return validated
    
    def _merge_results(self, llm_result: Dict, rule_result: Dict) -> Dict:
        """
        Intelligently merge LLM and rule-based results
        Prefer LLM but validate with rules
        """
        merged = {
            "model_type": llm_result.get("model_type") or rule_result.get("model_type"),
            "task_type": llm_result.get("task_type") or rule_result.get("task_type"),
            "features": list(set(
                llm_result.get("features", []) + rule_result.get("features", [])
            ))
        }
        
        # Final validation
        if merged["model_type"] not in self.model_keywords:
            merged["model_type"] = rule_result.get("model_type", "random_forest")
        
        if merged["task_type"] not in ["classification", "regression"]:
            merged["task_type"] = rule_result.get("task_type", "classification")
        
        return merged
    
    def _extract_model_type(self, prompt: str) -> str:
        """Enhanced model type extraction with better matching"""
        prompt_lower = prompt.lower()
        
        # Check for exact matches first
        for model, keywords in self.model_keywords.items():
            for keyword in keywords:
                if keyword in prompt_lower:
                    return model
        
        # Check for partial matches
        if "boost" in prompt_lower and "xgb" in prompt_lower:
            return "xgboost"
        if "boost" in prompt_lower:
            return "gradient_boosting"
        if "tree" in prompt_lower and "forest" not in prompt_lower:
            return "decision_tree"
        
        return "random_forest"  # Safe default
    
    def _extract_task_type(self, prompt: str) -> str:
        """Enhanced task type extraction"""
        prompt_lower = prompt.lower()
        
        # Strong indicators
        classification_strong = [
            "classify", "category", "label", "fraud", "spam",
            "binary", "multiclass", "multi-class"
        ]
        regression_strong = [
            "predict value", "predict number", "continuous",
            "price", "amount", "forecast", "estimate value"
        ]
        
        if any(indicator in prompt_lower for indicator in classification_strong):
            return "classification"
        if any(indicator in prompt_lower for indicator in regression_strong):
            return "regression"
        
        # Check keywords
        for task, keywords in self.task_keywords.items():
            if any(keyword in prompt_lower for keyword in keywords):
                return task
        
        return "classification"  # Default
    
    def _extract_features(self, prompt: str) -> List[str]:
        """Extract requested features from prompt"""
        features = []
        prompt_lower = prompt.lower()
        
        feature_mapping = {
            "feature_importance": ["feature importance", "important features", "feature ranking"],
            "shap": ["shap", "shapley", "explainability", "explain"],
            "confusion_matrix": ["confusion matrix", "confusion", "cm"],
            "accuracy": ["accuracy", "acc"],
            "precision": ["precision", "prec"],
            "recall": ["recall", "sensitivity"],
            "f1_score": ["f1", "f1 score", "f-score"],
            "roc_auc": ["roc", "auc", "roc curve", "auc curve"],
            "classification_report": ["classification report", "class report", "report"]
        }
        
        for feature, keywords in feature_mapping.items():
            if any(keyword in prompt_lower for keyword in keywords):
                features.append(feature)
        
        return features
