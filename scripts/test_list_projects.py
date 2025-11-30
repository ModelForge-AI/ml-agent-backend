"""Test script to check list_projects endpoint"""
import sys
import asyncio
import traceback
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import connect_to_mongo, close_mongo_connection
from app.api.endpoints.projects import list_projects
from app.schemas.project import ProjectResponse

async def test_list_projects():
    """Test listing projects"""
    try:
        await connect_to_mongo()
        print("✅ Connected to MongoDB")
        
        # Test the endpoint directly
        result = await list_projects(page=1, page_size=10, status=None)
        
        print(f"\n✅ Successfully retrieved {len(result.projects)} projects")
        print(f"   Total: {result.total}")
        print(f"   Page: {result.page}")
        print(f"   Page Size: {result.page_size}")
        
        if result.projects:
            print("\n📋 First project details:")
            first = result.projects[0]
            print(f"   ID: {first.id}")
            print(f"   Name: {first.name}")
            print(f"   Status: {first.status}")
            print(f"   Task Type: {first.task_type}")
            print(f"   Model Type: {first.model_type}")
            print(f"   Has Metadata: {bool(first.metadata)}")
        
        # Also test each project individually
        print("\n🔍 Checking individual projects for validation errors...")
        from app.core.database import get_database
        db = get_database()
        cursor = db.projects.find()
        count = 0
        errors = []
        
        async for doc in cursor:
            count += 1
            try:
                doc["_id"] = str(doc["_id"])
                if "dataset_id" not in doc:
                    doc["dataset_id"] = None
                if "metadata" not in doc:
                    doc["metadata"] = {}
                if "description" not in doc:
                    doc["description"] = None
                if "updated_at" not in doc:
                    doc["updated_at"] = doc.get("created_at")
                
                # Try to create ProjectResponse
                project = ProjectResponse(**doc)
                print(f"   ✅ Project {count}: {project.name}")
            except Exception as e:
                error_msg = f"❌ Project {count} validation failed: {e}"
                print(error_msg)
                print(f"      Document keys: {list(doc.keys())}")
                errors.append((count, str(e), doc))
        
        if errors:
            print(f"\n⚠️  Found {len(errors)} validation errors:")
            for idx, error, doc in errors:
                print(f"   Project {idx}: {error}")
                print(f"      Keys: {list(doc.keys())}")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        traceback.print_exc()
        return False
    finally:
        await close_mongo_connection()
        print("\n✅ Disconnected from MongoDB")

if __name__ == "__main__":
    success = asyncio.run(test_list_projects())
    sys.exit(0 if success else 1)

