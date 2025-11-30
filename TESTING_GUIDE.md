# 🧪 Testing & Debugging Guide

## Quick Start

### Run All Tests
```bash
cd backend
python run_tests.py
```

### Run Individual Test Suites

1. **System Check** (Verify connections):
   ```bash
   python scripts/check_system.py
   ```

2. **Connection Tests**:
   ```bash
   pytest tests/test_connections.py -v
   ```

3. **Prompt Parser Tests**:
   ```bash
   pytest tests/test_prompt_parser.py -v
   ```

4. **API Endpoint Tests**:
   ```bash
   pytest tests/test_api_endpoints.py -v
   ```

5. **ML Pipeline Tests**:
   ```bash
   python scripts/test_ml_pipeline.py
   ```

## Test Files

### 1. `scripts/check_system.py`
**Purpose:** Verify all essential connections before starting

**Checks:**
- ✅ Python version
- ✅ Configuration loaded
- ✅ MongoDB connection (sync & async)
- ✅ Groq API connection
- ✅ Prompt parser functionality
- ✅ Required directories exist
- ✅ Python dependencies installed

**Usage:**
```bash
python scripts/check_system.py
```

### 2. `tests/test_connections.py`
**Purpose:** Test all external connections

**Tests:**
- MongoDB synchronous connection
- MongoDB asynchronous connection (Motor)
- Groq API connection
- Groq rate limits
- Configuration loading

### 3. `tests/test_prompt_parser.py`
**Purpose:** Test prompt parsing functionality

**Tests:**
- Simple classification/regression prompts
- Specific model extraction
- Feature extraction
- Complex real-world prompts
- Fallback behavior

### 4. `tests/test_api_endpoints.py`
**Purpose:** Test API endpoints

**Tests:**
- Health check endpoints
- Project CRUD operations
- Dataset listing
- Error handling

### 5. `scripts/test_ml_pipeline.py`
**Purpose:** Test ML pipeline components

**Tests:**
- Data quality report generation
- Data preprocessing
- Class imbalance detection
- Model training (single & multiple)
- Feature importance extraction
- SHAP values calculation
- Code generation

## Debugging Tools

### 1. Check System Status
```bash
python scripts/check_system.py
```

### 2. Test MongoDB Connection
```python
from pymongo import MongoClient
client = MongoClient("mongodb://localhost:27017")
client.admin.command('ping')
print("✅ MongoDB connected!")
```

### 3. Test Groq API
```python
from groq import Groq
from app.core.config import settings

client = Groq(api_key=settings.GROQ_API_KEY)
response = client.chat.completions.create(
    model=settings.GROQ_MODEL,
    messages=[{"role": "user", "content": "test"}],
    max_tokens=10
)
print(f"✅ Groq API working: {response.choices[0].message.content}")
```

### 4. Test Prompt Parser
```python
import asyncio
from app.services.prompt_parser import PromptParser

async def test():
    parser = PromptParser()
    result = await parser.parse_prompt("Create fraud detection model")
    print(result)

asyncio.run(test())
```

### 5. Test ML Pipeline
```bash
python scripts/test_ml_pipeline.py
```

## Common Issues & Solutions

### Issue: MongoDB Connection Failed
**Solution:**
1. Check MongoDB is running: `Get-Service MongoDB` (Windows)
2. Verify connection string in `.env`
3. Test connection: `mongosh mongodb://localhost:27017`

### Issue: Groq API Failed
**Solution:**
1. Check API key in `.env`
2. Verify key starts with `gsk_`
3. Check Groq dashboard for rate limits
4. System will fallback to rule-based parsing

### Issue: Tests Fail with Import Errors
**Solution:**
```bash
cd backend
pip install -r requirements.txt
```

### Issue: Async Tests Fail
**Solution:**
- Make sure you're using `pytest-asyncio`
- Check `pytest.ini` has `asyncio_mode = auto`

## Test Coverage

Run with coverage:
```bash
pytest --cov=app --cov-report=html
```

View coverage report:
```bash
# HTML report will be in htmlcov/index.html
```

## Pre-Flight Checklist

Before creating ML models, verify:

- [ ] System check passes: `python scripts/check_system.py`
- [ ] MongoDB connected and accessible
- [ ] Groq API working (or rule-based fallback works)
- [ ] Prompt parser extracts intent correctly
- [ ] ML pipeline tests pass
- [ ] API endpoints respond correctly

## Next Steps After Tests Pass

Once all tests pass:

1. ✅ System is ready
2. ✅ All connections working
3. ✅ ML pipeline functional
4. ✅ Ready to create real ML models!

Proceed with:
- Creating a project via API
- Uploading a dataset
- Training models
- Viewing results

---

**Run `python run_tests.py` to verify everything is working!**

