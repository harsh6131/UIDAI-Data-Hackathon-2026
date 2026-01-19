"""
Aadhaar Pulse 2.0 - Analysis Engine
====================================
Calculates the three pillars: SAI, CLCS, and DIH
"""

import os
import pandas as pd
import numpy as np

from data_loader import load_and_merge_data, clean_column_names
from cleaning_utils import normalize_state_names, normalize_district_names


# -------------------------------------------------------------------
# Helper Functions
# -------------------------------------------------------------------

def load_clean_data(base_path: str, pattern: str) -> pd.DataFrame:
    """Load CSVs, clean column names, normalize state & district names."""
    df = clean_column_names(load_and_merge_data(base_path, pattern))
    df = normalize_state_names(df)
    df = normalize_district_names(df)
    return df


def aggregate_volume(df: pd.DataFrame, group_col: str, value_cols: list) -> pd.Series:
    """Group by column and sum multiple numeric columns."""
    return df.groupby(group_col)[value_cols].sum().sum(axis=1)


def monthly_aggregation(df: pd.DataFrame, value_cols: list) -> pd.DataFrame:
    """Aggregate monthly volume per district."""
    df = df.copy()
    df['month'] = df['date'].dt.to_period('M')
    return (
        df.groupby(['district', 'month'])[value_cols]
        .sum()
        .sum(axis=1)
        .reset_index(name='volume')
    )


def tag_season(month_obj):
    """Assign season labels."""
    m = month_obj.month
    if m in [6, 7, 8]:
        return 'School Rush'
    if m == 12:
        return 'Year End'
    if m in [3, 4]:
        return 'Financial Year End'
    return 'Normal'


# -------------------------------------------------------------------
# Main Analysis Function
# -------------------------------------------------------------------

def calculate_pillars(base_path: str) -> dict:
    print("=" * 60)
    print("🚀 AADHAAR PULSE 2.0 - Analysis Pipeline")
    print("=" * 60)

    print("\n📂 Loading Data...")

    bio_df = load_clean_data(base_path, "api_data_aadhar_biometric/*.csv")
    demo_df = load_clean_data(base_path, "api_data_aadhar_demographic/*.csv")
    enrol_df = load_clean_data(base_path, "api_data_aadhar_enrolment/*.csv")

    print(f"   Raw counts - Bio: {len(bio_df):,}, Demo: {len(demo_df):,}, Enrol: {len(enrol_df):,}")
    print(f"   Unique States: {enrol_df['state'].nunique()}")
    print(f"   Unique Districts: {enrol_df['district'].nunique()}")

    # District → State remapping (mode-based fix)
    dist_state_map = (
        enrol_df.groupby('district')['state']
        .agg(lambda x: x.mode().iloc[0] if not x.mode().empty else x.iloc[0])
        .reset_index()
    )

    # ---------------- PILLAR 1: SAI ----------------
    print("\n📊 Calculating Pillar 1: SAI (Service Pressure)...")

    bio_vol = aggregate_volume(bio_df, 'district', ['bio_age_5_17', 'bio_age_17_'])
    demo_vol = aggregate_volume(demo_df, 'district', ['demo_age_5_17', 'demo_age_17_'])
    enrol_vol = aggregate_volume(
        enrol_df,
        'district',
        ['age_0_5', 'age_5_17', 'age_18_greater']
    )

    total_vol = bio_vol.add(demo_vol, fill_value=0).add(enrol_vol, fill_value=0)

    all_pins = pd.concat([
        bio_df[['district', 'pincode']],
        demo_df[['district', 'pincode']],
        enrol_df[['district', 'pincode']]
    ])

    active_pins = all_pins.groupby('district')['pincode'].nunique()
    sps_score = total_vol / active_pins.replace(0, 1)

    # ---------------- PILLAR 2: CLCS ----------------
    print("📊 Calculating Pillar 2: CLCS (Z-Score Benchmarking)...")

    child_updates = bio_df.groupby('district')['bio_age_5_17'].sum()
    enrol_0_5 = enrol_df.groupby('district')['age_0_5'].sum()
    enrol_5_17 = enrol_df.groupby('district')['age_5_17'].sum()

    total_child_activity = (
        child_updates.add(enrol_0_5, fill_value=0)
        .add(enrol_5_17, fill_value=0)
    )

    compliance_share = child_updates / total_child_activity.replace(0, 1)

    national_mean = compliance_share.mean()
    national_std = compliance_share.std()
    clcs_zscore = (compliance_share - national_mean) / national_std

    # ---------------- PILLAR 3: DIH ----------------
    print("📊 Calculating Pillar 3: DIH (Seasonality Analysis)...")

    for df in [bio_df, demo_df, enrol_df]:
        df['date'] = pd.to_datetime(df['date'], format='%d-%m-%Y', errors='coerce')

    bio_m = monthly_aggregation(bio_df, ['bio_age_5_17', 'bio_age_17_'])
    demo_m = monthly_aggregation(demo_df, ['demo_age_5_17', 'demo_age_17_'])
    enrol_m = monthly_aggregation(
        enrol_df,
        ['age_0_5', 'age_5_17', 'age_18_greater']
    )

    all_activity = pd.concat([bio_m, demo_m, enrol_m])

    district_monthly_total = (
        all_activity.groupby(['district', 'month'])['volume']
        .sum()
        .reset_index()
    )

    district_monthly_total['season_type'] = district_monthly_total['month'].apply(tag_season)

    # ---------------- COMPILE RESULTS ----------------
    print("\n📊 Compiling Results...")

    results = pd.DataFrame({
        'district': total_vol.index,
        'total_volume': total_vol.values,
        'active_pincodes': active_pins.reindex(total_vol.index).values,
        'sps_score': sps_score.values,
        'child_updates_5_17': child_updates.reindex(total_vol.index).fillna(0).values,
        'total_child_activity': total_child_activity.reindex(total_vol.index).fillna(0).values,
        'compliance_share': compliance_share.reindex(total_vol.index).fillna(0).values,
        'clcs_zscore': clcs_zscore.reindex(total_vol.index).fillna(0).values
    })

    results = results.merge(dist_state_map, on='district', how='left')
    results = results[results['state'].notna()].fillna(0)

    # ---------------- STATE AGGREGATION ----------------
    state_results = (
        results.groupby('state')
        .agg({
            'total_volume': 'sum',
            'active_pincodes': 'sum',
            'child_updates_5_17': 'sum',
            'total_child_activity': 'sum',
            'district': 'count'
        })
        .reset_index()
        .rename(columns={'district': 'num_districts'})
    )

    state_results['sps_score'] = (
        state_results['total_volume'] /
        state_results['active_pincodes'].replace(0, 1)
    )

    state_results['compliance_share'] = (
        state_results['child_updates_5_17'] /
        state_results['total_child_activity'].replace(0, 1)
    )

    state_mean = state_results['compliance_share'].mean()
    state_std = state_results['compliance_share'].std()
    state_results['clcs_zscore'] = (
        (state_results['compliance_share'] - state_mean) / state_std
    )

    # ---------------- SAVE FILES ----------------
    results.to_csv(os.path.join(base_path, 'aadhaar_pulse_district_clean.csv'), index=False)
    state_results.to_csv(os.path.join(base_path, 'aadhaar_pulse_state_clean.csv'), index=False)
    district_monthly_total.to_csv(
        os.path.join(base_path, 'aadhaar_pulse_trends_clean.csv'),
        index=False
    )

    # ---------------- SUMMARY ----------------
    print("\n" + "=" * 60)
    print("✅ ANALYSIS COMPLETE!")
    print("=" * 60)
    print(f"   📁 District Results: {len(results):,} districts")
    print(f"   📁 State Results: {len(state_results):,} states/UTs")
    print(f"   📁 Monthly Trends: {len(district_monthly_total):,} data points")

    print("\n" + "=" * 60)
    print("✅ ANALYSIS COMPLETE!")
    print("=" * 60)
    print(f"   📁 District Results: {len(results):,} districts")
    print(f"   📁 State Results: {len(state_results):,} states/UTs")
    print(f"   📁 Monthly Trends: {len(district_monthly_total):,} data points")

    print("\n   📈 Top 5 High-Pressure Districts (SAI):")
    for _, row in results.nlargest(5, 'sps_score')[['district', 'state', 'sps_score']].iterrows():
        print(f"      - {row['district']} ({row['state']}): {row['sps_score']:,.0f}")

    print("\n   ⚠️ Top 5 At-Risk Districts (Low CLCS Z-Score):")
    risk = results[results['total_child_activity'] > 1000]
    for _, row in risk.nsmallest(5, 'clcs_zscore')[['district', 'state', 'clcs_zscore']].iterrows():
        print(f"      - {row['district']} ({row['state']}): {row['clcs_zscore']:.2f}σ")

    return {
        'district': results,
        'state': state_results,
        'trends': district_monthly_total
    }


# -------------------------------------------------------------------
# Entry Point
# -------------------------------------------------------------------

if __name__ == "__main__":
    BASE_PATH = "/Users/harshvardhansinghjaisawat/Desktop/UDIAI-DataHackthon/"
    calculate_pillars(BASE_PATH)
