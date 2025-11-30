# 🚀 Groq (Llama 3.1 8B) Setup Guide

## Quick Setup

### 1. Get Groq API Key

1. Go to: https://console.groq.com/
2. Sign up (free, no credit card required)
3. Navigate to API Keys section
4. Create a new API key
5. Copy the key (starts with `gsk_...`)

### 2. Update `.env` File

Add to `backend/.env`:

```env
# LLM Provider (use groq for free Llama 3.1 8B)
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_your_api_key_here
GROQ_MODEL=llama-3.1-8b-instant

# Optional: Keep OpenAI as fallback
OPENAI_API_KEY=
OPENAI_MODEL=gpt-3.5-turbo
```

### 3. Install Dependencies

```bash
cd backend
pip install groq
```

Or if using requirements.txt:
```bash
pip install -r requirements.txt
```

### 4. Test the Setup

```python
# Test script
from app.services.prompt_parser import PromptParser

parser = PromptParser()
result = await parser.parse_prompt("Create a fraud detection model using random forest")
print(result)
```

## Features

### ✅ What's Implemented

1. **Intelligent Prompt Parsing**
   - Uses Groq Llama 3.1 8B for understanding
   - Extracts model type, task type, and features
   - Falls back to rule-based if API fails

2. **AI Agent Service**
   - Model improvement suggestions
   - Human-readable explanations
   - Project description generation

3. **Robust Error Handling**
   - Automatic fallback to rule-based parsing
   - Validates LLM responses
   - Handles API failures gracefully

### 📊 Groq Limits (Free Tier)

- **14,400 requests/day** - More than enough for MVP
- **6,000 tokens/minute** - Very fast
- **No credit card required**
- **Llama 3.1 8B** - Fast and capable

## Usage Examples

### Example 1: Simple Prompt
```
"Create a fraud detection model"
```
**Parsed:**
- Model: `random_forest` (default)
- Task: `classification` (fraud detection)
- Features: `[]`

### Example 2: Detailed Prompt
```
"Build a spam email classifier using logistic regression with SHAP values and feature importance"
```
**Parsed:**
- Model: `logistic_regression`
- Task: `classification`
- Features: `["shap", "feature_importance"]`

### Example 3: Complex Prompt
```
"I need to predict house prices using XGBoost. Show me confusion matrix and accuracy metrics."
```
**Parsed:**
- Model: `xgboost`
- Task: `regression` (predict prices)
- Features: `["confusion_matrix", "accuracy"]`

## API Integration

The prompt parser is automatically used when creating projects:

```python
# In your API endpoint
parser = PromptParser()
parsed = await parser.parse_prompt(user_prompt)

# Returns:
{
    "model_type": "random_forest",
    "task_type": "classification",
    "features": ["shap", "feature_importance"],
    "confidence": "high",
    "parsing_method": "llm"
}
```

## Troubleshooting

### Issue: "Failed to initialize Groq client"
**Solution:** Check your API key in `.env` file

### Issue: "Groq parsing failed"
**Solution:** System automatically falls back to rule-based parsing

### Issue: "Invalid JSON response"
**Solution:** The parser validates and normalizes responses automatically

### Issue: Rate limit exceeded
**Solution:** 
- Free tier: 14,400 requests/day (very generous)
- If exceeded, falls back to rule-based parsing

## Advanced Configuration

### Switch to OpenAI (if needed)
```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-key
```

### Use Rule-Based Only
```env
LLM_PROVIDER=rule_based
```

## Performance

- **Groq Response Time:** ~200-500ms (very fast)
- **Rule-Based Fallback:** <10ms (instant)
- **Total Parsing Time:** Usually <1 second

## Best Practices

1. **Always have fallback:** Rule-based parsing ensures it always works
2. **Monitor usage:** Check Groq dashboard for usage stats
3. **Cache results:** Consider caching parsed results for repeated prompts
4. **Validate responses:** The parser validates all LLM responses

## Cost

- **Groq:** $0 (Free tier)
- **OpenAI:** ~$0.0015 per 1K tokens (if used)
- **Total:** $0 for MVP! 🎉

---

**You're all set! The AI agent is now powered by Groq Llama 3.1 8B.**

