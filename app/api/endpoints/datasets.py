from fastapi import APIRouter, UploadFile, File, HTTPException, Form, Query, Depends
from fastapi.responses import FileResponse
from typing import Optional, List
from bson import ObjectId
import pandas as pd
import numpy as np
import os
from datetime import datetime

from app.schemas.dataset import (
    DatasetCreate,
    DatasetResponse,
    SyntheticDataConfig
)
from app.core.database import get_database
from app.core.config import settings
from app.core.dependencies import get_current_user_id
from app.services.data_processor import DataProcessor
from app.utils.file_handlers import generate_synthetic_data
from app.services.storage import storage as gridfs_storage
from app.utils.dataset_loader import load_dataset_from_storage
from fastapi.responses import StreamingResponse
import io

router = APIRouter()

@router.get("/", response_model=List[DatasetResponse])
async def list_datasets(user_id: str = Depends(get_current_user_id)):
    """List all datasets for the current user"""
    db = get_database()
    
    cursor = db.datasets.find({"user_id": ObjectId(user_id)}).sort("created_at", -1)
    
    datasets = []
    async for doc in cursor:
        # Convert ObjectId to string
        doc["_id"] = str(doc["_id"])
        datasets.append(DatasetResponse(**doc))
    
    return datasets

@router.post("/upload", response_model=DatasetResponse, status_code=201)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str = Form(...),
    target_column: Optional[str] = Form(None),
    user_id: str = Depends(get_current_user_id)
):
    """
    Upload a CSV or Excel file as dataset
    """
    db = get_database()
    
    # Validate file type
    if not file.filename.endswith(('.csv', '.xlsx', '.xls')):
        raise HTTPException(
            status_code=400,
            detail="Only CSV and Excel files are supported"
        )
    
    # Upload file to GridFS
    try:
        # Read file content first for analysis
        file_content = await file.read()
        await file.seek(0)  # Reset file pointer for GridFS upload
        
        # Upload to GridFS
        file_id = await gridfs_storage.upload_file(
            file,
            metadata={"user_id": user_id, "dataset_name": name}
        )
        
        # Read and analyze dataset
        if file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(file_content))
        else:
            df = pd.read_excel(io.BytesIO(file_content))
        
        # Generate data quality report
        processor = DataProcessor()
        quality_report = processor.generate_data_quality_report(df)
        
        # Create dataset document with user_id and GridFS file_id
        dataset_doc = {
            "name": name,
            "source": "upload",
            "file_id": file_id,  # GridFS file ID instead of file_path
            "file_size": len(file_content),
            "rows": len(df),
            "columns": len(df.columns),
            "column_names": df.columns.tolist(),
            "column_types": df.dtypes.astype(str).to_dict(),
            "target_column": target_column,
            "user_id": ObjectId(user_id),
            "created_at": datetime.utcnow(),
            "data_quality_report": quality_report
        }
        
        result = await db.datasets.insert_one(dataset_doc)
        # Convert ObjectId to string for response
        dataset_doc["_id"] = str(result.inserted_id)
        
        return DatasetResponse(**dataset_doc)
        
    except Exception as e:
        # Clean up GridFS file if processing fails
        if 'file_id' in locals():
            await gridfs_storage.delete_file(file_id)
        raise HTTPException(status_code=400, detail=f"Error processing file: {str(e)}")

@router.post("/synthetic", response_model=DatasetResponse, status_code=201)
async def create_synthetic_dataset(config: SyntheticDataConfig, name: str, user_id: str = Depends(get_current_user_id)):
    """
    Generate synthetic dataset for testing
    """
    db = get_database()
    
    try:
        # Generate synthetic data
        df, target_column = generate_synthetic_data(
            rows=config.rows,
            task_type=config.task_type,
            n_features=config.n_features,
            n_classes=config.n_classes,
            noise=config.noise
        )
        
        # Save to file
        file_path = os.path.join(settings.UPLOAD_DIR, f"{name}_{datetime.now().timestamp()}.csv")
        df.to_csv(file_path, index=False)
        
        # Generate quality report
        processor = DataProcessor()
        quality_report = processor.generate_data_quality_report(df)
        
        # Create dataset document with user_id
        dataset_doc = {
            "name": name,
            "source": "synthetic",
            "file_path": file_path,
            "file_size": os.path.getsize(file_path),
            "rows": len(df),
            "columns": len(df.columns),
            "column_names": df.columns.tolist(),
            "column_types": df.dtypes.astype(str).to_dict(),
            "target_column": target_column,
            "user_id": ObjectId(user_id),
            "created_at": datetime.utcnow(),
            "data_quality_report": quality_report
        }
        
        result = await db.datasets.insert_one(dataset_doc)
        # Convert ObjectId to string for response
        dataset_doc["_id"] = str(result.inserted_id)
        
        return DatasetResponse(**dataset_doc)
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error generating synthetic data: {str(e)}")

@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(dataset_id: str, user_id: str = Depends(get_current_user_id)):
    """Get dataset details (only if it belongs to the current user)"""
    db = get_database()
    
    if not ObjectId.is_valid(dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id), "user_id": ObjectId(user_id)})
    
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    # Convert ObjectId to string
    dataset["_id"] = str(dataset["_id"])
    return DatasetResponse(**dataset)

@router.get("/{dataset_id}/preview")
async def preview_dataset(dataset_id: str, rows: int = Query(10, ge=1, le=100), user_id: str = Depends(get_current_user_id)):
    """Get preview of dataset (first N rows)"""
    db = get_database()
    
    if not ObjectId.is_valid(dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    # Check if dataset exists and belongs to user
    dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id), "user_id": ObjectId(user_id)})
    
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        # Load dataset from GridFS or file system
        df = await load_dataset_from_storage(dataset)
        preview = df.head(rows).to_dict(orient="records")
        
        return {
            "preview": preview,
            "total_rows": len(df),
            "columns": df.columns.tolist()
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading dataset: {str(e)}")

@router.get("/{dataset_id}/download")
async def download_dataset(dataset_id: str, user_id: str = Depends(get_current_user_id)):
    """Download dataset file from GridFS"""
    db = get_database()
    
    if not ObjectId.is_valid(dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id), "user_id": ObjectId(user_id)})
    
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        # Get file from GridFS
        file_id = dataset.get("file_id")
        if not file_id:
            raise HTTPException(status_code=404, detail="Dataset file not found in storage")
        
        file_content, metadata = await gridfs_storage.download_file(file_id)
        
        return StreamingResponse(
            io.BytesIO(file_content),
            media_type=metadata.get("content_type", "text/csv"),
            headers={
                "Content-Disposition": f'attachment; filename="{metadata.get("filename", dataset["name"])}.csv"'
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error downloading dataset: {str(e)}")

@router.get("/{dataset_id}/visualization/distributions")
async def get_column_distributions(dataset_id: str, column: Optional[str] = None):
    """
    Get distribution data for columns (histograms, box plots)
    """
    db = get_database()
    
    if not ObjectId.is_valid(dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id)})
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        # Load dataset from GridFS or file system
        df = await load_dataset_from_storage(dataset)
        
        if column:
            # Single column distribution
            if column not in df.columns:
                raise HTTPException(status_code=400, detail=f"Column '{column}' not found")
            
            col_data = df[column]
            
            if pd.api.types.is_numeric_dtype(col_data):
                # Numeric: histogram and box plot data
                hist, bins = np.histogram(col_data.dropna(), bins=30)
                return {
                    "column": column,
                    "type": "numeric",
                    "histogram": {
                        "bins": bins.tolist(),
                        "counts": hist.tolist()
                    },
                    "box_plot": {
                        "min": float(col_data.min()),
                        "q1": float(col_data.quantile(0.25)),
                        "median": float(col_data.median()),
                        "q3": float(col_data.quantile(0.75)),
                        "max": float(col_data.max()),
                        "outliers": col_data[(col_data < col_data.quantile(0.25) - 1.5 * (col_data.quantile(0.75) - col_data.quantile(0.25))) | 
                                            (col_data > col_data.quantile(0.75) + 1.5 * (col_data.quantile(0.75) - col_data.quantile(0.25)))].tolist()
                    },
                    "stats": {
                        "mean": float(col_data.mean()),
                        "std": float(col_data.std()),
                        "min": float(col_data.min()),
                        "max": float(col_data.max())
                    }
                }
            else:
                # Categorical: value counts
                value_counts = col_data.value_counts().head(20)
                return {
                    "column": column,
                    "type": "categorical",
                    "value_counts": value_counts.to_dict(),
                    "unique_values": int(col_data.nunique())
                }
        else:
            # All numeric columns
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            distributions = {}
            
            for col in numeric_cols[:10]:  # Limit to first 10 columns
                col_data = df[col]
                hist, bins = np.histogram(col_data.dropna(), bins=30)
                distributions[col] = {
                    "histogram": {
                        "bins": bins.tolist(),
                        "counts": hist.tolist()
                    },
                    "stats": {
                        "mean": float(col_data.mean()),
                        "std": float(col_data.std()),
                        "min": float(col_data.min()),
                        "max": float(col_data.max())
                    }
                }
            
            return {"columns": distributions}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating distributions: {str(e)}")

@router.get("/{dataset_id}/visualization/correlation")
async def get_correlation_matrix(dataset_id: str):
    """
    Get correlation matrix heatmap data
    """
    db = get_database()
    
    if not ObjectId.is_valid(dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id)})
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        # Load dataset from GridFS or file system
        df = await load_dataset_from_storage(dataset)
        
        # Get numeric columns only
        numeric_df = df.select_dtypes(include=[np.number])
        
        if len(numeric_df.columns) < 2:
            raise HTTPException(status_code=400, detail="Need at least 2 numeric columns for correlation")
        
        # Calculate correlation matrix
        corr_matrix = numeric_df.corr()
        
        return {
            "columns": corr_matrix.columns.tolist(),
            "matrix": corr_matrix.values.tolist(),
            "correlations": [
                {
                    "feature1": corr_matrix.columns[i],
                    "feature2": corr_matrix.columns[j],
                    "value": float(corr_matrix.iloc[i, j])
                }
                for i in range(len(corr_matrix.columns))
                for j in range(i+1, len(corr_matrix.columns))
                if abs(corr_matrix.iloc[i, j]) > 0.3  # Only return significant correlations
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating correlation matrix: {str(e)}")

@router.get("/{dataset_id}/visualization/scatter")
async def get_scatter_data(dataset_id: str, x_column: str, y_column: str):
    """
    Get scatter plot data for two columns
    """
    db = get_database()
    
    if not ObjectId.is_valid(dataset_id):
        raise HTTPException(status_code=400, detail="Invalid dataset ID")
    
    dataset = await db.datasets.find_one({"_id": ObjectId(dataset_id)})
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        # Load dataset from GridFS or file system
        df = await load_dataset_from_storage(dataset)
        
        if x_column not in df.columns or y_column not in df.columns:
            raise HTTPException(status_code=400, detail="Column not found")
        
        x_data = df[x_column].dropna()
        y_data = df[y_column].dropna()
        
        # Sample if too many points (limit to 1000 for performance)
        if len(x_data) > 1000:
            sample_idx = np.random.choice(len(x_data), 1000, replace=False)
            x_data = x_data.iloc[sample_idx]
            y_data = y_data.iloc[sample_idx]
        
        return {
            "x_column": x_column,
            "y_column": y_column,
            "data": [
                {"x": float(x), "y": float(y)}
                for x, y in zip(x_data, y_data)
                if pd.notna(x) and pd.notna(y)
            ],
            "correlation": float(df[[x_column, y_column]].corr().iloc[0, 1]) if pd.api.types.is_numeric_dtype(df[x_column]) and pd.api.types.is_numeric_dtype(df[y_column]) else None
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating scatter plot: {str(e)}")