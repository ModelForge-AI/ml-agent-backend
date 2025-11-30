import os
import aiofiles
from fastapi import UploadFile
from typing import Tuple
import pandas as pd
import numpy as np
from sklearn.datasets import make_classification, make_regression
from datetime import datetime

async def save_upload_file(upload_file: UploadFile, destination_dir: str) -> str:
    """
    Save uploaded file to disk
    """
    # Create destination directory if it doesn't exist
    os.makedirs(destination_dir, exist_ok=True)
    
    # Generate unique filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{upload_file.filename}"
    file_path = os.path.join(destination_dir, filename)
    
    # Save file
    async with aiofiles.open(file_path, 'wb') as f:
        content = await upload_file.read()
        await f.write(content)
    
    return file_path

def generate_synthetic_data(
    rows: int = 1000,
    task_type: str = "classification",
    n_features: int = 10,
    n_classes: int = 2,
    noise: float = 0.1
) -> Tuple[pd.DataFrame, str]:
    """
    Generate synthetic dataset for testing
    
    Returns:
        - DataFrame with features and target
        - Target column name
    """
    if task_type == "classification":
        X, y = make_classification(
            n_samples=rows,
            n_features=n_features,
            n_informative=max(2, n_features // 2),
            n_redundant=max(0, n_features // 4),
            n_classes=n_classes,
            random_state=42,
            flip_y=noise
        )
        target_name = "target_class"
    else:  # regression
        X, y = make_regression(
            n_samples=rows,
            n_features=n_features,
            n_informative=max(2, n_features // 2),
            noise=noise * 10,
            random_state=42
        )
        target_name = "target_value"
    
    # Create DataFrame
    feature_names = [f"feature_{i+1}" for i in range(n_features)]
    df = pd.DataFrame(X, columns=feature_names)
    df[target_name] = y
    
    return df, target_name