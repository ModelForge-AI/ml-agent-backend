from typing import List
import pandas as pd

def validate_dataset(df: pd.DataFrame) -> List[str]:
    """
    Validate dataset and return list of issues
    """
    issues = []
    
    # Check minimum rows
    if len(df) < 50:
        issues.append("Dataset has fewer than 50 rows. Results may not be reliable.")
    
    # Check for completely empty columns
    empty_cols = df.columns[df.isnull().all()].tolist()
    if empty_cols:
        issues.append(f"Columns with all missing values: {', '.join(empty_cols)}")
    
    # Check for high missing value percentage
    missing_pct = (df.isnull().sum() / len(df)) * 100
    high_missing = missing_pct[missing_pct > 50].index.tolist()
    if high_missing:
        issues.append(f"Columns with >50% missing values: {', '.join(high_missing)}")
    
    # Check for single unique value columns
    single_value_cols = [col for col in df.columns if df[col].nunique() == 1]
    if single_value_cols:
        issues.append(f"Columns with only one unique value: {', '.join(single_value_cols)}")
    
    return issues

def validate_target_column(df: pd.DataFrame, target_column: str, task_type: str) -> List[str]:
    """
    Validate target column for ML task
    """
    issues = []
    
    if target_column not in df.columns:
        issues.append(f"Target column '{target_column}' not found in dataset")
        return issues
    
    target_data = df[target_column]
    
    # Check for missing values in target
    if target_data.isnull().any():
        missing_count = target_data.isnull().sum()
        issues.append(f"Target column has {missing_count} missing values")
    
    # Task-specific validation
    if task_type == "classification":
        n_classes = target_data.nunique()
        if n_classes < 2:
            issues.append("Classification requires at least 2 classes")
        elif n_classes > 20:
            issues.append(f"Too many classes ({n_classes}). Consider reducing or using regression.")
    
    return issues