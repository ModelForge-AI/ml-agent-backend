"""
Script to check server startup and log any errors
"""
import sys
import asyncio
import traceback

async def test_imports():
    """Test if all imports work correctly"""
    print("=" * 60)
    print("Testing Backend Server Imports")
    print("=" * 60)
    
    errors = []
    
    try:
        print("\n1. Testing core imports...")
        from app.core.config import settings
        print(f"   ✅ Config loaded - API prefix: {settings.API_V1_PREFIX}")
    except Exception as e:
        errors.append(("Config", e))
        print(f"   ❌ Config failed: {e}")
        traceback.print_exc()
    
    try:
        print("\n2. Testing logging...")
        from app.core.logging import get_logger
        logger = get_logger(__name__)
        print("   ✅ Logging configured")
    except Exception as e:
        errors.append(("Logging", e))
        print(f"   ❌ Logging failed: {e}")
        traceback.print_exc()
    
    try:
        print("\n3. Testing user model...")
        from app.models.user import UserModel, UserCreate, UserResponse
        print("   ✅ User models imported")
    except Exception as e:
        errors.append(("User Model", e))
        print(f"   ❌ User model failed: {e}")
        traceback.print_exc()
    
    try:
        print("\n4. Testing projects model...")
        from app.models.projects import ProjectModel
        print("   ✅ Project model imported")
    except Exception as e:
        errors.append(("Project Model", e))
        print(f"   ❌ Project model failed: {e}")
        traceback.print_exc()
    
    try:
        print("\n5. Testing auth service...")
        from app.services.auth import create_user, authenticate_user
        print("   ✅ Auth service imported")
    except Exception as e:
        errors.append(("Auth Service", e))
        print(f"   ❌ Auth service failed: {e}")
        traceback.print_exc()
    
    try:
        print("\n6. Testing auth endpoints...")
        from app.api.endpoints.auth import router
        print(f"   ✅ Auth router imported - {len(router.routes)} routes")
        for route in router.routes:
            if hasattr(route, 'methods') and hasattr(route, 'path'):
                methods = ', '.join(route.methods) if route.methods else 'N/A'
                print(f"      {methods:15} {route.path}")
    except Exception as e:
        errors.append(("Auth Router", e))
        print(f"   ❌ Auth router failed: {e}")
        traceback.print_exc()
    
    try:
        print("\n7. Testing main app...")
        from app.main import app
        print(f"   ✅ Main app imported")
        print(f"   ✅ Total routes: {len(app.routes)}")
        
        # List all routes
        print("\n   Registered routes:")
        for route in app.routes:
            if hasattr(route, 'methods') and hasattr(route, 'path'):
                methods = ', '.join(route.methods) if route.methods else 'N/A'
                print(f"      {methods:15} {route.path}")
    except Exception as e:
        errors.append(("Main App", e))
        print(f"   ❌ Main app failed: {e}")
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    if errors:
        print(f"❌ Found {len(errors)} error(s):")
        for name, error in errors:
            print(f"   - {name}: {error}")
        return False
    else:
        print("✅ All imports successful! Server should start correctly.")
        return True
    print("=" * 60)

if __name__ == "__main__":
    success = asyncio.run(test_imports())
    sys.exit(0 if success else 1)

