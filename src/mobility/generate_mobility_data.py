"""
GeoPulse: Synthetic Mobile GPS Mobility Data Generator

Study Area:
Vijayawada, Andhra Pradesh, India

Purpose:
Generate reproducible synthetic GPS observations for
retail mobility, footfall and store cannibalization analysis.

IMPORTANT:
All generated mobility records are synthetic.
They do not represent actual mobile devices or customers.
"""

import os
import numpy as np
import pandas as pd
import geopandas as gpd

from sklearn.cluster import KMeans
from shapely.geometry import Point


# ==========================================================
# CONFIGURATION
# ==========================================================

RANDOM_SEED = 42

TOTAL_RECORDS = 100_000
TOTAL_DEVICES = 15_000
TOTAL_STORES = 8

SIMULATION_START = "2026-12-01"
SIMULATION_DAYS = 7

CATCHMENT_RADIUS_M = 500

RAW_DATA_DIR = "data/raw"

RETAIL_FILE = os.path.join(
    RAW_DATA_DIR,
    "vijayawada_retail.csv"
)

GPS_OUTPUT = os.path.join(
    RAW_DATA_DIR,
    "mobile_gps_pings.csv"
)

STORE_OUTPUT = os.path.join(
    RAW_DATA_DIR,
    "coffee_store_locations.csv"
)

rng = np.random.default_rng(RANDOM_SEED)


# ==========================================================
# STEP 1: LOAD RETAIL DATA
# ==========================================================

def load_retail_data():

    print("\n========== LOADING RETAIL DATA ==========")

    df = pd.read_csv(RETAIL_FILE)

    required = ["latitude", "longitude"]

    if not all(col in df.columns for col in required):
        raise ValueError("Required coordinate columns are missing.")

    df = df.dropna(subset=required).copy()

    df = df[
        df["latitude"].between(16.48, 16.55)
        & df["longitude"].between(80.58, 80.70)
    ]

    if len(df) < TOTAL_STORES:
        raise ValueError("Insufficient retail locations.")

    print("Valid retail locations:", len(df))

    return df


# ==========================================================
# STEP 2: GENERATE SYNTHETIC STORE LOCATIONS
# ==========================================================

def generate_stores(retail):

    print("\n========== GENERATING STORE LOCATIONS ==========")

    points = gpd.GeoDataFrame(
        retail,
        geometry=gpd.points_from_xy(
            retail["longitude"],
            retail["latitude"]
        ),
        crs="EPSG:4326"
    )

    projected = points.to_crs("EPSG:32644")

    coordinates = np.column_stack([
        projected.geometry.x,
        projected.geometry.y
    ])

    clustering = KMeans(
        n_clusters=TOTAL_STORES,
        random_state=RANDOM_SEED,
        n_init=10
    )

    clustering.fit(coordinates)

    centers = clustering.cluster_centers_

    store_projected = gpd.GeoDataFrame(
        {
            "store_id": [
                f"STORE_{chr(65 + i)}"
                for i in range(TOTAL_STORES)
            ],
            "store_name": [
                f"GeoPulse Coffee {chr(65 + i)}"
                for i in range(TOTAL_STORES)
            ],
            "catchment_radius_m": CATCHMENT_RADIUS_M,
            "data_type": "synthetic"
        },
        geometry=[
            Point(x, y)
            for x, y in centers
        ],
        crs="EPSG:32644"
    )

    stores = store_projected.to_crs("EPSG:4326")

    stores["latitude"] = stores.geometry.y
    stores["longitude"] = stores.geometry.x

    stores = stores.drop(columns="geometry")

    stores.to_csv(STORE_OUTPUT, index=False)

    print("Synthetic stores created:", len(stores))
    print("\nStore locations:")
    print(stores.to_string(index=False))

    return stores, centers


# ==========================================================
# STEP 3: GENERATE DEVICE IDENTIFIERS
# ==========================================================

def generate_device_ids():

    return np.array([
        f"DEVICE_{i:06d}"
        for i in range(TOTAL_DEVICES)
    ])


# ==========================================================
# STEP 4: GENERATE MOBILITY OBSERVATIONS
# ==========================================================

def generate_gps_records(stores, centers):

    print("\n========== GENERATING GPS RECORDS ==========")

    device_ids = generate_device_ids()

    device_index = rng.integers(
        0,
        TOTAL_DEVICES,
        TOTAL_RECORDS
    )

    selected_devices = device_ids[device_index]

    preferred_store = rng.integers(
        0,
        TOTAL_STORES,
        TOTAL_DEVICES
    )

    chosen_store = preferred_store[device_index].copy()

    # Some devices visit another store during the simulation.
    switch_mask = rng.random(TOTAL_RECORDS) < 0.30

    alternative_store = rng.integers(
        0,
        TOTAL_STORES - 1,
        TOTAL_RECORDS
    )

    alternative_store += (
        alternative_store >= chosen_store
    )

    chosen_store[switch_mask] = alternative_store[switch_mask]

    # Hourly activity distribution.
    hours = np.arange(6, 23)

    probabilities = np.array([
        0.025, 0.045, 0.085, 0.105,
        0.080, 0.055, 0.055, 0.075,
        0.095, 0.075, 0.045, 0.040,
        0.075, 0.095, 0.075, 0.035, 0.015
    ])

    probabilities = probabilities / probabilities.sum()

    selected_hours = rng.choice(
        hours,
        size=TOTAL_RECORDS,
        p=probabilities
    )

    minutes = rng.integers(
        0,
        60,
        TOTAL_RECORDS
    )

    seconds = rng.integers(
        0,
        60,
        TOTAL_RECORDS
    )

    days = rng.integers(
        0,
        SIMULATION_DAYS,
        TOTAL_RECORDS
    )

    timestamps = (
        pd.Timestamp(SIMULATION_START)
        + pd.to_timedelta(days, unit="D")
        + pd.to_timedelta(selected_hours, unit="h")
        + pd.to_timedelta(minutes, unit="m")
        + pd.to_timedelta(seconds, unit="s")
    )

    # Generate spatial coordinates in projected metres.
    selected_centers = centers[chosen_store]

    east_offset = rng.normal(
        0,
        220,
        TOTAL_RECORDS
    )

    north_offset = rng.normal(
        0,
        220,
        TOTAL_RECORDS
    )

    # Background movement outside store-centred locations.
    background = rng.random(TOTAL_RECORDS) < 0.20

    min_x = centers[:, 0].min() - 2500
    max_x = centers[:, 0].max() + 2500

    min_y = centers[:, 1].min() - 2500
    max_y = centers[:, 1].max() + 2500

    x = selected_centers[:, 0] + east_offset
    y = selected_centers[:, 1] + north_offset

    x[background] = rng.uniform(
        min_x,
        max_x,
        background.sum()
    )

    y[background] = rng.uniform(
        min_y,
        max_y,
        background.sum()
    )

    gps_points = gpd.GeoDataFrame(
        geometry=[
            Point(a, b)
            for a, b in zip(x, y)
        ],
        crs="EPSG:32644"
    )

    gps_points = gps_points.to_crs("EPSG:4326")

    movement_types = rng.choice(
        [
            "commuting",
            "shopping",
            "leisure",
            "transit"
        ],
        size=TOTAL_RECORDS,
        p=[0.30, 0.35, 0.20, 0.15]
    )

    gps = pd.DataFrame({
        "device_id": selected_devices,
        "latitude": gps_points.geometry.y.to_numpy(),
        "longitude": gps_points.geometry.x.to_numpy(),
        "timestamp": timestamps,
        "accuracy_m": rng.integers(
            5,
            51,
            TOTAL_RECORDS
        ),
        "movement_type": movement_types
    })

    gps = gps.sort_values(
        ["device_id", "timestamp"]
    ).reset_index(drop=True)

    gps["date"] = gps["timestamp"].dt.date
    gps["hour"] = gps["timestamp"].dt.hour
    gps["day_of_week"] = (
        gps["timestamp"].dt.day_name()
    )

    gps["data_type"] = "synthetic"

    return gps


# ==========================================================
# STEP 5: VALIDATE DATA
# ==========================================================

def validate_data(gps, stores):

    print("\n========== DATA VALIDATION ==========")

    print("Total records:", len(gps))
    print("Unique devices:", gps["device_id"].nunique())
    print("Unique stores:", len(stores))

    print(
        "Missing values:",
        int(gps.isnull().sum().sum())
    )

    print(
        "Duplicate records:",
        int(gps.duplicated().sum())
    )

    print(
        "Latitude valid:",
        gps["latitude"].between(-90, 90).all()
    )

    print(
        "Longitude valid:",
        gps["longitude"].between(-180, 180).all()
    )

    print(
        "Simulation start:",
        gps["timestamp"].min()
    )

    print(
        "Simulation end:",
        gps["timestamp"].max()
    )

    print("\nHourly observations:")
    print(gps["hour"].value_counts().sort_index())


# ==========================================================
# STEP 6: SAVE OUTPUT
# ==========================================================

def save_data(gps):

    print("\n========== SAVING GPS DATA ==========")

    gps.to_csv(
        GPS_OUTPUT,
        index=False
    )

    print("GPS dataset saved:", GPS_OUTPUT)
    print("Records saved:", len(gps))


# ==========================================================
# MAIN PIPELINE
# ==========================================================

def main():

    print("\n")
    print("=" * 60)
    print("GEOPULSE SYNTHETIC MOBILITY DATA ENGINEERING")
    print("=" * 60)

    os.makedirs(
        RAW_DATA_DIR,
        exist_ok=True
    )

    retail = load_retail_data()

    stores, centers = generate_stores(retail)

    gps = generate_gps_records(
        stores,
        centers
    )

    validate_data(
        gps,
        stores
    )

    save_data(gps)

    print("\n========== PIPELINE COMPLETED ==========")


if __name__ == "__main__":
    main()