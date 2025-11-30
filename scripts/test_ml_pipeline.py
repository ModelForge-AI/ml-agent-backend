#!/usr/bin/env python3
"""
Test ML Pipeline - Verify ML components work correctly
"""
import sys
import asyncio
from pathlib import Path
import pandas as pd
import numpy as np

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.data_processor import DataProcessor
from app.services.model_trainer import ModelTrainer
from sklearn.datasets import make_classification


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
    print(f"   ✅ Quality report generated: {quality_report['total_rows']} rows, {quality_report['total_columns']} columns")
    
    # Test preprocessing
    print("\n2. Testing Data Preprocessing...")
    X_processed, y_processed, metadata = processor.preprocess_data(
        df, 'target', 'classification'
    )
    assert X_processed.shape[0] == 1000
    assert len(metadata['preprocessing_steps']) > 0
    print(f"   ✅ Preprocessing complete: {X_processed.shape}")
    print(f"   Steps: {len(metadata['preprocessing_steps'])}")
    
    # Test class imbalance detection
    print("\n3. Testing Class Imbalance Detection...")
    imbalance_info = processor.detect_class_imbalance(y_processed)
    assert 'is_imbalanced' in imbalance_info
    print(f"   ✅ Imbalance detection: {imbalance_info['is_imbalanced']}")
    
    return X_processed, y_processed


def test_model_trainer(X, y):
    """Test model training pipeline"""
    print("\n" + "="*60)
    print("Testing Model Trainer")
    print("="*60)
    
    trainer = ModelTrainer()
    
    # Test training single model
    print("\n1. Testing Single Model Training...")
    from sklearn.model_selection import train_test_split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    result = trainer._train_single_model(
        "random_forest",
        pd.DataFrame(X_train),
        pd.DataFrame(X_test),
        pd.Series(y_train),
        pd.Series(y_test)
    )
    
    assert result['metrics']['accuracy'] > 0
    assert result['training_time'] > 0
    print(f"   ✅ Random Forest trained:")
    print(f"      Accuracy: {result['metrics']['accuracy']:.4f}")
    print(f"      Training time: {result['training_time']:.2f}s")
    
    # Test training multiple models
    print("\n2. Testing Multiple Model Training...")
    training_results = trainer.train_models(
        pd.DataFrame(X),
        pd.Series(y),
        ["random_forest", "logistic_regression"],
        test_size=0.2,
        random_state=42
    )
    
    assert len(training_results['models']) == 2
    assert training_results['best_model'] is not None
    print(f"   ✅ Trained {len(training_results['models'])} models")
    print(f"      Best model: {training_results['best_model']}")
    
    # Test feature importance
    print("\n3. Testing Feature Importance...")
    rf_result = training_results['models']['random_forest']
    assert rf_result['feature_importance'] is not None
    print(f"   ✅ Feature importance extracted: {len(rf_result['feature_importance'])} features")
    
    # Test SHAP values (if available)
    print("\n4. Testing SHAP Values...")
    if rf_result.get('shap_values'):
        print(f"   ✅ SHAP values calculated")
    else:
        print(f"   ⚠️  SHAP values not available (may be normal)")
    
    return training_results


def test_code_generation(trainer, training_results):
    """Test code generation"""
    print("\n" + "="*60)
    print("Testing Code Generation")
    print("="*60)
    
    # Test training code generation
    print("\n1. Testing Training Code Generation...")
    training_code = trainer.generate_training_code(
        "random_forest",
        ["feature_0", "feature_1", "feature_2"],
        "target",
        ["Imputed missing values", "Scaled features"]
    )
    
    assert "import pandas" in training_code
    assert "RandomForestClassifier" in training_code
    print(f"   ✅ Training code generated: {len(training_code)} characters")
    
    # Test prediction code generation
    print("\n2. Testing Prediction Code Generation...")
    prediction_code = trainer.generate_prediction_code(
        "random_forest",
        ["feature_0", "feature_1", "feature_2"]
    )
    
    assert "pickle" in prediction_code
    assert "predict" in prediction_code
    print(f"   ✅ Prediction code generated: {len(prediction_code)} characters")
    
    return training_code, prediction_code


def main():
    """Run all ML pipeline tests"""
    print("\n" + "="*60)
    print("ML PIPELINE TEST SUITE")
    print("="*60)
    
    try:
        # Test data processor
        X, y = test_data_processor()
        
        # Test model trainer
        training_results = test_model_trainer(X, y)
        
        # Test code generation
        trainer = ModelTrainer()
        training_code, prediction_code = test_code_generation(trainer, training_results)
        
        # Summary
        print("\n" + "="*60)
        print("✅ ALL ML PIPELINE TESTS PASSED!")
        print("="*60)
        print("\nThe ML pipeline is ready to use!")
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

