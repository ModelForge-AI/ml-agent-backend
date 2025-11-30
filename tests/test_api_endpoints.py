"""
Test API endpoints
"""
import pytest
from httpx import AsyncClient
from app.main import app
from app.core.database import connect_to_mongo


@pytest.fixture
async def client():
    """Create test client"""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture(scope="module")
async def setup_db():
    """Setup database connection"""
    await connect_to_mongo()
    yield
    # Cleanup if needed


@pytest.mark.asyncio
class TestHealthEndpoints:
    """Test health check endpoints"""
    
    async def test_health_check(self, client):
        """Test basic health check"""
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        print("✅ Health check endpoint: SUCCESS")
    
    async def test_database_health(self, client, setup_db):
        """Test database health check"""
        response = await client.get("/api/v1/health/db")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"
        print("✅ Database health check: SUCCESS")
    
    async def test_root_endpoint(self, client):
        """Test root endpoint"""
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        print("✅ Root endpoint: SUCCESS")


@pytest.mark.asyncio
class TestProjectEndpoints:
    """Test project endpoints"""
    
    async def test_create_project(self, client, setup_db):
        """Test creating a project"""
        project_data = {
            "name": "Test Project",
            "description": "Test description",
            "prompt": "Create a fraud detection model using random forest"
        }
        
        response = await client.post("/api/v1/projects/", json=project_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == project_data["name"]
        assert "id" in data
        print("✅ Create project endpoint: SUCCESS")
        return data["id"]
    
    async def test_list_projects(self, client, setup_db):
        """Test listing projects"""
        response = await client.get("/api/v1/projects/")
        assert response.status_code == 200
        data = response.json()
        assert "projects" in data
        assert "total" in data
        print(f"✅ List projects endpoint: SUCCESS ({data['total']} projects)")
    
    async def test_get_project(self, client, setup_db):
        """Test getting a specific project"""
        # First create a project
        project_data = {
            "name": "Test Get Project",
            "prompt": "Test prompt"
        }
        create_response = await client.post("/api/v1/projects/", json=project_data)
        project_id = create_response.json()["id"]
        
        # Then get it
        response = await client.get(f"/api/v1/projects/{project_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == project_id
        print("✅ Get project endpoint: SUCCESS")


@pytest.mark.asyncio
class TestDatasetEndpoints:
    """Test dataset endpoints"""
    
    async def test_list_datasets(self, client, setup_db):
        """Test listing datasets"""
        response = await client.get("/api/v1/datasets/")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        print(f"✅ List datasets endpoint: SUCCESS ({len(data)} datasets)")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

