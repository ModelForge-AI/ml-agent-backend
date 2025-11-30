#!/usr/bin/env python3
"""
Check .env file format
"""
import os
from pathlib import Path

env_path = Path(__file__).parent / ".env"

if env_path.exists():
    print("Found .env file:")
    print("=" * 50)
    with open(env_path, 'r') as f:
        lines = f.readlines()
        for i, line in enumerate(lines, 1):
            if line.strip() and not line.strip().startswith('#'):
                print(f"{i}: {line.rstrip()}")
    print("=" * 50)
    
    # Check ALLOWED_ORIGINS
    with open(env_path, 'r') as f:
        content = f.read()
        if 'ALLOWED_ORIGINS' in content:
            for line in content.split('\n'):
                if 'ALLOWED_ORIGINS' in line and not line.strip().startswith('#'):
                    print(f"\nALLOWED_ORIGINS line: {line}")
                    if '[' in line or ']' in line:
                        print("⚠️  WARNING: ALLOWED_ORIGINS should be comma-separated, not JSON array")
                        print("   Should be: ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5173")
                    elif ',' in line:
                        print("✅ Format looks correct (comma-separated)")
else:
    print("❌ .env file not found!")
    print("Create backend/.env with:")
    print("MONGODB_URL=mongodb://localhost:27017")
    print("MONGODB_DB_NAME=ml_agent_db")
    print("ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5173")

