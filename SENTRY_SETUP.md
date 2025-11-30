# 🔧 Sentry Error Tracking Setup Guide

## Overview
Sentry provides real-time error tracking, performance monitoring, and release tracking for your application. This guide will help you set it up.

## Prerequisites
- A free Sentry account (sign up at https://sentry.io)

## Step 1: Create a Sentry Account
1. Go to https://sentry.io/signup/
2. Sign up with your email or GitHub account
3. Create a new organization (or use an existing one)

## Step 2: Create a New Project
1. In your Sentry dashboard, click "Create Project"
2. Select **"FastAPI"** as your platform
3. Give your project a name (e.g., "ML Agent Platform")
4. Click "Create Project"

## Step 3: Get Your DSN
1. After creating the project, you'll see your **DSN** (Data Source Name)
2. It looks like: `https://xxxxxxxxxxxxxxxxxxxxxxx@xxxxx.ingest.sentry.io/xxxxx`
3. Copy this DSN

## Step 4: Configure in Your Application

### Option A: Using Environment Variable (Recommended)
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Open `.env` and add your Sentry DSN:
   ```env
   SENTRY_DSN=https://xxxxxxxxxxxxxxxxxxxxxxx@xxxxx.ingest.sentry.io/xxxxx
   ```

### Option B: Direct Configuration (Not Recommended for Production)
Edit `backend/app/core/config.py`:
```python
SENTRY_DSN: str = "https://your-dsn-here"
```

## Step 5: Install Dependencies
The dependencies are already in `requirements.txt`. Install them:
```bash
cd backend
pip install -r requirements.txt
```

## Step 6: Verify Setup
1. Start your backend:
   ```bash
   python start.py
   ```

2. Check the logs - you should see:
   ```
   Sentry error tracking initialized
   ```

3. Test error tracking by triggering an error in your application

4. Go to your Sentry dashboard - you should see the error appear in real-time!

## Features

### ✅ What Sentry Tracks:
- **Errors**: All exceptions and errors in your application
- **Performance**: Slow API endpoints and database queries
- **Releases**: Track which version of your code caused an error
- **Context**: Request data, user info, breadcrumbs, and more

### 📊 What You Get:
- Real-time error alerts (email, Slack, etc.)
- Stack traces with code context
- Error frequency and trends
- Performance insights
- Release tracking

## Configuration Options

In `backend/app/main.py`, you can customize Sentry:

```python
sentry_sdk.init(
    dsn=settings.SENTRY_DSN,
    integrations=[
        FastApiIntegration(transaction_style="endpoint"),
        AsyncioIntegration(),
        LoggingIntegration(level=logging.INFO, event_level=logging.ERROR),
    ],
    traces_sample_rate=1.0 if settings.DEBUG else 0.1,  # Performance monitoring
    profiles_sample_rate=1.0 if settings.DEBUG else 0.1,  # Profiling
    environment=settings.ENVIRONMENT,  # development, staging, production
    debug=settings.DEBUG,  # Enable debug mode
)
```

### Sample Rates:
- `traces_sample_rate`: Percentage of transactions to trace (0.0 to 1.0)
  - Development: 1.0 (100% - trace everything)
  - Production: 0.1 (10% - sample for performance)
- `profiles_sample_rate`: Percentage of transactions to profile

## Testing Error Tracking

### Test 1: Unhandled Exception
Visit a non-existent endpoint:
```bash
curl http://localhost:8000/api/v1/nonexistent
```

### Test 2: Manual Error Capture
In your code, you can manually capture errors:
```python
import sentry_sdk

try:
    # Your code here
    pass
except Exception as e:
    sentry_sdk.capture_exception(e)
    raise
```

### Test 3: Add Breadcrumbs
Track user actions before errors:
```python
import sentry_sdk

sentry_sdk.add_breadcrumb(
    message="User uploaded dataset",
    category="user_action",
    level="info",
    data={"dataset_id": "123"}
)
```

## Disabling Sentry

To disable Sentry, simply leave `SENTRY_DSN` empty or remove it:
```env
SENTRY_DSN=
```

Or set it to an empty string in your environment.

## Troubleshooting

### Sentry Not Capturing Errors
1. Check that `SENTRY_DSN` is set correctly
2. Check backend logs for "Sentry error tracking initialized"
3. Verify your DSN is correct (check Sentry dashboard)
4. Ensure your app has internet access to send events

### Too Many Events
- Reduce `traces_sample_rate` to 0.1 or lower
- Set `profiles_sample_rate` to 0.0 if not needed
- Filter out noisy errors using `before_send` callback

### Errors Not Showing in Dashboard
- Check Sentry dashboard filters (environment, time range)
- Verify the error was actually sent (check network tab)
- Check Sentry status page: https://status.sentry.io

## Free Tier Limits

Sentry's free tier includes:
- ✅ 5,000 errors per month
- ✅ 10,000 performance units per month
- ✅ 1 project
- ✅ 30 days data retention
- ✅ Unlimited team members

For most development and small production deployments, this is sufficient.

## Next Steps

1. ✅ Set up error alerts (email/Slack notifications)
2. ✅ Configure release tracking
3. ✅ Set up performance monitoring
4. ✅ Add user context to errors
5. ✅ Set up issue assignment rules

## Resources

- [Sentry Documentation](https://docs.sentry.io/)
- [FastAPI Integration Guide](https://docs.sentry.io/platforms/python/guides/fastapi/)
- [Sentry Dashboard](https://sentry.io)

