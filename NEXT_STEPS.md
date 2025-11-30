# Next Steps After MongoDB Compass Setup

## ✅ You've Done:
- Installed MongoDB Compass
- Created connection "ml-agent"

## 🔍 Step 1: Verify MongoDB is Running

### Option A: Check in MongoDB Compass
1. Open MongoDB Compass
2. Click on your "ml-agent" connection
3. If it connects successfully, you'll see the database list
4. ✅ **If connected → MongoDB is running!**

### Option B: Check via Command Line
```powershell
# Check if MongoDB service is running
Get-Service MongoDB

# Should show: Status: Running
```

If not running:
```powershell
# Start MongoDB service
Start-Service MongoDB
```

## 📝 Step 2: Update Your .env File

Make sure your `backend/.env` file has these settings:

```env
# Application
APP_NAME=ML Agent Platform
ENVIRONMENT=development
DEBUG=True
SECRET_KEY=djssdbvkskvjsvkjvsdvcjkvhvkcxhkvxhjcvhxkvh

# Database
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB_NAME=ml_agent_db

# CORS (comma-separated, no spaces)
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5173

# Storage
STORAGE_PROVIDER=local
UPLOAD_DIR=./uploads
```

**Important**: 
- If your MongoDB is on a different port, update `MONGODB_URL`
- If you're using MongoDB Atlas (cloud), use the connection string from Atlas

## 🧪 Step 3: Test MongoDB Connection

### From Python (in backend directory):
```powershell
cd backend
venv\Scripts\activate
python test_mongodb.py
```

This will:
- ✅ Test MongoDB connection
- ✅ Show server version
- ✅ List available databases
- ✅ Create test database

### From MongoDB Compass:
1. Open Compass
2. Connect to "ml-agent"
3. You should see databases like `admin`, `config`, `local`
4. The app will create `ml_agent_db` automatically when you first use it

## 🚀 Step 4: Start Your Backend

```powershell
cd backend
venv\Scripts\activate
python start.py
```

**Expected Output:**
```
✅ Connected to MongoDB at mongodb://localhost:27017
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

## 🎯 Step 5: Verify Everything Works

1. **Check Backend Health:**
   - Open browser: http://localhost:8000/api/v1/health
   - Should return: `{"status": "healthy", ...}`

2. **Check Database Health:**
   - Open browser: http://localhost:8000/api/v1/health/db
   - Should return: `{"status": "healthy", "database": "connected"}`

3. **View API Documentation:**
   - Open browser: http://localhost:8000/docs
   - You should see Swagger UI with all API endpoints

## 🔧 Troubleshooting

### If MongoDB Connection Fails:

1. **Check MongoDB Service:**
   ```powershell
   Get-Service MongoDB
   # If stopped:
   Start-Service MongoDB
   ```

2. **Check Connection String:**
   - Default: `mongodb://localhost:27017`
   - If using different port: `mongodb://localhost:YOUR_PORT`

3. **Check MongoDB Compass:**
   - Can you connect in Compass?
   - If yes → connection string is correct
   - If no → MongoDB might not be running

4. **Check Firewall:**
   - Windows Firewall might block MongoDB
   - Allow MongoDB through firewall if needed

### If Backend Won't Start:

1. **Check .env file exists:**
   ```powershell
   # In backend directory
   Test-Path .env
   # Should return: True
   ```

2. **Check ALLOWED_ORIGINS format:**
   - ✅ Correct: `ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5173`
   - ❌ Wrong: `ALLOWED_ORIGINS=["http://localhost:3000", "http://localhost:5173"]`

3. **Check virtual environment:**
   ```powershell
   cd backend
   venv\Scripts\activate
   pip list | findstr pymongo
   # Should show pymongo installed
   ```

## 📊 What Happens Next?

Once everything is running:

1. **Backend creates database automatically:**
   - When you create your first project
   - Database: `ml_agent_db`
   - Collections: `projects`, `datasets`, `models`

2. **You can see data in MongoDB Compass:**
   - Connect to "ml-agent"
   - Look for `ml_agent_db` database
   - See collections appear as you use the app

3. **Start using the platform:**
   - Create projects
   - Upload datasets
   - Train models
   - View results

## 🎉 You're Ready!

If all checks pass, you're ready to:
1. Start the frontend (in another terminal)
2. Start building ML projects!

