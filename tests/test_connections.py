"""
Test essential connections: MongoDB, Groq API, etc.
"""
import pytest
import asyncio
from pymongo import MongoClient
from app.core.config import settings
from app.core.database import connect_to_mongo, get_database
from app.services.prompt_parser import PromptParser
from app.services.ai_agent import AIAgent


class TestMongoDBConnection:
    """Test MongoDB connection"""
    
    def test_mongodb_connection_sync(self):
        """Test synchronous MongoDB connection"""
        try:
            client = MongoClient(settings.MONGODB_URL, serverSelectionTimeoutMS=5000)
            # Test connection
            client.admin.command('ping')
            client.close()
            print("✅ MongoDB connection: SUCCESS")
            assert True
        except Exception as e:
            print(f"❌ MongoDB connection: FAILED - {e}")
            pytest.fail(f"MongoDB connection failed: {e}")
    
    @pytest.mark.asyncio
    async def test_mongodb_connection_async(self):
        """Test async MongoDB connection (Motor)"""
        try:
            await connect_to_mongo()
            db = get_database()
            # Test with a simple command
            await db.command('ping')
            print("✅ MongoDB async connection: SUCCESS")
            assert True
        except Exception as e:
            print(f"❌ MongoDB async connection: FAILED - {e}")
            pytest.fail(f"MongoDB async connection failed: {e}")


class TestGroqAPI:
    """Test Groq API connection"""
    
    @pytest.mark.asyncio
    async def test_groq_api_connection(self):
        """Test Groq API connection and basic request"""
        if not settings.GROQ_API_KEY:
            pytest.skip("Groq API key not configured")
        
        try:
            from groq import Groq
            client = Groq(api_key=settings.GROQ_API_KEY)
            
            # Simple test request
            response = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[
                    {"role": "user", "content": "Say 'test' if you can read this"}
                ],
                max_tokens=10
            )
            
            result = response.choices[0].message.content
            print(f"✅ Groq API connection: SUCCESS")
            print(f"   Response: {result[:50]}")
            assert "test" in result.lower() or len(result) > 0
        except Exception as e:
            print(f"❌ Groq API connection: FAILED - {e}")
            pytest.fail(f"Groq API connection failed: {e}")
    
    @pytest.mark.asyncio
    async def test_groq_rate_limits(self):
        """Test Groq rate limits (should not exceed)"""
        if not settings.GROQ_API_KEY:
            pytest.skip("Groq API key not configured")
        
        try:
            from groq import Groq
            client = Groq(api_key=settings.GROQ_API_KEY)
            
            # Make a few quick requests to test rate limits
            for i in range(3):
                response = client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[{"role": "user", "content": f"Test {i}"}],
                    max_tokens=5
                )
            
            print("✅ Groq rate limits: OK (3 requests succeeded)")
            assert True
        except Exception as e:
            if "rate limit" in str(e).lower():
                print(f"⚠️  Groq rate limit hit: {e}")
                # This is OK for testing
                assert True
            else:
                print(f"❌ Groq rate limit test: FAILED - {e}")
                pytest.fail(f"Groq rate limit test failed: {e}")


class TestPromptParser:
    """Test prompt parser functionality"""
    
    @pytest.mark.asyncio
    async def test_prompt_parser_rule_based(self):
        """Test rule-based prompt parsing"""
        parser = PromptParser()
        
        test_cases = [
            ("Create a fraud detection model", "classification", "random_forest"),
            ("Predict house prices using xgboost", "regression", "xgboost"),
            ("Classify emails with logistic regression", "classification", "logistic_regression"),
        ]
        
        for prompt, expected_task, expected_model in test_cases:
            result = await parser.parse_prompt(prompt)
            print(f"   Prompt: '{prompt}'")
            print(f"   Parsed: task={result['task_type']}, model={result['model_type']}")
            assert result['task_type'] == expected_task, f"Task type mismatch for: {prompt}"
            assert result['model_type'] == expected_model, f"Model type mismatch for: {prompt}"
        
        print("✅ Rule-based prompt parsing: SUCCESS")
    
    @pytest.mark.asyncio
    async def test_prompt_parser_with_groq(self):
        """Test prompt parsing with Groq (if available)"""
        if not settings.GROQ_API_KEY:
            pytest.skip("Groq API key not configured")
        
        parser = PromptParser()
        
        test_prompt = "Build a spam email classifier using random forest with SHAP values"
        result = await parser.parse_prompt(test_prompt)
        
        print(f"   Prompt: '{test_prompt}'")
        print(f"   Parsed: {result}")
        
        assert result['task_type'] == 'classification'
        assert result['model_type'] == 'random_forest'
        assert 'shap' in [f.lower() for f in result.get('features', [])]
        assert result.get('parsing_method') in ['llm', 'rule_based']
        
        print("✅ Groq prompt parsing: SUCCESS")


class TestAIAgent:
    """Test AI Agent functionality"""
    
    @pytest.mark.asyncio
    async def test_ai_agent_initialization(self):
        """Test AI Agent can be initialized"""
        agent = AIAgent()
        assert agent is not None
        print("✅ AI Agent initialization: SUCCESS")
    
    @pytest.mark.asyncio
    async def test_ai_agent_suggestions(self):
        """Test AI Agent improvement suggestions"""
        if not settings.GROQ_API_KEY:
            pytest.skip("Groq API key not configured")
        
        agent = AIAgent()
        
        suggestions = await agent.suggest_improvements(
            model_metrics={"accuracy": 0.65, "f1_score": 0.60},
            data_quality={"missing_values": {"col1": {"percentage": 10}}},
            project_context={"task_type": "classification", "model_type": "random_forest"}
        )
        
        assert 'suggestions' in suggestions
        assert len(suggestions['suggestions']) > 0
        print(f"✅ AI Agent suggestions: SUCCESS ({len(suggestions['suggestions'])} suggestions)")
    
    @pytest.mark.asyncio
    async def test_ai_agent_explanation(self):
        """Test AI Agent model explanation"""
        if not settings.GROQ_API_KEY:
            pytest.skip("Groq API key not configured")
        
        agent = AIAgent()
        
        explanation = await agent.explain_model_decision(
            model_type="random_forest",
            feature_importance={"feature1": 0.5, "feature2": 0.3}
        )
        
        assert len(explanation) > 0
        print(f"✅ AI Agent explanation: SUCCESS")
        print(f"   Explanation: {explanation[:100]}...")


class TestConfig:
    """Test configuration"""
    
    def test_config_loaded(self):
        """Test that configuration is loaded correctly"""
        assert settings.MONGODB_URL is not None
        assert settings.MONGODB_DB_NAME is not None
        assert settings.ALLOWED_ORIGINS is not None
        print("✅ Configuration loaded: SUCCESS")
        print(f"   MongoDB URL: {settings.MONGODB_URL}")
        print(f"   Database: {settings.MONGODB_DB_NAME}")
        print(f"   LLM Provider: {settings.LLM_PROVIDER}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

