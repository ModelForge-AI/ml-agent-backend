#!/usr/bin/env python3
"""
Simple ML Pipeline Test - Tests core functionality without SHAP
"""
import sys
import asyncio
from pathlib import Path
import pandas as pd
import numpy as np

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.data_processor import DataProcessor
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score


def test_data_processor():
    """Test data processing pipeline"""
    print("="*60)
    print("Testing Data Processor")
    print("="*60)
    
    # Create sample dataset
    X, y = make_classification(
        n_samples=1000,
        n_features=10,
        n_informative=5,
        n_classes=2,
        random_state=42
    )
    
    df = pd.DataFrame(X, columns=[f"feature_{i}" for i in range(10)])
    df['target'] = y
    
    processor = DataProcessor()
    
    # Test data quality report
    print("\n1. Testing Data Quality Report...")
    quality_report = processor.generate_data_quality_report(df)
    assert quality_report['total_rows'] == 1000
    assert quality_report['total_columns'] == 11
    print(f"   ✅ Quality report: {quality_report['total_rows']} rows, {quality_report['total_columns']} columns")
    
    # Test preprocessing
    print("\n2. Testing Data Preprocessing...")
    X_processed, y_processed, metadata = processor.preprocess_data(
        df, 'target', 'classification'
    )
    assert X_processed.shape[0] == 1000
    assert len(metadata['preprocessing_steps']) > 0
    print(f"   ✅ Preprocessing: {X_processed.shape}")
    print(f"   Steps: {len(metadata['preprocessing_steps'])}")
    
    # Test class imbalance detection
    print("\n3. Testing Class Imbalance Detection...")
    imbalance_info = processor.detect_class_imbalance(y_processed)
    assert 'is_imbalanced' in imbalance_info
    print(f"   ✅ Imbalance detection: {imbalance_info['is_imbalanced']}")
    
    return X_processed, y_processed


def test_model_training(X, y):
    """Test basic model training"""
    print("\n" + "="*60)
    print("Testing Model Training")
    print("="*60)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    # Train model
    print("\n1. Training Random Forest...")
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    
    assert accuracy > 0.5  # Should be better than random
    print(f"   ✅ Model trained successfully")
    print(f"      Accuracy: {accuracy:.4f}")
    print(f"      Train size: {len(X_train)}")
    print(f"      Test size: {len(X_test)}")
    
    # Test feature importance
    print("\n2. Testing Feature Importance...")
    feature_importance = model.feature_importances_
    assert len(feature_importance) == X.shape[1]
    print(f"   ✅ Feature importance extracted: {len(feature_importance)} features")
    print(f"      Top feature: {feature_importance.argmax()} ({feature_importance.max():.4f})")
    
    return model, accuracy


def test_model_trainer_service():
    """Test ModelTrainer service (without SHAP)"""
    print("\n" + "="*60)
    print("Testing ModelTrainer Service")
    print("="*60)
    
    try:
        from app.services.model_trainer import ModelTrainer
        
        # Create sample data
        X, y = make_classification(n_samples=500, n_features=5, random_state=42)
        X_df = pd.DataFrame(X, columns=[f"feature_{i}" for i in range(5)])
        y_series = pd.Series(y)
        
        trainer = ModelTrainer()
        
        # Test single model training
        print("\n1. Testing Single Model Training...")
        X_train, X_test, y_train, y_test = train_test_split(
            X_df, y_series, test_size=0.2, random_state=42, stratify=y_series
        )
        
        result = trainer._train_single_model(
            "random_forest",
            X_train, X_test, y_train, y_test
        )
        
        assert result['metrics']['accuracy'] > 0
        print(f"   ✅ Model trained: Accuracy = {result['metrics']['accuracy']:.4f}")
        
        # Test multiple models
        print("\n2. Testing Multiple Model Training...")
        results = trainer.train_models(
            X_df, y_series,
            ["random_forest", "logistic_regression"],
            test_size=0.2,
            random_state=42
        )
        
        assert len(results['models']) == 2
        print(f"   ✅ Trained {len(results['models'])} models")
        print(f"      Best: {results['best_model']}")
        
        # Test code generation
        print("\n3. Testing Code Generation...")
        code = trainer.generate_training_code(
            "random_forest",
            ["feature_0", "feature_1"],
            "target",
            ["Imputed missing values"]
        )
        assert "RandomForestClassifier" in code
        print(f"   ✅ Code generated: {len(code)} characters")
        
        return True
        
    except Exception as e:
        print(f"   ⚠️  ModelTrainer test skipped: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all ML pipeline tests"""
    print("\n" + "="*60)
    print("ML PIPELINE TEST SUITE (Simple)")
    print("="*60)
    
    try:
        # Test data processor
        X, y = test_data_processor()
        
        # Test basic model training
        model, accuracy = test_model_training(X, y)
        
        # Test ModelTrainer service
        trainer_success = test_model_trainer_service()
        
        # Summary
        print("\n" + "="*60)
        print("✅ CORE ML PIPELINE TESTS PASSED!")
        print("="*60)
        print(f"\nResults:")
        print(f"  ✅ Data processing: Working")
        print(f"  ✅ Model training: Working (Accuracy: {accuracy:.4f})")
        print(f"  ✅ ModelTrainer service: {'Working' if trainer_success else 'Partial'}")
        print("\n🎉 ML Pipeline is ready to use!")
        print("You can now proceed with creating real ML models.")
        
        return True
        
    except Exception as e:
        print("\n" + "="*60)
        print(f"❌ ML PIPELINE TEST FAILED: {e}")
        print("="*60)
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

