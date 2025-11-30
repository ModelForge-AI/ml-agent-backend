from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from bson import ObjectId
from datetime import datetime

from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectList
)
from app.core.database import get_database
from app.core.dependencies import get_current_user_id
from app.services.prompt_parser import PromptParser
from app.services.ai_agent import AIAgent
from app.schemas.ml_model import ModelRecommendationResponse

router = APIRouter()

@router.post("/", response_model=ProjectResponse, status_code=201)
async def create_project(project: ProjectCreate, user_id: str = Depends(get_current_user_id)):
    """
    Create a new ML project from a natural language prompt
    
    Example prompt: "create a fraud detection model using random forest"
    """
    db = get_database()
    
    # Parse the prompt to extract intent using AI agent
    parser = PromptParser()
    parsed = await parser.parse_prompt(project.prompt)
    
    # Generate description using AI agent if available
    description = project.description
    if not description and project.prompt:
        try:
            ai_agent = AIAgent()
            description = await ai_agent.generate_project_description(project.prompt, parsed)
        except Exception as e:
            print(f"AI description generation failed: {e}")
            # Fallback to simple description
            description = f"ML project using {parsed['model_type']} for {parsed['task_type']}"
    elif not description:
        # Default description if none provided
        description = f"ML project using {parsed['model_type']} for {parsed['task_type']}"
    
    # Create project document with user_id
    project_doc = {
        "name": project.name,
        "description": description,
        "prompt": project.prompt,
        "task_type": parsed["task_type"],
        "model_type": parsed["model_type"],
        "status": "created",
        "user_id": ObjectId(user_id),
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "metadata": {
            "parsed_intent": parsed,
            "features_requested": parsed.get("features", []),
            "parsing_method": parsed.get("parsing_method", "rule_based"),
            "parsing_confidence": parsed.get("confidence", "medium")
        }
    }
    
    result = await db.projects.insert_one(project_doc)
    
    # Convert ObjectId to string for response
    project_doc["_id"] = str(result.inserted_id)
    # Ensure all required fields are present
    if "dataset_id" not in project_doc:
        project_doc["dataset_id"] = None
    
    return ProjectResponse(**project_doc)

@router.get("/", response_model=ProjectList)
async def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = None,
    user_id: str = Depends(get_current_user_id)
):
    """List all projects for the current user with pagination"""
    try:
        db = get_database()
        
        # Build filter - only show user's projects
        filter_query = {"user_id": ObjectId(user_id)}
        if status:
            filter_query["status"] = status
        
        # Get total count
        total = await db.projects.count_documents(filter_query)
        
        # Get paginated results
        skip = (page - 1) * page_size
        cursor = db.projects.find(filter_query).skip(skip).limit(page_size).sort("created_at", -1)
        
        projects = []
        async for doc in cursor:
            try:
                # Convert ObjectId to string
                doc["_id"] = str(doc["_id"])
                # Ensure all required fields are present
                if "dataset_id" not in doc:
                    doc["dataset_id"] = None
                if "metadata" not in doc:
                    doc["metadata"] = {}
                if "description" not in doc:
                    doc["description"] = None
                if "updated_at" not in doc:
                    doc["updated_at"] = doc.get("created_at", datetime.utcnow())
                projects.append(ProjectResponse(**doc))
            except Exception as e:
                import traceback
                print(f"Error serializing project {doc.get('_id', 'unknown')}: {e}")
                print(f"Document keys: {list(doc.keys())}")
                traceback.print_exc()
                # Skip invalid projects
                continue
        
        return ProjectList(
            projects=projects,
            total=total,
            page=page,
            page_size=page_size
        )
    except Exception as e:
        import traceback
        print(f"Error in list_projects endpoint: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to list projects: {str(e)}")

@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str, user_id: str = Depends(get_current_user_id)):
    """Get a specific project by ID (only if it belongs to the current user)"""
    try:
        db = get_database()
        
        if not ObjectId.is_valid(project_id):
            raise HTTPException(status_code=400, detail=f"Invalid project ID format: {project_id}")
        
        project = await db.projects.find_one({"_id": ObjectId(project_id), "user_id": ObjectId(user_id)})
        
        if not project:
            raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")
        
        # Convert ObjectId to string
        project["_id"] = str(project["_id"])
        # Ensure all required fields are present
        if "dataset_id" not in project:
            project["dataset_id"] = None
        if "metadata" not in project:
            project["metadata"] = {}
        if "description" not in project:
            project["description"] = None
        if "updated_at" not in project:
            project["updated_at"] = project.get("created_at", datetime.utcnow())
        
        return ProjectResponse(**project)
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Error in get_project endpoint for ID {project_id}: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get project: {str(e)}")

@router.get("/{project_id}/recommend-model", response_model=ModelRecommendationResponse)
async def recommend_model(project_id: str, dataset_id: Optional[str] = None, user_id: str = Depends(get_current_user_id)):
    """
    Get AI-powered model recommendation for a project
    Uses caching to ensure consistent recommendations for the same project/dataset combination
    """
    try:
        db = get_database()
        
        if not ObjectId.is_valid(project_id):
            raise HTTPException(status_code=400, detail=f"Invalid project ID format: {project_id}")
        
        project = await db.projects.find_one({"_id": ObjectId(project_id), "user_id": ObjectId(user_id)})
        if not project:
            raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")
        
        # Create cache key for consistent recommendations
        import hashlib
        cache_key_data = {
            "project_id": project_id,
            "prompt": project.get("prompt", ""),
            "task_type": project.get("task_type", "classification"),
            "dataset_id": dataset_id or ""
        }
        cache_key = hashlib.md5(str(cache_key_data).encode()).hexdigest()
        
        # Check if recommendation is cached in project
        cached_recommendation = project.get("cached_recommendation")
        if cached_recommendation and cached_recommendation.get("cache_key") == cache_key:
            return ModelRecommendationResponse(**cached_recommendation.get("recommendation"))
        
        # Get dataset info if provided
        dataset_info = None
        if dataset_id and ObjectId.is_valid(dataset_id):
            dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id)})
            if dataset:
                dataset_info = {
                    "rows": dataset.get("rows", 0),
                    "columns": dataset.get("columns", 0),
                    "missing_percentage": 0  # Could calculate from data_quality_report
                }
                if "data_quality_report" in dataset:
                    report = dataset["data_quality_report"]
                    missing_values = report.get("missing_values", {})
                    if missing_values:
                        total_missing = sum(v.get("count", 0) for v in missing_values.values())
                        total_cells = dataset.get("rows", 1) * dataset.get("columns", 1)
                        dataset_info["missing_percentage"] = (total_missing / total_cells * 100) if total_cells > 0 else 0
        
        # Get AI recommendation with deterministic temperature
        ai_agent = AIAgent()
        recommendation = await ai_agent.recommend_model(
            prompt=project.get("prompt", ""),
            task_type=project.get("task_type", "classification"),
            dataset_info=dataset_info
        )
        
        # Cache the recommendation in project
        await db.projects.update_one(
            {"_id": ObjectId(project_id)},
            {"$set": {
                "cached_recommendation": {
                    "cache_key": cache_key,
                    "recommendation": recommendation,
                    "cached_at": datetime.utcnow()
                }
            }}
        )
        
        return ModelRecommendationResponse(**recommendation)
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Error in recommend_model endpoint: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get model recommendation: {str(e)}")

@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: str, update: ProjectUpdate, user_id: str = Depends(get_current_user_id)):
    """Update a project (only if it belongs to the current user)"""
    db = get_database()
    
    if not ObjectId.is_valid(project_id):
        raise HTTPException(status_code=400, detail="Invalid project ID")
    
    # Build update document
    update_doc = {k: v for k, v in update.dict(exclude_unset=True).items()}
    update_doc["updated_at"] = datetime.utcnow()
    
    result = await db.projects.update_one(
        {"_id": ObjectId(project_id), "user_id": ObjectId(user_id)},
        {"$set": update_doc}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Return updated project
    project = await db.projects.find_one({"_id": ObjectId(project_id)})
    # Convert ObjectId to string
    project["_id"] = str(project["_id"])
    if "dataset_id" not in project:
        project["dataset_id"] = None
    return ProjectResponse(**project)

@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: str, user_id: str = Depends(get_current_user_id)):
    """Delete a project (only if it belongs to the current user)"""
    db = get_database()
    
    if not ObjectId.is_valid(project_id):
        raise HTTPException(status_code=400, detail="Invalid project ID")
    
    result = await db.projects.delete_one({"_id": ObjectId(project_id), "user_id": ObjectId(user_id)})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return None