"""
Sample Datasets Endpoint - Provides pre-loaded datasets for users to try
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import List
from datetime import datetime
import pandas as pd
import os
import numpy as np
from bson import ObjectId

from app.core.database import get_database
from app.core.config import settings
from app.core.dependencies import get_current_user_id
from app.schemas.dataset import DatasetResponse
from app.services.data_processor import DataProcessor

router = APIRouter()

# Sample dataset definitions
SAMPLE_DATASETS = [
    {
        "name": "House Prices (Regression)",
        "description": "Predict house prices based on features like size, bedrooms, location, etc.",
        "task_type": "regression",
        "target_column": "price",
        "rows": 500,
        "generate_function": "_generate_house_prices"
    },
    {
        "name": "Iris Classification",
        "description": "Classic ML dataset - classify iris flowers into 3 species",
        "task_type": "classification",
        "target_column": "species",
        "rows": 150,
        "generate_function": "_generate_iris"
    },
    {
        "name": "Customer Churn",
        "description": "Predict whether customers will churn (leave the service)",
        "task_type": "classification",
        "target_column": "churn",
        "rows": 1000,
        "generate_function": "_generate_customer_churn"
    },
    {
        "name": "Titanic Survival",
        "description": "Predict passenger survival on the Titanic",
        "task_type": "classification",
        "target_column": "survived",
        "rows": 891,
        "generate_function": "_generate_titanic"
    }
]


def _generate_house_prices(n_rows=500):
    """Generate synthetic house prices dataset"""
    np.random.seed(42)
    
    data = {
        'sqft_living': np.random.randint(500, 5000, n_rows),
        'sqft_lot': np.random.randint(1000, 10000, n_rows),
        'bedrooms': np.random.choice([1, 2, 3, 4, 5], n_rows, p=[0.1, 0.2, 0.3, 0.3, 0.1]),
        'bathrooms': np.random.choice([1, 1.5, 2, 2.5, 3, 3.5], n_rows, p=[0.1, 0.2, 0.3, 0.2, 0.15, 0.05]),
        'floors': np.random.choice([1, 1.5, 2, 2.5, 3], n_rows, p=[0.2, 0.3, 0.3, 0.15, 0.05]),
        'year_built': np.random.randint(1950, 2020, n_rows),
        'zipcode': np.random.choice([98101, 98102, 98103, 98104, 98105, 98106, 98107, 98108, 98109, 98110], n_rows),
    }
    
    df = pd.DataFrame(data)
    
    # Generate price based on features (realistic relationship)
    df['price'] = (
        df['sqft_living'] * 200 +
        df['bedrooms'] * 10000 +
        df['bathrooms'] * 15000 +
        (df['year_built'] - 1950) * 500 +
        np.random.normal(0, 50000, n_rows)
    ).astype(int)
    
    # Ensure positive prices
    df['price'] = df['price'].clip(lower=100000)
    
    return df


def _generate_iris(n_rows=150):
    """Generate Iris dataset (using sklearn if available, otherwise synthetic)"""
    try:
        from sklearn.datasets import load_iris
        iris = load_iris()
        df = pd.DataFrame(iris.data, columns=iris.feature_names)
        df['species'] = iris.target
        df['species'] = df['species'].map({0: 'setosa', 1: 'versicolor', 2: 'virginica'})
        return df
    except ImportError:
        # Fallback synthetic generation
        np.random.seed(42)
        n_per_class = n_rows // 3
        
        data = []
        for species, multiplier in [('setosa', 1), ('versicolor', 1.5), ('virginica', 2)]:
            for _ in range(n_per_class):
                data.append({
                    'sepal_length': np.random.normal(5 + multiplier, 0.5),
                    'sepal_width': np.random.normal(3 + multiplier * 0.3, 0.3),
                    'petal_length': np.random.normal(1 + multiplier * 2, 0.5),
                    'petal_width': np.random.normal(0.2 + multiplier * 0.8, 0.2),
                    'species': species
                })
        
        return pd.DataFrame(data)


def _generate_customer_churn(n_rows=1000):
    """Generate synthetic customer churn dataset"""
    np.random.seed(42)
    
    data = {
        'age': np.random.randint(18, 80, n_rows),
        'tenure': np.random.randint(0, 60, n_rows),
        'monthly_charges': np.random.uniform(20, 120, n_rows),
        'total_charges': np.random.uniform(0, 7000, n_rows),
        'contract_type': np.random.choice(['Month-to-month', 'One year', 'Two year'], n_rows, p=[0.5, 0.3, 0.2]),
        'payment_method': np.random.choice(['Electronic check', 'Mailed check', 'Bank transfer', 'Credit card'], n_rows),
        'internet_service': np.random.choice(['DSL', 'Fiber optic', 'No'], n_rows, p=[0.4, 0.4, 0.2]),
        'device_protection': np.random.choice(['Yes', 'No'], n_rows, p=[0.5, 0.5]),
        'tech_support': np.random.choice(['Yes', 'No'], n_rows, p=[0.4, 0.6]),
    }
    
    df = pd.DataFrame(data)
    
    # Generate churn based on features
    churn_prob = (
        (df['tenure'] < 12) * 0.3 +
        (df['contract_type'] == 'Month-to-month') * 0.2 +
        (df['monthly_charges'] > 80) * 0.15 +
        np.random.random(n_rows) * 0.35
    )
    
    df['churn'] = (churn_prob > 0.5).astype(int)
    df['churn'] = df['churn'].map({0: 'No', 1: 'Yes'})
    
    return df


def _generate_titanic(n_rows=891):
    """Generate synthetic Titanic dataset"""
    np.random.seed(42)
    
    data = {
        'pclass': np.random.choice([1, 2, 3], n_rows, p=[0.25, 0.25, 0.5]),
        'sex': np.random.choice(['male', 'female'], n_rows, p=[0.65, 0.35]),
        'age': np.random.randint(1, 80, n_rows).astype(float),
        'sibsp': np.random.choice([0, 1, 2, 3, 4], n_rows, p=[0.68, 0.22, 0.07, 0.02, 0.01]),
        'parch': np.random.choice([0, 1, 2, 3, 4], n_rows, p=[0.76, 0.13, 0.08, 0.02, 0.01]),
        'fare': np.random.uniform(0, 300, n_rows),
        'embarked': np.random.choice(['S', 'C', 'Q'], n_rows, p=[0.72, 0.19, 0.09]),
    }
    
    df = pd.DataFrame(data)
    
    # Add some missing values
    df.loc[df.sample(frac=0.2).index, 'age'] = np.nan
    
    # Generate survival based on features (females and higher class more likely to survive)
    survival_prob = (
        (df['sex'] == 'female') * 0.5 +
        (df['pclass'] == 1) * 0.3 +
        (df['pclass'] == 2) * 0.15 +
        (df['age'] < 16) * 0.2 +
        np.random.random(n_rows) * 0.3
    )
    
    df['survived'] = (survival_prob > 0.5).astype(int)
    
    return df


@router.get("/", response_model=List[dict])
async def list_sample_datasets():
    """List all available sample datasets"""
    return [
        {
            "id": idx,
            "name": ds["name"],
            "description": ds["description"],
            "task_type": ds["task_type"],
            "target_column": ds["target_column"],
            "rows": ds["rows"]
        }
        for idx, ds in enumerate(SAMPLE_DATASETS)
    ]


@router.post("/{sample_id}/create", response_model=DatasetResponse)
async def create_sample_dataset(sample_id: int, user_id: str = Depends(get_current_user_id)):
    """
    Create a dataset from a sample dataset
    """
    if sample_id < 0 or sample_id >= len(SAMPLE_DATASETS):
        raise HTTPException(status_code=404, detail="Sample dataset not found")
    
    sample_config = SAMPLE_DATASETS[sample_id]
    generate_func = globals()[sample_config["generate_function"]]
    
    db = get_database()
    
    try:
        # Generate the dataset
        df = generate_func(sample_config["rows"])
        
        # Save to file
        samples_dir = os.path.join(settings.UPLOAD_DIR, "samples")
        os.makedirs(samples_dir, exist_ok=True)
        
        file_path = os.path.join(samples_dir, f"sample_{sample_id}_{datetime.utcnow().timestamp()}.csv")
        df.to_csv(file_path, index=False)
        
        # Generate data quality report
        processor = DataProcessor()
        quality_report = processor.generate_data_quality_report(df)
        
        # Create dataset document with user_id
        dataset_doc = {
            "name": sample_config["name"],
            "source": "sample",
            "file_path": file_path,
            "file_size": os.path.getsize(file_path),
            "rows": len(df),
            "columns": len(df.columns),
            "column_names": df.columns.tolist(),
            "column_types": df.dtypes.astype(str).to_dict(),
            "target_column": sample_config["target_column"],
            "user_id": ObjectId(user_id),
            "created_at": datetime.utcnow(),
            "data_quality_report": quality_report,
            "metadata": {
                "sample_id": sample_id,
                "description": sample_config["description"],
                "task_type": sample_config["task_type"]
            }
        }
        
        result = await db.datasets.insert_one(dataset_doc)
        dataset_doc["_id"] = str(result.inserted_id)
        
        return DatasetResponse(**dataset_doc)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating sample dataset: {str(e)}")

