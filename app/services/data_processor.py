import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.impute import SimpleImputer

class DataProcessor:
    """
    Handle data preprocessing, cleaning, and quality reporting
    """
    
    def generate_data_quality_report(self, df: pd.DataFrame) -> Dict:
        """
        Generate comprehensive data quality report
        """
        report = {
            "total_rows": len(df),
            "total_columns": len(df.columns),
            "memory_usage_mb": df.memory_usage(deep=True).sum() / 1024**2,
            "missing_values": {},
            "duplicates": int(df.duplicated().sum()),
            "column_stats": {},
            "data_types": df.dtypes.astype(str).to_dict(),
            "class_balance": None,
            "outliers": {},
            "correlations": None
        }
        
        # Missing values analysis
        missing = df.isnull().sum()
        report["missing_values"] = {
            col: {
                "count": int(missing[col]),
                "percentage": round(missing[col] / len(df) * 100, 2)
            }
            for col in df.columns if missing[col] > 0
        }
        
        # Column statistics
        for col in df.columns:
            col_data = df[col]
            stats = {"type": str(col_data.dtype)}
            
            if pd.api.types.is_numeric_dtype(col_data):
                stats.update({
                    "mean": float(col_data.mean()) if not col_data.isna().all() else None,
                    "median": float(col_data.median()) if not col_data.isna().all() else None,
                    "std": float(col_data.std()) if not col_data.isna().all() else None,
                    "min": float(col_data.min()) if not col_data.isna().all() else None,
                    "max": float(col_data.max()) if not col_data.isna().all() else None,
                    "unique_values": int(col_data.nunique())
                })
                
                # Outlier detection using IQR
                Q1 = col_data.quantile(0.25)
                Q3 = col_data.quantile(0.75)
                IQR = Q3 - Q1
                outliers = col_data[(col_data < Q1 - 1.5 * IQR) | (col_data > Q3 + 1.5 * IQR)]
                if len(outliers) > 0:
                    report["outliers"][col] = {
                        "count": len(outliers),
                        "percentage": round(len(outliers) / len(df) * 100, 2)
                    }
            else:
                stats.update({
                    "unique_values": int(col_data.nunique()),
                    "most_common": col_data.value_counts().head(5).to_dict() if not col_data.isna().all() else {}
                })
            
            report["column_stats"][col] = stats
        
        # Correlation matrix for numeric columns
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 1:
            corr_matrix = df[numeric_cols].corr()
            # Find high correlations
            high_corr = []
            for i in range(len(corr_matrix.columns)):
                for j in range(i+1, len(corr_matrix.columns)):
                    if abs(corr_matrix.iloc[i, j]) > 0.8:
                        high_corr.append({
                            "feature1": corr_matrix.columns[i],
                            "feature2": corr_matrix.columns[j],
                            "correlation": round(float(corr_matrix.iloc[i, j]), 3)
                        })
            report["correlations"] = {"high_correlations": high_corr}
        
        return report
    
    def preprocess_data(
        self,
        df: pd.DataFrame,
        target_column: str,
        task_type: str = "classification"
    ) -> Tuple[pd.DataFrame, pd.Series, Dict]:
        """
        Automatic preprocessing pipeline
        
        Returns:
            - Preprocessed features (X)
            - Target variable (y)
            - Preprocessing metadata
        """
        preprocessing_steps = []
        
        # Separate features and target
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found in dataset")
        
        X = df.drop(columns=[target_column]).copy()
        y = df[target_column].copy()
        
        # 1. Handle missing values
        numeric_cols = X.select_dtypes(include=[np.number]).columns.tolist()
        categorical_cols = X.select_dtypes(include=['object', 'category']).columns.tolist()
        
        if len(numeric_cols) > 0:
            imputer_numeric = SimpleImputer(strategy='median')
            X[numeric_cols] = imputer_numeric.fit_transform(X[numeric_cols])
            preprocessing_steps.append(f"Imputed missing values in {len(numeric_cols)} numeric columns with median")
        
        if len(categorical_cols) > 0:
            imputer_categorical = SimpleImputer(strategy='most_frequent')
            X[categorical_cols] = imputer_categorical.fit_transform(X[categorical_cols])
            preprocessing_steps.append(f"Imputed missing values in {len(categorical_cols)} categorical columns with mode")
        
        # 2. Encode categorical variables
        label_encoders = {}
        for col in categorical_cols:
            le = LabelEncoder()
            X[col] = le.fit_transform(X[col].astype(str))
            label_encoders[col] = le
            preprocessing_steps.append(f"Label encoded column: {col}")
        
        # 3. Encode target variable for classification
        target_encoder = None
        if task_type == "classification":
            if y.dtype == 'object' or y.dtype.name == 'category':
                target_encoder = LabelEncoder()
                y = pd.Series(target_encoder.fit_transform(y), name=target_column)
                preprocessing_steps.append(f"Label encoded target variable")
        
        # 4. Scale numeric features
        scaler = StandardScaler()
        if len(numeric_cols) > 0:
            X[numeric_cols] = scaler.fit_transform(X[numeric_cols])
            preprocessing_steps.append(f"Scaled {len(numeric_cols)} numeric features using StandardScaler")
        
        metadata = {
            "preprocessing_steps": preprocessing_steps,
            "numeric_columns": numeric_cols,
            "categorical_columns": categorical_cols,
            "label_encoders": {k: v.classes_.tolist() for k, v in label_encoders.items()},
            "target_encoder": target_encoder.classes_.tolist() if target_encoder else None,
            "feature_names": X.columns.tolist(),
            "original_shape": df.shape,
            "processed_shape": X.shape
        }
        
        return X, y, metadata
    
    def detect_class_imbalance(self, y: pd.Series, threshold: float = 0.3) -> Dict:
        """
        Detect class imbalance in target variable
        """
        value_counts = y.value_counts()
        total = len(y)
        
        imbalance_info = {
            "is_imbalanced": False,
            "class_distribution": {},
            "minority_class": None,
            "majority_class": None,
            "imbalance_ratio": None
        }
        
        for class_val, count in value_counts.items():
            percentage = count / total
            imbalance_info["class_distribution"][str(class_val)] = {
                "count": int(count),
                "percentage": round(percentage * 100, 2)
            }
        
        if len(value_counts) >= 2:
            min_class = value_counts.idxmin()
            max_class = value_counts.idxmax()
            min_percentage = value_counts[min_class] / total
            
            imbalance_info["minority_class"] = str(min_class)
            imbalance_info["majority_class"] = str(max_class)
            imbalance_info["imbalance_ratio"] = round(value_counts[max_class] / value_counts[min_class], 2)
            
            if min_percentage < threshold:
                imbalance_info["is_imbalanced"] = True
        
        return imbalance_info