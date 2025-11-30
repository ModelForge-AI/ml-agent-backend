# 📊 Dataset Testing Guide: House Price Prediction

## 🎯 Recommended Dataset Sizes for Testing

### **For Quick Testing (Fast iteration):**
- **Rows:** 50-100
- **Features:** 7-8
- **Time:** ~5-10 seconds to train
- **Best for:** Quick validation that everything works

### **For Better Testing (More realistic):**
- **Rows:** 100-200
- **Features:** 8-10
- **Time:** ~10-30 seconds to train
- **Best for:** Getting meaningful results and testing full pipeline

### **For Production-like Testing:**
- **Rows:** 500-1000+
- **Features:** 8-15
- **Time:** ~30-60 seconds to train
- **Best for:** Real performance evaluation

---

## 🏠 House Price Prediction - Feature Recommendations

### **Minimum 7 Features (Good for testing):**
1. **bedrooms** - Number of bedrooms (1-5)
2. **bathrooms** - Number of bathrooms (1-4)
3. **sqft_living** - Living area square footage
4. **sqft_lot** - Lot size square footage
5. **year_built** - Year the house was built
6. **floors** - Number of floors
7. **grade** - Overall quality grade (1-13)

### **Recommended 8-9 Features:**
Add to above:
8. **condition** - Condition rating (1-5)
9. **waterfront** - Has waterfront (0 or 1) [Optional]

### **Extended 10+ Features:**
Add to above:
10. **zipcode** - Location zipcode
11. **view** - View quality (0-4)
12. **age** - House age (calculated from year_built)

---

## 📝 My Recommendation for Your Test

### **Best Starting Point:**
```
Rows: 100
Features: 8
Target: price
```

**Why:**
- ✅ Fast to train (~5-10 seconds)
- ✅ Enough data for meaningful results
- ✅ Good feature count for XGBoost
- ✅ Easy to validate results

### **Features to Include:**
1. bedrooms
2. bathrooms
3. sqft_living
4. sqft_lot
5. year_built
6. floors
7. grade
8. condition
9. **price** (target column)

---

## 🚀 Quick Start: Create Sample Dataset

### **Option 1: Use the Script (Recommended)**

```bash
cd backend
.\venv\Scripts\activate
python scripts/create_sample_house_dataset.py --rows 100 --features 8
```

This creates: `backend/uploads/house_prices_100rows_8features.csv`

### **Option 2: Create Your Own CSV**

**CSV Format:**
```csv
bedrooms,bathrooms,sqft_living,sqft_lot,year_built,floors,grade,condition,price
3,2,1500,5000,2000,2,7,5,350000
4,3,2500,8000,2010,2,9,5,550000
2,1,1000,3000,1995,1,6,4,200000
```

**Minimum Required:**
- At least **50 rows** for train/test split to work
- **7-8 features** minimum
- **1 target column** (price)

---

## 📊 Data Splitting (Automatic)

When you train, the system automatically:
- **Splits:** 80% train, 20% test (default)
- **With 100 rows:** 80 training, 20 testing
- **With 50 rows:** 40 training, 10 testing (minimum recommended)

---

## ✅ Test Scenarios

### **Scenario 1: Quick Test (50 rows, 7 features)**
```
✓ Very fast (< 5 seconds)
✓ Good for: Basic functionality test
⚠️ Results may vary (small dataset)
```

### **Scenario 2: Standard Test (100 rows, 8 features)** ⭐ RECOMMENDED
```
✓ Fast (5-10 seconds)
✓ Good results
✓ Perfect for development/testing
✓ Good balance of speed and quality
```

### **Scenario 3: Realistic Test (200 rows, 9 features)**
```
✓ Moderate time (10-20 seconds)
✓ Better model performance
✓ More realistic evaluation
```

---

## 🎯 Example Workflow

### **Step 1: Create Sample Dataset**
```bash
python scripts/create_sample_house_dataset.py --rows 100 --features 8
```

### **Step 2: Upload via Frontend**
1. Go to Datasets page
2. Click "Upload Dataset"
3. Select the CSV file
4. Name: "House Prices Test"
5. Target Column: `price`
6. Upload

### **Step 3: Create Project**
1. Go to Projects page
2. Click "Create Project"
3. Prompt: **"Predict house prices using XGBoost"**
4. Name: "House Price Prediction"

### **Step 4: Train Models**
1. Go to project detail page
2. Select the dataset
3. Click "Train Models"
4. Wait for training to complete
5. View results!

---

## 📈 Expected Results

### **With 100 rows, 8 features:**
- **Training time:** 5-10 seconds
- **Accuracy (R² Score):** 0.85-0.95 (good!)
- **Mean Absolute Error:** ~$30,000-$50,000
- **Models trained:** Random Forest, XGBoost, Logistic Regression

### **Metrics to Look For:**
- ✅ R² Score > 0.8 (good fit)
- ✅ MAE < $50,000 (reasonable error)
- ✅ Feature importance shows which features matter most

---

## 🔍 Feature Importance (What to Expect)

With house prices, typically:
1. **sqft_living** - Most important (bigger = more expensive)
2. **grade** - Quality rating (high impact)
3. **bedrooms/bathrooms** - Size factors
4. **year_built** - Age factor (newer = more expensive)
5. **sqft_lot** - Land size
6. **condition** - Maintenance level

---

## ⚠️ Common Issues & Solutions

### **Issue: "Not enough data"**
**Solution:** Use at least 50 rows (100 recommended)

### **Issue: "Poor model performance"**
**Possible causes:**
- Too few samples (< 50)
- Features don't predict price well
- Need more features or better data

### **Issue: "Training takes too long"**
**Solution:** Reduce rows (100 is good balance)

---

## 💡 Pro Tips

1. **Start with 100 rows, 8 features** - Best balance
2. **Check feature importance** - See which features matter
3. **Compare models** - XGBoost usually wins for regression
4. **Look at R² score** - Should be > 0.8 for good fit
5. **Check predictions** - Are they realistic? (e.g., $100K-$1M for houses)

---

## 📝 Summary

**For your test "Predict house prices using XGBoost":**

✅ **Recommended:**
- **Rows:** 100
- **Features:** 8
- **Target:** price

✅ **Features:**
1. bedrooms
2. bathrooms
3. sqft_living
4. sqft_lot
5. year_built
6. floors
7. grade
8. condition
9. **price** (target)

✅ **Expected Results:**
- Training: 5-10 seconds
- R² Score: 0.85-0.95
- Good model performance

**Run the script to create a sample dataset automatically!** 🚀

