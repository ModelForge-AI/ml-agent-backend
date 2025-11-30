# 🐛 Debugging Tools & Quick Checks

## Quick Debug Commands

### 1. System Health Check
```bash
cd backend
.\venv\Scripts\activate
python scripts/check_system.py
```

**What it checks:**
- ✅ Python version
- ✅ Configuration
- ✅ MongoDB connection
- ✅ Groq API connection
- ✅ Prompt parser
- ✅ Dependencies

### 2. Test MongoDB Connection
```python
from pymongo import MongoClient
client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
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
print(f"✅ Groq working: {response.choices[0].message.content}")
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

## Common Debug Scenarios

### Scenario 1: Backend Won't Start
```bash
# Check system
python scripts/check_system.py

# Check MongoDB
mongosh mongodb://localhost:27017

# Check Python
python --version  # Should be 3.11+

# Check dependencies
pip list | findstr fastapi
```

### Scenario 2: API Endpoints Not Working
```bash
# Test health endpoint
curl http://localhost:8000/api/v1/health

# Test with pytest
pytest tests/test_api_endpoints.py -v
```

### Scenario 3: Prompt Parsing Issues
```bash
# Test prompt parser
pytest tests/test_prompt_parser.py -v

# Test specific prompt
python -c "
import asyncio
from app.services.prompt_parser import PromptParser
async def test():
    p = PromptParser()
    r = await p.parse_prompt('your prompt here')
    print(r)
asyncio.run(test())
"
```

### Scenario 4: ML Training Fails
```bash
# Test ML pipeline
python scripts/test_ml_pipeline.py

# Check data processor
python -c "
from app.services.data_processor import DataProcessor
import pandas as pd
dp = DataProcessor()
df = pd.DataFrame({'a': [1,2,3], 'b': [4,5,6]})
print(dp.generate_data_quality_report(df))
"
```

## Logging & Debug Mode

### Enable Debug Logging
In `backend/.env`:
```env
DEBUG=True
```

### View FastAPI Logs
When running backend, logs show:
- Request/response details
- Error stack traces
- Database queries

### MongoDB Logs
Check MongoDB logs:
- Windows: `C:\Program Files\MongoDB\Server\7.0\log\mongod.log`
- Or use MongoDB Compass to view operations

## Test Coverage

Run with coverage:
```bash
pytest --cov=app --cov-report=html
```

View report:
```bash
# Open htmlcov/index.html in browser
```

## Performance Debugging

### Check Response Times
```python
import time
start = time.time()
# Your code here
print(f"Time: {time.time() - start:.2f}s")
```

### Profile ML Training
```python
import cProfile
cProfile.run('your_training_function()')
```

## Network Debugging

### Test API from Command Line
```bash
# Health check
curl http://localhost:8000/api/v1/health

# Create project
curl -X POST http://localhost:8000/api/v1/projects/ \
  -H "Content-Type: application/json" \
  -d '{"name":"Test","prompt":"test prompt"}'
```

## Database Debugging

### Check Collections
```python
from app.core.database import get_database
import asyncio

async def check():
    db = get_database()
    collections = await db.list_collection_names()
    print(f"Collections: {collections}")
    
    # Count documents
    projects_count = await db.projects.count_documents({})
    print(f"Projects: {projects_count}")

asyncio.run(check())
```

## Quick Fixes

### Issue: Import Errors
```bash
pip install -r requirements.txt
```

### Issue: MongoDB Connection
```bash
# Start MongoDB
net start MongoDB  # Windows
# or
sudo systemctl start mongod  # Linux
```

### Issue: Port Already in Use
```bash
# Find process using port 8000
netstat -ano | findstr :8000  # Windows
# Kill process or change port in start.py
```

---

**Use `python scripts/check_system.py` first to diagnose issues!**

