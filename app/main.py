from pathlib import Path
from datetime import datetime
import os
from fastapi import FastAPI, UploadFile, File, Form
from pydantic import BaseModel
from pymongo import MongoClient

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
client = MongoClient(MONGODB_URI)
db = client["ml_agent_platform"]
projects_col = db["projects"]
datasets_col = db["datasets"]

app = FastAPI(title="ML Agent Platform API")

# /api/v1/health
@app.get("/api/v1/health")
def health():
    try:
        client.admin.command("ping")
        mongo_ok = True
    except Exception:
        mongo_ok = False
    return {"status": "ok", "mongo": mongo_ok}

class ProjectCreate(BaseModel):
    name: str
    description: str | None = None
    prompt: str | None = None

# POST /api/v1/projects/
@app.post("/api/v1/projects/")
def create_project(payload: ProjectCreate):
    doc = {
        "name": payload.name,
        "description": payload.description,
        "prompt": payload.prompt,
        "created_at": datetime.utcnow(),
    }
    res = projects_col.insert_one(doc)
    return {"id": str(res.inserted_id), "message": "project created"}

# POST /api/v1/datasets/upload (multipart/form-data)
@app.post("/api/v1/datasets/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    name: str = Form(...),
    target_column: str = Form(...)
):
    base_dir = Path(__file__).resolve().parent.parent  # backend/
    upload_dir = base_dir / "data" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    dest_path = upload_dir / file.filename
    size = 0
    with dest_path.open("wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            out.write(chunk)

    meta = {
        "name": name,
        "target_column": target_column,
        "filename": file.filename,
        "path": str(dest_path),
        "content_type": file.content_type,
        "size_bytes": size,
        "uploaded_at": datetime.utcnow(),
    }
    res = datasets_col.insert_one(meta)
    return {"id": str(res.inserted_id), "message": "dataset uploaded"}

@app.get("/api/v1/projects/")
def list_projects():
    items = []
    for d in projects_col.find().sort("created_at", -1):
        d["id"] = str(d.pop("_id"))
        items.append(d)
    return items

@app.get("/api/v1/datasets/")
def list_datasets():
    items = []
    for d in datasets_col.find().sort("uploaded_at", -1):
        d["id"] = str(d.pop("_id"))
        items.append(d)
    return items
