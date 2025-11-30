# 📦 Storage Summary: Quick Reference

## 🎯 In Simple Terms

### **Datasets:**
1. **Physical File:** Saved to `backend/uploads/` folder with timestamp
2. **Database Record:** Metadata saved to MongoDB `datasets` collection

### **Models:**
1. **Physical File:** Saved to `backend/uploads/models/{project_id}/` as `.pkl` file
2. **Database Record:** All info saved to MongoDB `models` collection

---

## 📁 Actual Storage Locations

### **Files on Disk:**
```
C:\Users\Acer\ml-agent-platform\backend\
├── uploads\
│   ├── 20241201_143022_my_dataset.csv        ← Dataset files here
│   └── models\
│       └── 507f1f77bcf86cd799439011\         ← Project folder
│           ├── random_forest_1733056222.pkl  ← Model files here
│           └── xgboost_1733056250.pkl
```

### **Database (MongoDB):**
```
Database: ml_agent_db
├── collections/
│   ├── projects      ← Project information
│   ├── datasets      ← Dataset metadata + file path
│   └── models        ← Model metadata + file path
```

---

## 💡 How It Works

### **When You Upload a Dataset:**

```python
# 1. File saved to disk
file_path = "./uploads/20241201_143022_data.csv"

# 2. Metadata saved to MongoDB
{
  "_id": "...",
  "name": "My Dataset",
  "file_path": "./uploads/20241201_143022_data.csv",  # ← Reference to file
  "rows": 1000,
  "columns": 15
}
```

### **When You Train a Model:**

```python
# 1. Model saved to disk (using pickle)
model_path = "./uploads/models/project_123/random_forest_1733056222.pkl"
pickle.dump(trained_model, open(model_path, 'wb'))

# 2. Metadata saved to MongoDB
{
  "_id": "...",
  "project_id": "project_123",
  "model_type": "random_forest",
  "model_path": "./uploads/models/project_123/random_forest_1733056222.pkl",  # ← Reference
  "metrics": {"accuracy": 0.95},
  "feature_importance": {...},
  "training_code": "...",
  "prediction_code": "..."
}
```

---

## 🔍 Why Two Places?

| What | Where | Why |
|------|-------|-----|
| **CSV/Excel files** | Disk (`./uploads/`) | Too large for database, need actual file to read data |
| **Model files (.pkl)** | Disk (`./uploads/models/`) | Binary files, need actual file to reload model |
| **File paths** | MongoDB | Know where files are located |
| **Metadata** | MongoDB | Fast queries, search, relationships |
| **Metrics/Reports** | MongoDB | Easy to retrieve and display |

---

## 📝 Key Code Functions

### **Save Dataset:**
```python
# app/utils/file_handlers.py
file_path = await save_upload_file(file, "./uploads")
# Returns: "./uploads/20241201_143022_file.csv"

# app/api/endpoints/datasets.py
await db.datasets.insert_one({
    "file_path": file_path,  # Store path
    "name": name,
    "rows": len(df)
})
```

### **Save Model:**
```python
# app/services/model_trainer.py
def save_model(self, model, file_path: str):
    with open(file_path, 'wb') as f:
        pickle.dump(model, f)  # Serialize model to file
    return os.path.getsize(file_path)

# app/api/endpoints/models.py
model_path = f"./uploads/models/{project_id}/{model_type}_{timestamp}.pkl"
model_size = trainer.save_model(model, model_path)

await db.models.insert_one({
    "model_path": model_path,  # Store path
    "model_size": model_size,
    "metrics": {...}
})
```

### **Load Dataset:**
```python
# Get from MongoDB
dataset = await db.datasets.find_one({"_id": dataset_id})

# Read file using stored path
df = pd.read_csv(dataset["file_path"])
```

### **Load Model:**
```python
# Get from MongoDB
model_doc = await db.models.find_one({"_id": model_id})

# Load model using stored path
with open(model_doc["model_path"], 'rb') as f:
    model = pickle.load(f)
```

---

## ✅ Summary

**Datasets:**
- File: `./uploads/{timestamp}_{filename}`
- Database: `datasets` collection with file_path reference

**Models:**
- File: `./uploads/models/{project_id}/{type}_{timestamp}.pkl`
- Database: `models` collection with model_path reference

**Both stored in:**
- ✅ Disk (actual files)
- ✅ MongoDB (metadata + file paths)

---

**That's it! Simple two-part storage system! 🎉**

