"""
Quick script to check OAuth configuration in .env file
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
env_path = Path('.env')
if not env_path.exists():
    print("❌ .env file not found in current directory")
    print(f"Current directory: {os.getcwd()}")
    exit(1)

load_dotenv()

print("=" * 60)
print("OAuth Configuration Check")
print("=" * 60)
print()

# Check OAuth variables
oauth_vars = {
    "Google OAuth": {
        "GOOGLE_CLIENT_ID": os.getenv("GOOGLE_CLIENT_ID", ""),
        "GOOGLE_CLIENT_SECRET": os.getenv("GOOGLE_CLIENT_SECRET", ""),
    },
    "GitHub OAuth": {
        "GITHUB_CLIENT_ID": os.getenv("GITHUB_CLIENT_ID", ""),
        "GITHUB_CLIENT_SECRET": os.getenv("GITHUB_CLIENT_SECRET", ""),
    },
    "OAuth URLs": {
        "OAUTH_REDIRECT_BASE_URL": os.getenv("OAUTH_REDIRECT_BASE_URL", ""),
        "BACKEND_BASE_URL": os.getenv("BACKEND_BASE_URL", ""),
    }
}

for category, vars_dict in oauth_vars.items():
    print(f"📋 {category}:")
    for var_name, var_value in vars_dict.items():
        if var_value:
            # Show preview without revealing full secret
            if "SECRET" in var_name:
                preview = f"***{var_value[-4:]}" if len(var_value) > 4 else "***"
            else:
                preview = f"{var_value[:30]}..." if len(var_value) > 30 else var_value
            print(f"  ✅ {var_name}: {preview} (SET)")
        else:
            print(f"  ❌ {var_name}: NOT SET")
    print()

# Summary
print("=" * 60)
print("Summary:")
print("=" * 60)

google_configured = bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET"))
github_configured = bool(os.getenv("GITHUB_CLIENT_ID") and os.getenv("GITHUB_CLIENT_SECRET"))

if google_configured:
    print("✅ Google OAuth: CONFIGURED")
else:
    print("❌ Google OAuth: NOT CONFIGURED")
    print("   → Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env")

if github_configured:
    print("✅ GitHub OAuth: CONFIGURED")
else:
    print("❌ GitHub OAuth: NOT CONFIGURED")
    print("   → Add GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET to .env")

print()
print("OAuth Redirect URLs:")
print(f"  OAUTH_REDIRECT_BASE_URL: {os.getenv('OAUTH_REDIRECT_BASE_URL', 'NOT SET (defaults to http://localhost:5173)')}")
print(f"  BACKEND_BASE_URL: {os.getenv('BACKEND_BASE_URL', 'NOT SET (defaults to http://localhost:8000)')}")
print()

if not google_configured and not github_configured:
    print("⚠️  WARNING: No OAuth providers are configured!")
    print("   You need to add OAuth credentials to your .env file.")
    print("   See OAUTH_SETUP.md for instructions.")

