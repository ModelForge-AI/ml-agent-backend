# 📋 Logging and Sentry Setup Summary

## ✅ Implementation Complete

Both **Structured Logging** and **Sentry Error Tracking** have been successfully implemented!

## 🎯 What Was Implemented

### 1. Structured Logging (`app/core/logging.py`)
- ✅ JSON-formatted logs for production
- ✅ Human-readable logs for development
- ✅ Automatic timestamp and context
- ✅ Support for extra fields and exception tracking

### 2. Sentry Error Tracking
- ✅ FastAPI integration
- ✅ AsyncIO integration
- ✅ Automatic error capture
- ✅ Performance monitoring
- ✅ Release tracking

### 3. Code Updates
- ✅ Replaced `print()` statements with proper logging
- ✅ Added logging to key files:
  - `app/main.py` - Application startup/shutdown
  - `app/core/database.py` - Database connections
  - `app/api/endpoints/ai_conversation.py` - AI conversation WebSocket
  - `app/api/endpoints/training_ws.py` - Training WebSocket

## 🚀 Quick Start

### Step 1: Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### Step 2: Configure Sentry (Optional)
1. Sign up at https://sentry.io (free)
2. Create a FastAPI project
3. Copy your DSN
4. Add to your `.env` file:
   ```env
   SENTRY_DSN=https://your-dsn-here
   ```

### Step 3: Start the Application
```bash
python start.py
```

You should see:
```
Sentry error tracking initialized  # (if DSN is configured)
Starting ML Agent Platform
Connected to MongoDB
```

## 📊 Log Formats

### Development Mode (DEBUG=True)
Human-readable logs:
```
2024-12-01 14:30:22 - ml_agent - INFO - Connected to MongoDB
```

### Production Mode (DEBUG=False)
JSON logs:
```json
{
  "timestamp": "2024-12-01T14:30:22.123456",
  "level": "INFO",
  "logger": "ml_agent",
  "message": "Connected to MongoDB",
  "module": "database",
  "function": "connect_to_mongo",
  "line": 12,
  "mongodb_url": "mongodb://localhost:27017",
  "database": "ml_agent_db"
}
```

## 🔍 Using Loggers in Your Code

### Basic Usage
```python
from app.core.logging import get_logger

logger = get_logger(__name__)

# Different log levels
logger.debug("Detailed debugging information")
logger.info("General information")
logger.warning("Warning message")
logger.error("Error occurred", exc_info=True)  # Include stack trace
logger.critical("Critical error!")
```

### With Extra Context
```python
logger.info(
    "User action completed",
    extra={
        "user_id": "123",
        "action": "upload_dataset",
        "dataset_id": "456",
        "file_size": 1024000
    }
)
```

### Error Logging
```python
try:
    # Your code
    pass
except Exception as e:
    logger.error(
        "Operation failed",
        extra={"operation": "train_model", "model_type": "xgboost"},
        exc_info=True  # Include full stack trace
    )
    raise
```

## 🎛️ Configuration

### Environment Variables

Create a `.env` file in `backend/` directory:

```env
# Application
DEBUG=True
ENVIRONMENT=development

# Sentry (optional)
SENTRY_DSN=https://your-dsn-here

# Database
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB_NAME=ml_agent_db
```

### Log Levels
Set via `DEBUG` in config:
- `DEBUG=True`: Log level = DEBUG (all logs)
- `DEBUG=False`: Log level = INFO (production)

## 📈 What Gets Logged

### Application Events
- ✅ Startup and shutdown
- ✅ Database connections
- ✅ WebSocket connections
- ✅ Request handling
- ✅ Training progress
- ✅ AI conversations

### Error Tracking (Sentry)
- ✅ Unhandled exceptions
- ✅ HTTP errors (500, 404, etc.)
- ✅ WebSocket errors
- ✅ Database errors
- ✅ Performance issues

## 🔧 Customization

### Change Log Format
Edit `app/core/logging.py`:
```python
# Use JSON in production
use_json=not settings.DEBUG
```

### Adjust Sentry Sample Rates
Edit `app/main.py`:
```python
traces_sample_rate=1.0 if settings.DEBUG else 0.1  # 100% dev, 10% prod
profiles_sample_rate=1.0 if settings.DEBUG else 0.1
```

### Filter Logs
Add filters in `app/core/logging.py`:
```python
class SensitiveDataFilter(logging.Filter):
    def filter(self, record):
        # Remove sensitive data
        if hasattr(record, 'password'):
            record.password = "***"
        return True
```

## 📝 Example Logs

### WebSocket Connection
```json
{
  "timestamp": "2024-12-01T14:30:22.123456",
  "level": "INFO",
  "logger": "ml_agent.api.endpoints.ai_conversation",
  "message": "WebSocket connection accepted",
  "session_id": "abc123"
}
```

### Training Started
```json
{
  "timestamp": "2024-12-01T14:30:25.789012",
  "level": "INFO",
  "logger": "ml_agent.api.endpoints.training_ws",
  "message": "Starting training automatically",
  "project_id": "507f1f77bcf86cd799439011",
  "dataset_id": "507f1f77bcf86cd799439012",
  "model_type": "xgboost",
  "target_column": "price"
}
```

### Error with Context
```json
{
  "timestamp": "2024-12-01T14:30:30.456789",
  "level": "ERROR",
  "logger": "ml_agent.api.endpoints.training_ws",
  "message": "Training error",
  "project_id": "507f1f77bcf86cd799439011",
  "error": "ValueError: Invalid target column",
  "exception": "Traceback (most recent call last):\n..."
}
```

## ✅ Benefits

### Structured Logging
- 🔍 Easy to search and filter
- 📊 Ready for log aggregation tools (ELK, Datadog, etc.)
- 🎯 Better debugging with context
- 📈 Performance monitoring

### Sentry
- 🚨 Real-time error alerts
- 📊 Error frequency and trends
- 🔍 Full stack traces with context
- ⚡ Performance insights
- 📦 Release tracking

## 🐛 Troubleshooting

### Logs Not Appearing
1. Check `DEBUG` setting in config
2. Verify logger level matches log level
3. Check console output

### Sentry Not Working
1. Verify `SENTRY_DSN` is set correctly
2. Check internet connection
3. Verify DSN is valid in Sentry dashboard
4. Check backend logs for Sentry initialization

### Too Many Logs
- Adjust log level to INFO or WARNING
- Filter out debug logs in production
- Reduce Sentry sample rates

## 📚 Next Steps

1. ✅ Set up Sentry account and configure DSN
2. ✅ Configure log aggregation (optional)
3. ✅ Set up Sentry alerts (email/Slack)
4. ✅ Add more context to logs as needed
5. ✅ Monitor logs and errors in production

## 🔗 Resources

- [Sentry Setup Guide](./SENTRY_SETUP.md)
- [Python Logging Documentation](https://docs.python.org/3/library/logging.html)
- [Sentry Python SDK](https://docs.sentry.io/platforms/python/)

