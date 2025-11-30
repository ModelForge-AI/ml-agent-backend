"""
Tests for project endpoints
"""
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_project_authenticated(client: AsyncClient, test_user):
    """Test creating a project when authenticated"""
    # Register and login
    await client.post("/api/v1/auth/register", json=test_user)
    login_response = await client.post(
        "/api/v1/auth/login",
        data={
            "username": test_user["email"],
            "password": test_user["password"]
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    token = login_response.json()["access_token"]
    
    # Create project
    response = await client.post(
        "/api/v1/projects/",
        json={
            "name": "Test Project",
            "prompt": "Create a spam email classifier",
            "description": "Test description"
        },
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Project"
    assert "id" in data

@pytest.mark.asyncio
async def test_create_project_unauthenticated(client: AsyncClient):
    """Test creating project without authentication fails"""
    response = await client.post(
        "/api/v1/projects/",
        json={
            "name": "Test Project",
            "prompt": "Create a spam email classifier"
        }
    )
    
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_list_projects_user_specific(client: AsyncClient, test_user):
    """Test that users only see their own projects"""
    # Register and login user 1
    await client.post("/api/v1/auth/register", json=test_user)
    login1 = await client.post(
        "/api/v1/auth/login",
        data={"username": test_user["email"], "password": test_user["password"]},
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    token1 = login1.json()["access_token"]
    
    # Create project for user 1
    await client.post(
        "/api/v1/projects/",
        json={"name": "User1 Project", "prompt": "Test"},
        headers={"Authorization": f"Bearer {token1}"}
    )
    
    # Register and login user 2
    user2 = {**test_user, "email": "user2@example.com", "username": "user2"}
    await client.post("/api/v1/auth/register", json=user2)
    login2 = await client.post(
        "/api/v1/auth/login",
        data={"username": user2["email"], "password": user2["password"]},
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    token2 = login2.json()["access_token"]
    
    # User 2 should not see user 1's project
    response = await client.get(
        "/api/v1/projects/",
        headers={"Authorization": f"Bearer {token2}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["projects"]) == 0

