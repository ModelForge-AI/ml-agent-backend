# 🚀 Start Your ML Agent Platform

## ✅ MongoDB is Connected!

Your MongoDB is working perfectly. Now let's start the backend.

## Step 1: Start Backend Server

Open PowerShell in the `backend` directory and run:

```powershell
cd C:\Users\Acer\ml-agent-platform\backend
.\venv\Scripts\activate
python start.py
```

**Expected Output:**
```
✅ Connected to MongoDB at mongodb://localhost:27017
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

## Step 2: Verify Backend is Running

Open your browser and visit:
- **Health Check**: http://localhost:8000/api/v1/health
- **API Docs**: http://localhost:8000/docs
- **Database Health**: http://localhost:8000/api/v1/health/db

You should see JSON responses confirming everything is working!

## Step 3: Start Frontend (New Terminal)

Open a **NEW** PowerShell window:

```powershell
cd C:\Users\Acer\ml-agent-platform\frontend
npm install  # Only needed first time
npm run dev
```

**Expected Output:**
```
  VITE v7.x.x  ready in xxx ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: use --host to expose
```

## Step 4: Open the Application

Open your browser: **http://localhost:5173**

You should see the ML Agent Platform homepage!

## 🎯 What You Can Do Now:

1. **Create a Project**: Click "Create Project" and describe your ML task
2. **Upload Dataset**: Go to Datasets page and upload a CSV file
3. **Train Models**: Link dataset to project and train models
4. **View Results**: See model performance, SHAP values, and more

## 📊 View Data in MongoDB Compass

1. Open MongoDB Compass
2. Connect to "ml-agent"
3. You'll see `ml_agent_db` database
4. Collections will appear as you create projects/datasets:
   - `projects` - Your ML projects
   - `datasets` - Uploaded datasets
   - `models` - Trained models

## 🛑 To Stop Servers

- **Backend**: Press `CTRL+C` in the backend terminal
- **Frontend**: Press `CTRL+C` in the frontend terminal

## 🆘 Troubleshooting

### Backend won't start?
- Check MongoDB is running: `Get-Service MongoDB`
- Check `.env` file exists in `backend/` directory
- Check `ALLOWED_ORIGINS` format (comma-separated, no spaces)

### Frontend won't connect?
- Make sure backend is running on port 8000
- Check `frontend/.env` has: `VITE_API_BASE_URL=http://localhost:8000`

### MongoDB connection issues?
- Verify MongoDB Compass can connect
- Check connection string in `.env`: `mongodb://localhost:27017`

---

**You're all set! Start the backend and frontend, then open http://localhost:5173** 🎉

