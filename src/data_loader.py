"""
Data Loading Module for UIDAI Hackathon - Aadhaar Pulse 2.0
===========================================================
Handles loading and merging of multiple CSV files for each dataset.
"""

import os
import glob
import pandas as pd


# -------------------------------------------------------------------
# CORE LOADER
# -------------------------------------------------------------------

def load_and_merge_data(base_path: str, pattern: str) -> pd.DataFrame:
    """
    Loads multiple CSV files matching a pattern and merges them into a single DataFrame.
    """
    full_path = os.path.join(base_path, pattern)
    files = sorted(glob.glob(full_path))

    if not files:
        print(f"⚠️ No files found for pattern: {full_path}")
        return pd.DataFrame()

    print(f"Found {len(files)} files for pattern '{pattern}'. Loading...")

    dfs = []
    total_rows = 0

    for file in files:
        try:
            df = pd.read_csv(file)
            dfs.append(df)
            total_rows += len(df)
        except Exception as e:
            print(f"❌ Error loading {file}: {e}")

    if not dfs:
        return pd.DataFrame()

    merged_df = pd.concat(dfs, ignore_index=True)
    print(f"Successfully merged {len(dfs)} files. Final shape: {merged_df.shape}")

    return merged_df


# -------------------------------------------------------------------
# CLEANING
# -------------------------------------------------------------------

def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """
    Standardizes column names to lowercase and stripped of whitespace.
    """
    if df.empty:
        return df

    df = df.copy()
    df.columns = df.columns.str.strip().str.lower()
    return df


# -------------------------------------------------------------------
# HIGH-LEVEL DATASET LOADER
# -------------------------------------------------------------------

def load_all_datasets(base_path: str) -> dict:
    """
    Convenience function to load all three Aadhaar datasets.
    """
    print("=" * 60)
    print("📂 Loading All Aadhaar Datasets")
    print("=" * 60)

    datasets = {
        'enrolment': "api_data_aadhar_enrolment/*.csv",
        'demographic': "api_data_aadhar_demographic/*.csv",
        'biometric': "api_data_aadhar_biometric/*.csv"
    }

    results = {}

    for idx, (name, pattern) in enumerate(datasets.items(), start=1):
        print(f"\n{idx}️⃣ {name.capitalize()} Data...")
        results[name] = clean_column_names(
            load_and_merge_data(base_path, pattern)
        )

    print("\n" + "=" * 60)
    print("✅ All datasets loaded successfully!")
    print("=" * 60)

    return results


# -------------------------------------------------------------------
# MODULE TEST
# -------------------------------------------------------------------

if __name__ == "__main__":
    BASE_PATH = "/Users/harshvardhansinghjaisawat/Desktop/UDIAI-DataHackthon/"

    data = load_all_datasets(BASE_PATH)

    print("\n📊 Dataset Summary:")
    for name, df in data.items():
        if not df.empty:
            print(f"\n{name.upper()}:")
            print(f"   Rows: {len(df):,}")
            print(f"   Columns: {df.columns.tolist()}")
            if 'date' in df.columns:
                print(f"   Date Range: {df['date'].min()} to {df['date'].max()}")
            if 'state' in df.columns:
                print(f"   Unique States: {df['state'].nunique()}")
