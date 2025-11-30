# 💾 Storage Explanation: Datasets & Trained Models

## 📁 How Datasets Are Saved

### 1. **File Storage (Physical Files)**

**Location:**
```
backend/uploads/
├── 20241201_143022_my_dataset.csv
├── 20241201_150345_customer_data.xlsx
└── ...
```

**Process:**
1. User uploads file via API: `POST /api/v1/datasets/upload`
2. File is saved using `save_upload_file()` function
3. Unique filename generated: `{timestamp}_{original_filename}`
4. File saved to `./uploads/` directory (relative to backend folder)

**Code:**
```python
# backend/app/utils/file_handlers.py
async def save_upload_file(upload_file: UploadFile, destination_dir: str) -> str:
    # Create directory if needed
    os.makedirs(destination_dir, exist_ok=True)
    
    # Generate unique filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{upload_file.filename}"
    file_path = os.path.join(destination_dir, filename)
    
    # Save file asynchronously
    async with aiofiles.open(file_path, 'wb') as f:
        content = await upload_file.read()
        await f.write(content)
    
    return file_path  # Returns: "./uploads/20241201_143022_dataset.csv"
```

**Example:**
- Original filename: `my_data.csv`
- Saved as: `20241201_143022_my_data.csv`
- Full path: `C:\Users\Acer\ml-agent-platform\backend\uploads\20241201_143022_my_data.csv`

---

### 2. **MongoDB Metadata Storage**

**Collection:** `datasets`

**What Gets Stored:**
```javascript
{
  "_id": ObjectId("..."),
  "name": "My Dataset",
  "source": "upload",  // or "synthetic"
  "file_path": "./uploads/20241201_143022_my_data.csv",  // Relative path
  "file_size": 524288,  // Bytes
  "rows": 1000,
  "columns": 15,
  "column_names": ["feature_1", "feature_2", "target"],
  "column_types": {
    "feature_1": "float64",
    "feature_2": "int64",
    "target": "object"
  },
  "target_column": "target",
  "created_at": ISODate("2024-12-01T14:30:22Z"),
  "data_quality_report": {
    "total_rows": 1000,
    "total_columns": 15,
    "missing_values": {...},
    "duplicate_rows": 5,
    "data_types": {...}
  }
}
```

**Code:**
```python
# backend/app/api/endpoints/datasets.py
dataset_doc = {
    "name": name,
    "source": "upload",
    "file_path": file_path,  # Saved file path
    "file_size": os.path.getsize(file_path),
    "rows": len(df),
    "columns": len(df.columns),
    "column_names": df.columns.tolist(),
    "column_types": df.dtypes.astype(str).to_dict(),
    "target_column": target_column,
    "created_at": datetime.utcnow(),
    "data_quality_report": quality_report
}

# Save to MongoDB
result = await db.datasets.insert_one(dataset_doc)
```

---

## 🤖 How Trained Models Are Saved

### 1. **Model File Storage (Physical Files)**

**Location:**
```
backend/uploads/models/
└── {project_id}/
    ├── random_forest_1733056222.12345.pkl
    ├── logistic_regression_1733056250.67890.pkl
    └── xgboost_1733056280.23456.pkl
```

**Process:**
1. After training, model object is saved as `.pkl` (pickle) file
2. Directory structure: `uploads/models/{project_id}/`
3. Filename format: `{model_type}_{timestamp}.pkl`
4. Uses Python's `pickle` module to serialize the model

**Code:**
```python
# backend/app/api/endpoints/models.py
for model_type, result in training_results["models"].items():
    # Create directory for this project's models
    model_dir = os.path.join(settings.UPLOAD_DIR, "models", request.project_id)
    os.makedirs(model_dir, exist_ok=True)
    
    # Generate unique filename with timestamp
    model_filename = f"{model_type}_{datetime.now().timestamp()}.pkl"
    model_path = os.path.join(model_dir, model_filename)
    
    # Save model using ModelTrainer
    model_size = trainer.save_model(result["model"], model_path)
```

**Save Model Function:**
```python
# backend/app/services/model_trainer.py
def save_model(self, model, file_path: str) -> int:
    """Save trained model to disk"""
    with open(file_path, 'wb') as f:
        pickle.dump(model, f)
    return os.path.getsize(file_path)  # Returns file size in bytes
```

**Example:**
- Project ID: `507f1f77bcf86cd799439011`
- Model Type: `random_forest`
- Timestamp: `1733056222.12345`
- Saved as: `uploads/models/507f1f77bcf86cd799439011/random_forest_1733056222.12345.pkl`

---

### 2. **MongoDB Metadata Storage**

**Collection:** `models`

**What Gets Stored:**
```javascript
{
  "_id": ObjectId("..."),
  "project_id": "507f1f77bcf86cd799439011",
  "model_name": "Random Forest Model",
  "model_type": "random_forest",
  "algorithm": "random_forest",
  "status": "completed",
  "training_time": 2.45,  // seconds
  "dataset_id": "507f1f77bcf86cd799439012",
  "train_size": 800,
  "test_size": 200,
  
  // Performance Metrics
  "metrics": {
    "accuracy": 0.95,
    "precision": 0.94,
    "recall": 0.96,
    "f1_score": 0.95,
    "roc_auc": 0.98
  },
  "confusion_matrix": [[180, 10], [0, 10]],
  "classification_report": {...},
  
  // Model Explainability
  "feature_importance": {
    "feature_1": 0.35,
    "feature_2": 0.28,
    "feature_3": 0.15
  },
  "shap_values": [...],  // Optional, if available
  
  // File Information
  "model_path": "./uploads/models/507f1f77bcf86cd799439011/random_forest_1733056222.12345.pkl",
  "model_size": 524288,  // Bytes
  
  // Generated Code
  "training_code": "# Training code...",
  "prediction_code": "# Prediction code...",
  
  // Metadata
  "created_at": ISODate("2024-12-01T14:30:22Z"),
  "preprocessing_metadata": {
    "feature_names": ["feature_1", "feature_2"],
    "preprocessing_steps": ["Imputed missing values", "Scaled features"]
  },
  "class_imbalance": {
    "is_imbalanced": false,
    "class_distribution": {...}
  }
}
```

**Code:**
```python
# backend/app/api/endpoints/models.py
model_doc = {
    "project_id": request.project_id,
    "model_name": f"{model_type.replace('_', ' ').title()} Model",
    "model_type": model_type,
    "algorithm": model_type,
    "status": "completed",
    "training_time": result["training_time"],
    "dataset_id": request.dataset_id,
    "train_size": training_results["train_size"],
    "test_size": training_results["test_size"],
    "metrics": result["metrics"],
    "confusion_matrix": result["confusion_matrix"],
    "classification_report": result["classification_report"],
    "feature_importance": result["feature_importance"],
    "shap_values": result["shap_values"],
    "model_path": model_path,  # Path to .pkl file
    "model_size": model_size,
    "training_code": training_code,
    "prediction_code": prediction_code,
    "created_at": datetime.utcnow(),
    "preprocessing_metadata": preprocessing_metadata,
    "class_imbalance": imbalance_info
}

# Save to MongoDB
result = await db.models.insert_one(model_doc)
```

---

## 📊 Complete Storage Flow

### Dataset Upload Flow:
```
1. User uploads file
   ↓
2. File saved to: ./uploads/{timestamp}_{filename}
   ↓
3. File analyzed (read, quality report generated)
   ↓
4. Metadata saved to MongoDB (datasets collection)
   ↓
5. Response returned with dataset ID
```

### Model Training Flow:
```
1. User requests model training
   ↓
2. Dataset loaded from file_path in MongoDB
   ↓
3. Data preprocessed
   ↓
4. Models trained (Random Forest, XGBoost, etc.)
   ↓
5. For each model:
   a. Model saved to: ./uploads/models/{project_id}/{model_type}_{timestamp}.pkl
   b. Metrics, SHAP, feature importance calculated
   c. Training & prediction code generated
   d. All metadata saved to MongoDB (models collection)
   ↓
6. Response returned with all model details
```

---

## 🔍 Key Points

### **Why Two Storage Locations?**

1. **File System (Physical Files):**
   - **Datasets:** Need original data files for loading during training
   - **Models:** Need `.pkl` files to reload models for predictions
   - **Fast access** for file operations

2. **MongoDB (Metadata):**
   - **Quick queries:** Find datasets/models by name, project, date
   - **Rich information:** Metrics, quality reports, code, etc.
   - **Relationships:** Link datasets to projects, models to projects/datasets
   - **Search & filter:** Easy to find what you need

### **File Paths:**

- **Storage:** Relative paths stored in MongoDB (e.g., `./uploads/...`)
- **Access:** Backend uses these paths to load files
- **Download:** API endpoints read files from these paths to serve downloads

### **Organization:**

```
backend/uploads/
├── dataset_1.csv           # Original datasets
├── dataset_2.xlsx
└── models/
    ├── project_id_1/
    │   ├── random_forest_123.pkl
    │   └── xgboost_456.pkl
    └── project_id_2/
        └── logistic_regression_789.pkl
```

### **Future Cloud Storage:**

The code is prepared for cloud storage (DigitalOcean Spaces, AWS S3):

```python
# In config.py
STORAGE_PROVIDER: str = "local"  # Can be "local", "aws", "digitalocean"

# Future implementation:
if settings.STORAGE_PROVIDER == "digitalocean":
    # Upload to cloud storage
    cloud_path = upload_to_spaces(file_path, "datasets/...")
    # Store cloud_path in MongoDB instead
```

---

## 📝 Summary

| Item | Physical File | MongoDB Metadata |
|------|--------------|------------------|
| **Datasets** | `./uploads/{timestamp}_{filename}` | `datasets` collection |
| **Models** | `./uploads/models/{project_id}/{type}_{timestamp}.pkl` | `models` collection |
| **Projects** | N/A | `projects` collection |

**Both are needed:**
- Files store the actual data/models
- MongoDB stores metadata for quick access and queries

---

**All paths are relative to the `backend/` directory!**

