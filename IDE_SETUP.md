# 🔧 IDE Setup Guide (Fix Import Errors)

## Problem
Your IDE (Cursor/VS Code) shows: `Import "fastapi" could not be resolved`

This happens because the IDE isn't using your virtual environment's Python interpreter.

## Solution: Configure IDE to Use Virtual Environment

### Step 1: Open Command Palette
- **VS Code/Cursor**: Press `Ctrl+Shift+P` (Windows) or `Cmd+Shift+P` (Mac)

### Step 2: Select Python Interpreter
1. Type: `Python: Select Interpreter`
2. Select: `C:\Users\Acer\ml-agent-platform\backend\venv\Scripts\python.exe`

### Step 3: Verify
After selecting, the import errors should disappear. You can verify by:
- Checking the bottom-right corner of VS Code/Cursor - it should show: `Python 3.11.9 ('venv': venv)`
- The import error should disappear from `main.py`

## Alternative: Manual Configuration

If the above doesn't work, create `.vscode/settings.json` in the project root:

```json
{
    "python.defaultInterpreterPath": "${workspaceFolder}/backend/venv/Scripts/python.exe",
    "python.terminal.activateEnvironment": true
}
```

## ✅ Installation Location

### **ALWAYS install in venv (virtual environment)**

**Correct (✅):**
```bash
# Activate venv first
.\venv\Scripts\activate

# Then install
pip install fastapi sentry-sdk[fastapi]
```

**Wrong (❌):**
```bash
# Don't install globally
pip install fastapi  # This installs system-wide
```

### Why use venv?
- ✅ Isolates dependencies per project
- ✅ Avoids version conflicts
- ✅ Easy to recreate environment
- ✅ Standard Python best practice

## Verification

After configuring the IDE:

```bash
cd backend
.\venv\Scripts\python.exe -c "from app.main import app; print('✅ All imports working!')"
```

## Quick Fix Commands

If packages are missing:

```bash
cd backend

# Activate venv
.\venv\Scripts\activate

# Install all dependencies
pip install -r requirements.txt
```

