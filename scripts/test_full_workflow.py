#!/usr/bin/env python3
"""
Test the complete workflow via API (command line)
Useful for quick testing without UI
"""
import sys
import asyncio
import requests
import json
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

BASE_URL = "http://localhost:8000/api/v1"


def test_workflow():
    """Test complete workflow: Create project -> Upload dataset -> Train models"""
    
    print("="*60)
    print("TESTING COMPLETE WORKFLOW VIA API")
    print("="*60)
    
    # Check if backend is running
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code != 200:
            print("❌ Backend not running! Start it first:")
            print("   cd backend && python start.py")
            return False
        print("✅ Backend is running")
    except Exception as e:
        print(f"❌ Cannot connect to backend: {e}")
        print("   Make sure backend is running: python start.py")
        return False
    
    # Step 1: Create Project
    print("\n" + "="*60)
    print("Step 1: Creating Project")
    print("="*60)
    
    project_data = {
        "name": "House Price Prediction Test",
        "description": "Test project for predicting house prices",
        "prompt": "Predict house prices using XGBoost"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/projects/", json=project_data)
        if response.status_code != 201:
            print(f"❌ Failed to create project: {response.status_code}")
            print(response.text)
            return False
        
        project = response.json()
        # Debug: print full response
        print(f"   DEBUG Response keys: {list(project.keys())}")
        # Handle both "id" and "_id" in response
        project_id = project.get("id") or project.get("_id")
        print(f"✅ Project created: {project['name']}")
        print(f"   ID: {project_id}")
        print(f"   Task Type: {project.get('task_type', 'N/A')}")
        print(f"   Model Type: {project.get('model_type', 'N/A')}")
        
        if not project_id:
            print(f"❌ ERROR: Could not extract project ID!")
            print(f"   Full response: {project}")
            return False
    except Exception as e:
        print(f"❌ Error creating project: {e}")
        return False
    
    # Step 2: Upload Dataset
    print("\n" + "="*60)
    print("Step 2: Uploading Dataset")
    print("="*60)
    
    dataset_path = Path(__file__).parent.parent / "uploads" / "house_prices_100rows_8features.csv"
    
    if not dataset_path.exists():
        print(f"❌ Dataset not found: {dataset_path}")
        print("   Run: python scripts/create_sample_house_dataset.py --rows 100 --features 8")
        return False
    
    try:
        with open(dataset_path, 'rb') as f:
            files = {'file': ('house_prices.csv', f, 'text/csv')}
            data = {
                'name': 'House Prices Test Dataset',
                'target_column': 'price'
            }
            response = requests.post(f"{BASE_URL}/datasets/upload", files=files, data=data)
        
        if response.status_code != 201:
            print(f"❌ Failed to upload dataset: {response.status_code}")
            print(response.text)
            return False
        
        dataset = response.json()
        # Debug: print full response
        print(f"   DEBUG Response keys: {list(dataset.keys())}")
        # Handle both "id" and "_id" in response
        dataset_id = dataset.get("id") or dataset.get("_id")
        print(f"✅ Dataset uploaded: {dataset['name']}")
        print(f"   ID: {dataset_id}")
        print(f"   Rows: {dataset.get('rows', 'N/A')}")
        print(f"   Columns: {dataset.get('columns', 'N/A')}")
        
        if not dataset_id:
            print(f"❌ ERROR: Could not extract dataset ID!")
            print(f"   Full response: {dataset}")
            return False
    except Exception as e:
        print(f"❌ Error uploading dataset: {e}")
        return False
    
    # Step 3: Train Models
    print("\n" + "="*60)
    print("Step 3: Training Models")
    print("="*60)
    print("   This may take 5-10 seconds...")
    
    # Determine model types based on task type (regression vs classification)
    # Get project to check task type
    project_response = requests.get(f"{BASE_URL}/projects/{project_id}")
    if project_response.status_code == 200:
        project_info = project_response.json()
        task_type = project_info.get("task_type", "classification")
    else:
        task_type = "classification"  # Default
    
    # Select appropriate models for task type
    if task_type == "regression":
        model_types = ["random_forest", "xgboost", "linear_regression"]
    else:
        model_types = ["random_forest", "xgboost", "logistic_regression"]
    
    train_data = {
        "project_id": project_id,
        "dataset_id": dataset_id,
        "target_column": "price",
        "model_types": model_types,
        "test_size": 0.2,
        "random_state": 42
    }
    
    try:
        response = requests.post(f"{BASE_URL}/models/train", json=train_data)
        if response.status_code != 201:
            print(f"❌ Failed to train models: {response.status_code}")
            print(response.text)
            return False
        
        result = response.json()
        models = result.get("models", [])
        print(f"✅ Models trained successfully!")
        print(f"   Total models: {len(models)}")
        
        print("\n📊 Model Results:")
        for model in models:
            metrics = model.get("metrics", {})
            print(f"\n   {model.get('model_name', 'Unknown')}:")
            # Handle both 'id' and '_id' in response
            model_id = model.get("id") or model.get("_id") or "N/A"
            print(f"      ID: {model_id}")
            if "r2_score" in metrics:
                print(f"      R² Score: {metrics['r2_score']:.4f}")
            if "mean_absolute_error" in metrics:
                print(f"      MAE: ${metrics['mean_absolute_error']:,.0f}")
            if "accuracy" in metrics:
                print(f"      Accuracy: {metrics['accuracy']:.4f}")
        
        best_model = result.get("best_model_id")
        if best_model:
            print(f"\n🏆 Best Model ID: {best_model}")
        
    except Exception as e:
        print(f"❌ Error training models: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Summary
    print("\n" + "="*60)
    print("✅ WORKFLOW TEST COMPLETED SUCCESSFULLY!")
    print("="*60)
    print(f"\nProject ID: {project_id}")
    print(f"Dataset ID: {dataset_id}")
    print(f"Models Trained: {len(models)}")
    print("\n💡 You can now:")
    print(f"   1. View project in UI: http://localhost:5173/projects/{project_id}")
    if models:
        first_model_id = models[0].get("id") or models[0].get("_id") or "N/A"
        print(f"   2. Get model details: GET /api/v1/models/{first_model_id}")
    print(f"   3. Download models via API or UI")
    
    return True


if __name__ == "__main__":
    success = test_workflow()
    sys.exit(0 if success else 1)

