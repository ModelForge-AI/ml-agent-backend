"""
Comprehensive tests for prompt parser
"""
import pytest
from app.services.prompt_parser import PromptParser


@pytest.mark.asyncio
class TestPromptParser:
    """Test prompt parser with various scenarios"""
    
    @pytest.fixture
    def parser(self):
        return PromptParser()
    
    async def test_simple_classification(self, parser):
        """Test simple classification prompt"""
        result = await parser.parse_prompt("Create a fraud detection model")
        assert result["task_type"] == "classification"
        assert result["model_type"] == "random_forest"
        print(f"✅ Simple classification: {result}")
    
    async def test_simple_regression(self, parser):
        """Test simple regression prompt"""
        result = await parser.parse_prompt("Predict house prices")
        assert result["task_type"] == "regression"
        print(f"✅ Simple regression: {result}")
    
    async def test_specific_model(self, parser):
        """Test prompts with specific models"""
        test_cases = [
            ("Use xgboost for classification", "xgboost", "classification"),
            ("Logistic regression model", "logistic_regression", "classification"),
            ("Random forest classifier", "random_forest", "classification"),
            ("Decision tree for regression", "decision_tree", "regression"),
        ]
        
        for prompt, expected_model, expected_task in test_cases:
            result = await parser.parse_prompt(prompt)
            assert result["model_type"] == expected_model, f"Failed for: {prompt}"
            assert result["task_type"] == expected_task, f"Failed for: {prompt}"
            print(f"✅ {expected_model} parsing: SUCCESS")
    
    async def test_feature_extraction(self, parser):
        """Test feature extraction from prompts"""
        test_cases = [
            ("Show SHAP values", ["shap"]),
            ("Feature importance analysis", ["feature_importance"]),
            ("Confusion matrix and accuracy", ["confusion_matrix", "accuracy"]),
            ("SHAP and feature importance", ["shap", "feature_importance"]),
        ]
        
        for prompt, expected_features in test_cases:
            result = await parser.parse_prompt(prompt)
            extracted_features = [f.lower() for f in result.get("features", [])]
            for expected in expected_features:
                assert expected.lower() in extracted_features, f"Missing {expected} in {prompt}"
            print(f"✅ Feature extraction for '{prompt}': {extracted_features}")
    
    async def test_complex_prompts(self, parser):
        """Test complex, real-world prompts"""
        complex_prompts = [
            "I need to build a machine learning model that can detect fraudulent credit card transactions. Use random forest algorithm and show me feature importance and SHAP values.",
            "Create a spam email classifier using logistic regression. I want to see confusion matrix and accuracy metrics.",
            "Predict customer churn using XGBoost. Show me which features are most important.",
        ]
        
        for prompt in complex_prompts:
            result = await parser.parse_prompt(prompt)
            assert result["task_type"] in ["classification", "regression"]
            assert result["model_type"] in ["random_forest", "logistic_regression", "xgboost"]
            assert "features" in result
            print(f"✅ Complex prompt parsed: {result['model_type']} for {result['task_type']}")
    
    async def test_fallback_behavior(self, parser):
        """Test that parser always returns valid result"""
        # Even with gibberish, should return defaults
        result = await parser.parse_prompt("asdfghjkl qwerty")
        assert result["task_type"] in ["classification", "regression"]
        assert result["model_type"] in parser.model_keywords.keys()
        assert "original_prompt" in result
        print("✅ Fallback behavior: SUCCESS")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

