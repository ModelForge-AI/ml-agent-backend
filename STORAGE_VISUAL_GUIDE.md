# 💾 Visual Guide: Dataset & Model Storage

## 📁 Storage Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     USER UPLOADS FILE                       │
│              POST /api/v1/datasets/upload                   │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
        ┌───────────────────────────────┐
        │   File Saved to Disk          │
        │   ./uploads/                  │
        │   20241201_143022_data.csv    │
        └───────────────┬───────────────┘
                        │
                        ▼
        ┌───────────────────────────────┐
        │   Metadata Saved to MongoDB   │
        │   Collection: datasets        │
        │   {                           │
        │     "name": "My Dataset",     │
        │     "file_path": "./uploads/  │
        │              20241201...csv", │
        │     "rows": 1000,             │
        │     "quality_report": {...}   │
        │   }                           │
        └───────────────────────────────┘
```

---

## 🤖 Model Training & Storage Flow

```
┌─────────────────────────────────────────────────────────────┐
│           USER REQUESTS MODEL TRAINING                      │
│         POST /api/v1/models/train                           │
│         {                                                    │
│           project_id: "...",                                │
│           dataset_id: "...",                                │
│           model_types: ["random_forest", "xgboost"]         │
│         }                                                    │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
        ┌───────────────────────────────┐
        │   Load Dataset from File      │
        │   Read: ./uploads/...csv      │
        └───────────────┬───────────────┘
                        │
                        ▼
        ┌───────────────────────────────┐
        │   Preprocess Data             │
        │   - Handle missing values     │
        │   - Scale features            │
        │   - Split train/test          │
        └───────────────┬───────────────┘
                        │
                        ▼
        ┌───────────────────────────────┐
        │   Train Multiple Models       │
        │   - Random Forest             │
        │   - XGBoost                   │
        │   - Logistic Regression       │
        └───────────────┬───────────────┘
                        │
                        ▼
        ┌───────────────────────────────┐
        │   For Each Model:             │
        │                               │
        │   1. Save Model File (.pkl)   │
        │      ./uploads/models/        │
        │      {project_id}/            │
        │      random_forest_123.pkl    │
        │                               │
        │   2. Calculate Metrics        │
        │      - Accuracy, F1, etc.     │
        │      - Feature importance     │
        │      - SHAP values            │
        │                               │
        │   3. Generate Code            │
        │      - Training code          │
        │      - Prediction code        │
        │                               │
        │   4. Save to MongoDB          │
        │      Collection: models       │
        └───────────────────────────────┘
```

---

## 📂 Directory Structure

```
backend/
├── uploads/                          # All uploaded files
│   ├── 20241201_143022_dataset1.csv  # Uploaded datasets
│   ├── 20241201_150000_dataset2.xlsx
│   └── models/                       # Trained models
│       ├── 507f1f77bcf86cd799439011/  # Project ID folder
│       │   ├── random_forest_1733056222.123.pkl
│       │   ├── xgboost_1733056250.456.pkl
│       │   └── logistic_regression_1733056280.789.pkl
│       └── 507f1f77bcf86cd799439012/  # Another project
│           └── random_forest_1733057000.000.pkl
│
└── app/
    └── core/
        └── config.py
            └── UPLOAD_DIR = "./uploads"  # Configured here
```

---

## 🗄️ MongoDB Collections

### **`datasets` Collection**
```javascript
{
  "_id": ObjectId("..."),
  "name": "Customer Data",
  "file_path": "./uploads/20241201_143022_customers.csv",  // ← Points to file
  "file_size": 524288,
  "rows": 1000,
  "columns": 15,
  "target_column": "churn",
  "data_quality_report": {
    "missing_values": {...},
    "duplicates": 5
  },
  "created_at": ISODate("2024-12-01T14:30:22Z")
}
```

### **`models` Collection**
```javascript
{
  "_id": ObjectId("..."),
  "project_id": "507f1f77bcf86cd799439011",
  "model_type": "random_forest",
  "model_path": "./uploads/models/507f1f77bcf86cd799439011/random_forest_123.pkl",  // ← Points to file
  "model_size": 1048576,
  "metrics": {
    "accuracy": 0.95,
    "f1_score": 0.94
  },
  "feature_importance": {
    "feature_1": 0.35,
    "feature_2": 0.28
  },
  "training_code": "# Training code...",
  "prediction_code": "# Prediction code...",
  "created_at": ISODate("2024-12-01T14:35:00Z")
}
```

### **`projects` Collection**
```javascript
{
  "_id": ObjectId("507f1f77bcf86cd799439011"),
  "name": "Fraud Detection",
  "status": "completed",
  "metadata": {
    "models_trained": 3
  }
}
```

---

## 🔄 Complete Data Flow Example

### **Step 1: Upload Dataset**
```
User Action: Upload "fraud_data.csv" (500 KB)
    ↓
File Saved: ./uploads/20241201_143022_fraud_data.csv
    ↓
MongoDB: {
  "_id": "dataset_123",
  "name": "Fraud Data",
  "file_path": "./uploads/20241201_143022_fraud_data.csv",
  "file_size": 512000,
  "rows": 10000
}
    ↓
Response: { "id": "dataset_123", ... }
```

### **Step 2: Train Models**
```
User Action: Train Random Forest & XGBoost
    ↓
Load Dataset: Read "./uploads/20241201_143022_fraud_data.csv"
    ↓
Train Models:
  - Random Forest → accuracy: 0.95
  - XGBoost → accuracy: 0.97
    ↓
Save Model Files:
  - ./uploads/models/project_456/random_forest_1733056222.pkl (1 MB)
  - ./uploads/models/project_456/xgboost_1733056250.pkl (1.2 MB)
    ↓
Save to MongoDB: {
  "project_id": "project_456",
  "model_type": "random_forest",
  "model_path": "./uploads/models/project_456/random_forest_1733056222.pkl",
  "metrics": { "accuracy": 0.95 },
  ...
}
```

### **Step 3: Retrieve Model**
```
User Action: Download model or make prediction
    ↓
Read MongoDB: Get model_path from database
    ↓
Load File: Read "./uploads/models/project_456/random_forest_1733056222.pkl"
    ↓
Load Model: pickle.load(file)
    ↓
Use Model: model.predict(new_data)
```

---

## 🎯 Key Takeaways

### **1. Two-Part Storage System**

| Component | Purpose | Location |
|-----------|---------|----------|
| **Physical Files** | Store actual data/models | `./uploads/` directory |
| **MongoDB** | Store metadata, enable queries | MongoDB collections |

### **2. Why Both?**

**Physical Files:**
- ✅ Need actual CSV files to load data
- ✅ Need `.pkl` files to reload models
- ✅ Can't store large files efficiently in MongoDB

**MongoDB:**
- ✅ Fast queries (find by name, date, project)
- ✅ Store metrics, reports, code
- ✅ Link relationships (project → datasets → models)

### **3. File Naming Conventions**

**Datasets:**
```
{timestamp}_{original_filename}
Example: 20241201_143022_my_data.csv
```

**Models:**
```
{model_type}_{unix_timestamp}.pkl
Example: random_forest_1733056222.12345.pkl
```

### **4. Path Storage**

- **Stored in MongoDB:** Relative paths like `./uploads/...`
- **Used by Backend:** Combined with `backend/` directory
- **Example:** `./uploads/data.csv` → `C:\Users\Acer\ml-agent-platform\backend\uploads\data.csv`

### **5. Future Cloud Storage**

Currently using local file system, but prepared for:
- AWS S3
- DigitalOcean Spaces
- Google Cloud Storage

Just change `STORAGE_PROVIDER` in config and implement upload functions!

---

## 📝 Code Locations

| Functionality | File | Function |
|--------------|------|----------|
| **Save uploaded file** | `app/utils/file_handlers.py` | `save_upload_file()` |
| **Save dataset metadata** | `app/api/endpoints/datasets.py` | `upload_dataset()` |
| **Save model file** | `app/services/model_trainer.py` | `save_model()` |
| **Save model metadata** | `app/api/endpoints/models.py` | `train_models()` |
| **Configuration** | `app/core/config.py` | `UPLOAD_DIR` |

---

**Everything is stored relative to the `backend/` directory!**

