"""
Utility functions for loading datasets from GridFS or file system
"""
import pandas as pd
import os
import io
from fastapi import HTTPException
from app.services.storage import storage as gridfs_storage


async def load_dataset_from_storage(dataset: dict) -> pd.DataFrame:
    """
    Load a dataset DataFrame from GridFS or file system (backward compatibility)
    
    Args:
        dataset: Dataset document from MongoDB
        
    Returns:
        pd.DataFrame: Loaded dataset
        
    Raises:
        HTTPException: If dataset file not found
    """
    # Try GridFS first (new storage method)
    file_id = dataset.get("file_id")
    if file_id:
        try:
            file_content, metadata = await gridfs_storage.download_file(file_id)
            # Detect file type from metadata or filename
            filename = metadata.get("filename", "")
            if filename.endswith('.csv'):
                return pd.read_csv(io.BytesIO(file_content))
            elif filename.endswith(('.xlsx', '.xls')):
                return pd.read_excel(io.BytesIO(file_content))
            else:
                # Default to CSV
                return pd.read_csv(io.BytesIO(file_content))
        except Exception as e:
            # If GridFS fails, fall back to file system
            pass
    
    # Fallback to file system (backward compatibility)
    file_path = dataset.get("file_path")
    if file_path and os.path.exists(file_path):
        if file_path.endswith('.csv'):
            return pd.read_csv(file_path)
        elif file_path.endswith(('.xlsx', '.xls')):
            return pd.read_excel(file_path)
        else:
            # Default to CSV
            return pd.read_csv(file_path)
    
    # Neither GridFS nor file system worked
    raise HTTPException(
        status_code=404,
        detail="Dataset file not found in storage"
    )

