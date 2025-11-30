"""
Quick script to check if auth routes are registered
"""
import sys
import asyncio

async def check_routes():
    try:
        from app.main import app
        print("✅ App imported successfully")
        
        # Check if auth router is registered
        routes = [route for route in app.routes]
        auth_routes = [r for r in routes if hasattr(r, 'path') and '/auth' in r.path]
        
        print(f"\n📋 Found {len(auth_routes)} auth-related routes:")
        for route in auth_routes:
            if hasattr(route, 'methods') and hasattr(route, 'path'):
                methods = ', '.join(route.methods) if route.methods else 'N/A'
                print(f"   {methods:10} {route.path}")
        
        # Check specifically for register
        register_route = [r for r in routes if hasattr(r, 'path') and '/register' in r.path]
        if register_route:
            print(f"\n✅ Register route found: {register_route[0].path}")
        else:
            print("\n❌ Register route NOT found!")
            
        return len(register_route) > 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    result = asyncio.run(check_routes())
    sys.exit(0 if result else 1)

