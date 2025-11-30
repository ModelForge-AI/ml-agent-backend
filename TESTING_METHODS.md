# 🧪 Testing Methods: UI vs Commands

## 🎯 **Recommended: Test from UI** ⭐

### **Why UI Testing is Better:**

✅ **Full End-to-End Test**
- Tests complete user workflow
- Validates frontend-backend integration
- See actual user experience

✅ **Visual Feedback**
- See results in charts/graphs
- Better understanding of outputs
- Interactive exploration

✅ **Real-World Usage**
- How users will actually use it
- Test all UI components
- Catch UI bugs early

✅ **Better for Demo/Testing**
- Can show to others
- Document user journey
- Test complete features

---

## 🚀 **Method 1: UI Testing (Recommended)**

### **Step 1: Start Backend**
```bash
cd backend
.\venv\Scripts\activate
python start.py
```
**Expected:** Server running on `http://localhost:8000`

### **Step 2: Start Frontend**
```bash
cd frontend
npm run dev
```
**Expected:** Frontend running on `http://localhost:5173`

### **Step 3: Open Browser**
Go to: `http://localhost:5173`

### **Step 4: Test Workflow**

1. **Create Project:**
   - Click "Create Project" or go to `/projects/new`
   - Name: "House Price Prediction"
   - Prompt: **"Predict house prices using XGBoost"**
   - Click Create

2. **Upload Dataset:**
   - Go to Datasets page
   - Click "Upload Dataset"
   - Select: `backend/uploads/house_prices_100rows_8features.csv`
   - Name: "House Prices Test"
   - Target Column: `price`
   - Upload

3. **Train Models:**
   - Go to Projects page
   - Click on your project
   - Select the dataset
   - Click "Train Models"
   - Wait for training (5-10 seconds)

4. **View Results:**
   - See model comparison
   - Check metrics
   - View feature importance
   - Download models/code

---

## 💻 **Method 2: Command Line / API Testing**

### **Use This For:**
- ✅ Quick debugging
- ✅ Testing specific endpoints
- ✅ Checking API responses
- ✅ Scripted testing

### **Step 1: Start Backend Only**
```bash
cd backend
.\venv\Scripts\activate
python start.py
```

### **Step 2: Test with curl/Postman/Python**

#### **Option A: Using Python Script**
```bash
python scripts/test_api_house_prediction.py
```

#### **Option B: Using curl**
```bash
# Create project
curl -X POST http://localhost:8000/api/v1/projects/ \
  -H "Content-Type: application/json" \
  -d '{"name":"House Prediction","prompt":"Predict house prices using XGBoost"}'

# Upload dataset
curl -X POST http://localhost:8000/api/v1/datasets/upload \
  -F "file=@uploads/house_prices_100rows_8features.csv" \
  -F "name=House Prices" \
  -F "target_column=price"

# Train models
curl -X POST http://localhost:8000/api/v1/models/train \
  -H "Content-Type: application/json" \
  -d '{"project_id":"...","dataset_id":"...","model_types":["xgboost"]}'
```

---

## 📊 **Comparison**

| Aspect | UI Testing | Command Testing |
|--------|-----------|-----------------|
| **Setup** | Need both frontend & backend | Backend only |
| **Speed** | Slower (full stack) | Faster |
| **Visual** | ✅ Charts, graphs, UI | ❌ JSON responses |
| **Real Usage** | ✅ Actual user flow | ❌ Technical testing |
| **Debugging** | Harder (multiple layers) | Easier (direct API) |
| **Best For** | **End-to-end testing** | **API debugging** |

---

## 🎯 **My Recommendation**

### **For Your First Test: Use UI** ⭐

**Why:**
1. You built a full frontend - test it!
2. See the complete workflow
3. Better understanding of the system
4. More satisfying to see results visually
5. Catch any UI issues

### **Quick Steps:**
```bash
# Terminal 1: Backend
cd backend
.\venv\Scripts\activate
python start.py

# Terminal 2: Frontend
cd frontend
npm run dev

# Browser: http://localhost:5173
```

### **If UI Has Issues: Fall Back to Commands**

If you encounter frontend problems, use commands to:
- Verify backend works
- Test individual endpoints
- Debug specific issues

---

## 🔧 **Quick Command Test Script**

I'll create a test script for command-line testing:

```bash
python scripts/test_full_workflow.py
```

This will:
1. Create a project
2. Upload the dataset
3. Train models
4. Show results

Use this if you want to test without UI!

---

## ✅ **Final Answer**

**Test from UI first!** 

It's the most complete test and shows the full system working. Use commands only if you need to debug specific issues or test individual endpoints.

**Ready to test?**
1. Start backend: `python start.py`
2. Start frontend: `npm run dev`
3. Open browser: `http://localhost:5173`
4. Follow the workflow above!

