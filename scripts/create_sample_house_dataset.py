#!/usr/bin/env python3
"""
Create a sample house price dataset for testing
"""
import sys
import pandas as pd
import numpy as np
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

def create_house_price_dataset(rows=100, features=8, random_state=42):
    """
    Create a realistic house price dataset
    
    Args:
        rows: Number of samples (recommended: 50-200 for testing)
        features: Number of features (recommended: 7-10)
        random_state: Random seed for reproducibility
    """
    np.random.seed(random_state)
    
    # Generate realistic house data
    data = {}
    
    # Feature 1: Number of bedrooms (1-5)
    data['bedrooms'] = np.random.randint(1, 6, rows)
    
    # Feature 2: Number of bathrooms (1-4)
    data['bathrooms'] = np.random.randint(1, 5, rows)
    
    # Feature 3: Square footage (800-5000 sqft)
    data['sqft_living'] = np.random.randint(800, 5001, rows)
    
    # Feature 4: Lot size (2000-15000 sqft)
    data['sqft_lot'] = np.random.randint(2000, 15001, rows)
    
    # Feature 5: Year built (1950-2023)
    data['year_built'] = np.random.randint(1950, 2024, rows)
    
    # Feature 6: Floors (1-3)
    data['floors'] = np.random.choice([1, 1.5, 2, 2.5, 3], rows)
    
    # Feature 7: Grade/Quality (1-13, typical 6-11)
    data['grade'] = np.random.randint(6, 12, rows)
    
    # Feature 8: Condition (1-5, typical 3-5)
    data['condition'] = np.random.choice([3, 4, 5], rows, p=[0.1, 0.3, 0.6])
    
    # Add more features if requested (8-10)
    if features >= 9:
        # Feature 9: Has waterfront (0 or 1)
        data['waterfront'] = np.random.choice([0, 1], rows, p=[0.95, 0.05])
    
    if features >= 10:
        # Feature 10: Zipcode (encoded as numeric for simplicity)
        data['zipcode'] = np.random.randint(98001, 98100, rows)
    
    # Create DataFrame
    df = pd.DataFrame(data)
    
    # Generate target price based on features (realistic relationship)
    # Price = base + (sqft * 200) + (bedrooms * 50000) + (bathrooms * 30000) + ...
    base_price = 100000
    
    price = (
        base_price +
        df['sqft_living'] * 200 +
        df['bedrooms'] * 50000 +
        df['bathrooms'] * 30000 +
        df['sqft_lot'] * 10 +
        (2024 - df['year_built']) * -500 +  # Older = cheaper
        df['floors'] * 30000 +
        df['grade'] * 25000 +
        df['condition'] * 20000
    )
    
    # Add waterfront premium if exists
    if 'waterfront' in df.columns:
        price += df['waterfront'] * 200000
    
    # Add some noise to make it realistic
    noise = np.random.normal(0, 50000, rows)  # $50k standard deviation
    price = price + noise
    
    # Ensure positive prices
    price = np.maximum(price, 50000)
    
    # Add target column
    df['price'] = price.astype(int)
    
    # Round numeric columns appropriately
    df['sqft_living'] = df['sqft_living'].astype(int)
    df['sqft_lot'] = df['sqft_lot'].astype(int)
    df['year_built'] = df['year_built'].astype(int)
    
    return df

def main():
    """Create sample datasets for testing"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Create sample house price dataset')
    parser.add_argument('--rows', type=int, default=100, help='Number of rows (default: 100)')
    parser.add_argument('--features', type=int, default=8, help='Number of features (default: 8)')
    parser.add_argument('--output', type=str, default=None, help='Output filename')
    
    args = parser.parse_args()
    
    print(f"Creating house price dataset with {args.rows} rows and {args.features} features...")
    
    # Create dataset
    df = create_house_price_dataset(rows=args.rows, features=args.features)
    
    # Determine output filename
    if args.output:
        output_file = args.output
    else:
        output_file = f"house_prices_{args.rows}rows_{args.features}features.csv"
    
    # Save to uploads directory
    uploads_dir = Path(__file__).parent.parent / "uploads"
    uploads_dir.mkdir(exist_ok=True)
    
    output_path = uploads_dir / output_file
    df.to_csv(output_path, index=False)
    
    print(f"\n✅ Dataset created successfully!")
    print(f"   File: {output_path}")
    print(f"   Rows: {len(df)}")
    print(f"   Features: {len(df.columns) - 1} (excluding target)")
    print(f"   Target: price")
    print(f"\n📊 Dataset Preview:")
    print(df.head(10).to_string())
    print(f"\n📈 Price Statistics:")
    print(f"   Min: ${df['price'].min():,.0f}")
    print(f"   Max: ${df['price'].max():,.0f}")
    print(f"   Mean: ${df['price'].mean():,.0f}")
    print(f"   Median: ${df['price'].median():,.0f}")
    
    print(f"\n💡 You can now upload this file via the API or frontend!")
    print(f"   Target column: 'price'")

if __name__ == "__main__":
    main()

