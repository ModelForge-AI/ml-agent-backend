"""
Validate OAuth credentials in .env file
"""
import re
from pathlib import Path

env_file = Path('.env')

if not env_file.exists():
    print("❌ .env file not found")
    exit(1)

print("=" * 70)
print("OAuth Configuration Validation")
print("=" * 70)
print()

with open(env_file, 'r', encoding='utf-8') as f:
    content = f.read()

# Extract OAuth variables
def get_env_value(key, content):
    match = re.search(rf'^{key}=(.+?)(\r?\n|$)', content, re.MULTILINE)
    if match:
        value = match.group(1).strip()
        # Remove quotes if present
        value = value.strip('"\'')
        return value
    return None

google_id = get_env_value('GOOGLE_CLIENT_ID', content)
google_secret = get_env_value('GOOGLE_CLIENT_SECRET', content)
github_id = get_env_value('GITHUB_CLIENT_ID', content)
github_secret = get_env_value('GITHUB_CLIENT_SECRET', content)
oauth_redirect = get_env_value('OAUTH_REDIRECT_BASE_URL', content)
backend_url = get_env_value('BACKEND_BASE_URL', content)

print("📋 OAuth Variables Check:")
print()

# Google
if google_id and google_id and not google_id.startswith('your-'):
    print(f"  ✅ GOOGLE_CLIENT_ID: {google_id[:40]}...")
    if not google_id.endswith('.apps.googleusercontent.com'):
        print(f"     ⚠️  WARNING: Google Client ID should end with .apps.googleusercontent.com")
else:
    print(f"  ❌ GOOGLE_CLIENT_ID: {'Empty or placeholder' if google_id and google_id.startswith('your-') else 'NOT SET'}")

if google_secret and google_secret and not google_secret.startswith('your-'):
    print(f"  ✅ GOOGLE_CLIENT_SECRET: GOCSPX-***{google_secret[-4:] if len(google_secret) > 4 else ''}")
    if not google_secret.startswith('GOCSPX-'):
        print(f"     ⚠️  WARNING: Google Client Secret should start with GOCSPX-")
else:
    print(f"  ❌ GOOGLE_CLIENT_SECRET: {'Empty or placeholder' if google_secret and google_secret.startswith('your-') else 'NOT SET'}")

print()

# GitHub
if github_id and github_id and not github_id.startswith('your-'):
    print(f"  ✅ GITHUB_CLIENT_ID: {github_id}")
else:
    print(f"  ❌ GITHUB_CLIENT_ID: {'Empty or placeholder' if github_id and github_id.startswith('your-') else 'NOT SET'}")

if github_secret and github_secret and not github_secret.startswith('your-'):
    print(f"  ✅ GITHUB_CLIENT_SECRET: ***{github_secret[-4:] if len(github_secret) > 4 else ''}")
else:
    print(f"  ❌ GITHUB_CLIENT_SECRET: {'Empty or placeholder' if github_secret and github_secret.startswith('your-') else 'NOT SET'}")

print()

# URLs
print("📋 Redirect URLs:")
print(f"  OAUTH_REDIRECT_BASE_URL: {oauth_redirect or 'NOT SET (will default to http://localhost:5173)'}")
print(f"  BACKEND_BASE_URL: {backend_url or 'NOT SET (will default to http://localhost:8000)'}")
print()

# Summary
google_ok = google_id and google_secret and not google_id.startswith('your-') and not google_secret.startswith('your-')
github_ok = github_id and github_secret and not github_id.startswith('your-') and not github_secret.startswith('your-')

print("=" * 70)
print("Summary:")
print("=" * 70)

if google_ok:
    print("✅ Google OAuth: PROPERLY CONFIGURED")
else:
    print("❌ Google OAuth: NOT PROPERLY CONFIGURED")
    print("   → Make sure GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are set with real values")

if github_ok:
    print("✅ GitHub OAuth: PROPERLY CONFIGURED")
else:
    print("❌ GitHub OAuth: NOT PROPERLY CONFIGURED")
    print("   → Make sure GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET are set with real values")

print()

if google_ok or github_ok:
    print("✅ Your .env file looks good!")
    print()
    print("⚠️  IMPORTANT: Make sure to RESTART your backend server after adding/modifying .env")
    print("   The server needs to be restarted to load new environment variables.")
    print()
    print("   After restarting, test with:")
    print("   → http://localhost:8000/api/v1/oauth/debug/config")
    print("   → http://localhost:8000/api/v1/oauth/debug/test-connection")
else:
    print("❌ OAuth is not properly configured")
    print("   See OAUTH_SETUP.md for instructions on getting OAuth credentials")

