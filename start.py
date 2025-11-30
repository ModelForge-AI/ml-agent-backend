#!/usr/bin/env python3
"""
Startup script for the ML Agent Platform backend
"""
import uvicorn
import sys
import os
from pathlib import Path
from app.core.config import settings

if __name__ == "__main__":
    # On Windows, uvicorn reload can have issues with venv subprocess
    # Disable reload on Windows for now, or use direct app import
    use_reload = settings.DEBUG and sys.platform != "win32"
    
    if use_reload:
        # Use reload mode (Linux/Mac)
        uvicorn.run(
            "app.main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info"
        )
    else:
        # Import app directly to avoid subprocess issues on Windows
        if sys.platform == "win32" and settings.DEBUG:
            print("Note: Reload mode disabled on Windows. Changes require manual restart.")
        
        from app.main import app
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=8000,
            reload=False,
            log_level="info" if settings.DEBUG else "warning"
        )

