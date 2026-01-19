import pandas as pd
import re

# -------------------------------------------------------------------
# CONSTANTS
# -------------------------------------------------------------------

VALID_STATES = {
    'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh',
    'Goa', 'Gujarat', 'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka',
    'Kerala', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram',
    'Nagaland', 'Odisha', 'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu',
    'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand', 'West Bengal',
    'Andaman & Nicobar Islands', 'Chandigarh', 'Dadra & Nagar Haveli',
    'Daman & Diu', 'Delhi', 'Jammu & Kashmir', 'Ladakh', 'Lakshadweep', 'Puducherry'
}

STATE_MAP = {
    # West Bengal
    'west bengal': 'West Bengal', 'westbengal': 'West Bengal',
    'west bangal': 'West Bengal', 'w.bengal': 'West Bengal',
    'wb': 'West Bengal', 'west  bengal': 'West Bengal',

    # Odisha
    'orissa': 'Odisha', 'odisha': 'Odisha',

    # Jammu & Kashmir
    'jammu and kashmir': 'Jammu & Kashmir',
    'jammu & kashmir': 'Jammu & Kashmir',
    'j & k': 'Jammu & Kashmir', 'j&k': 'Jammu & Kashmir',

    # Puducherry
    'pondicherry': 'Puducherry', 'puducherry': 'Puducherry',

    # Andaman & Nicobar
    'andaman and nicobar islands': 'Andaman & Nicobar Islands',
    'andaman & nicobar islands': 'Andaman & Nicobar Islands',
    'andaman & nicobar': 'Andaman & Nicobar Islands',

    # Dadra & Nagar Haveli / Daman & Diu
    'dadra and nagar haveli': 'Dadra & Nagar Haveli',
    'dadra & nagar haveli': 'Dadra & Nagar Haveli',
    'dadra and nagar haveli and daman and diu': 'Dadra & Nagar Haveli',
    'the dadra and nagar haveli and daman and diu': 'Dadra & Nagar Haveli',
    'daman and diu': 'Daman & Diu',
    'daman & diu': 'Daman & Diu',

    # Delhi
    'delhi': 'Delhi', 'nct of delhi': 'Delhi', 'new delhi': 'Delhi',

    # Tamil Nadu
    'tamil nadu': 'Tamil Nadu', 'tamilnadu': 'Tamil Nadu',

    # Standard states
    'andhra pradesh': 'Andhra Pradesh',
    'arunachal pradesh': 'Arunachal Pradesh',
    'assam': 'Assam', 'bihar': 'Bihar',
    'chhattisgarh': 'Chhattisgarh',
    'goa': 'Goa', 'gujarat': 'Gujarat',
    'haryana': 'Haryana',
    'himachal pradesh': 'Himachal Pradesh',
    'jharkhand': 'Jharkhand',
    'karnataka': 'Karnataka',
    'kerala': 'Kerala',
    'madhya pradesh': 'Madhya Pradesh',
    'maharashtra': 'Maharashtra',
    'manipur': 'Manipur',
    'meghalaya': 'Meghalaya',
    'mizoram': 'Mizoram',
    'nagaland': 'Nagaland',
    'punjab': 'Punjab',
    'rajasthan': 'Rajasthan',
    'sikkim': 'Sikkim',
    'telangana': 'Telangana',
    'tripura': 'Tripura',
    'uttar pradesh': 'Uttar Pradesh',
    'uttarakhand': 'Uttarakhand',
    'chandigarh': 'Chandigarh',
    'ladakh': 'Ladakh',
    'lakshadweep': 'Lakshadweep'
}

DISTRICT_MAP = {
    # Karnataka
    'Bangalore': 'Bengaluru Urban',
    'Bangalore Urban': 'Bengaluru Urban',
    'Bengaluru': 'Bengaluru Urban',
    'Bangalore Rural': 'Bengaluru Rural',
    'Belgaum': 'Belagavi',
    'Gulbarga': 'Kalaburagi',
    'Mysore': 'Mysuru',
    'Shimoga': 'Shivamogga',
    'Bijapur': 'Vijayapura',

    # Maharashtra / Gujarat
    'Ahmed Nagar': 'Ahmednagar',
    'Ahmadnagar': 'Ahmednagar',
    'Ahmadabad': 'Ahmedabad',

    # West Bengal
    'North Twenty Four Parganas': 'North 24 Parganas',
    '24 Paraganas North': 'North 24 Parganas',
    'South Twenty Four Parganas': 'South 24 Parganas',
    'Barddhaman': 'Bardhaman',
    'Purba Bardhaman': 'Bardhaman',
    'Paschim Bardhaman': 'Bardhaman',

    # Odisha
    'Angul': 'Anugul',
    'Balasore': 'Baleshwar',

    # Telangana
    'Rangareddi': 'Rangareddy',
    'K.V.Rangareddy': 'Rangareddy',
    'Ranga Reddy': 'Rangareddy',
    'Mahbubnagar': 'Mahabubnagar',
    'Mahaboobnagar': 'Mahabubnagar',

    # Tamil Nadu
    'Kancheepuram': 'Kanchipuram',
    'Thiruvallur': 'Tiruvallur',
    'Tuticorin': 'Thoothukkudi'
}

GARBAGE_DISTRICTS = {'100000', '5th Cross', 'System'}


# -------------------------------------------------------------------
# FUNCTIONS
# -------------------------------------------------------------------

def normalize_state_names(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize state names to official 36 State/UT format."""
    if 'state' not in df.columns:
        return df

    df = df.copy()

    df['state'] = (
        df['state']
        .astype(str)
        .str.strip()
        .str.lower()
        .map(STATE_MAP)
    )

    return df.dropna(subset=['state'])


def normalize_district_names(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize district names and remove garbage values."""
    if 'district' not in df.columns:
        return df

    df = df.dropna(subset=['district']).copy()

    df['district'] = (
        df['district']
        .astype(str)
        .str.strip()
        .str.title()
        .replace(r'\s+', ' ', regex=True)
        .replace(r'\.', '', regex=True)
        .map(lambda x: DISTRICT_MAP.get(x, x))
    )

    valid_mask = (
        df['district'].str.contains(r'[A-Za-z]') &
        (df['district'].str.len() > 2) &
        (~df['district'].str.match(r'^\d+$')) &
        (~df['district'].isin(GARBAGE_DISTRICTS))
    )

    return df[valid_mask]
