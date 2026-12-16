"""
GeoPulse: Store Catchment and Hourly Footfall Analysis

Uses synthetic GPS observations and synthetic coffee-store locations.
All results represent simulated mobility, not actual customer footfall.
"""

import os
import pandas as pd
import geopandas as gpd


# ==========================================================
# CONFIGURATION
# ==========================================================

GPS_FILE = "data/raw/mobile_gps_pings.csv"

STORE_FILE = "data/raw/coffee_store_locations.csv"

OUTPUT_DIR = "data/processed"

CATCHMENT_OUTPUT = "visualizations/store_catchments.geojson"

MATCHED_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "gps_store_catchment_matches.csv"
)

HOURLY_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "store_hourly_footfall.csv"
)

DAILY_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "store_daily_visitors.csv"
)

DEVICE_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "device_store_visits.csv"
)


# ==========================================================
# STEP 1: LOAD DATA
# ==========================================================

def load_data():

    print("\n========== LOADING MOBILITY DATA ==========")

    gps = pd.read_csv(GPS_FILE)

    stores = pd.read_csv(STORE_FILE)

    gps["timestamp"] = pd.to_datetime(gps["timestamp"])

    gps_gdf = gpd.GeoDataFrame(
        gps,
        geometry=gpd.points_from_xy(
            gps["longitude"],
            gps["latitude"]
        ),
        crs="EPSG:4326"
    )

    stores_gdf = gpd.GeoDataFrame(
        stores,
        geometry=gpd.points_from_xy(
            stores["longitude"],
            stores["latitude"]
        ),
        crs="EPSG:4326"
    )

    print("GPS observations:", len(gps_gdf))
    print("Stores:", len(stores_gdf))

    return gps_gdf, stores_gdf


# ==========================================================
# STEP 2: CREATE STORE CATCHMENTS
# ==========================================================

def create_catchments(stores):

    print("\n========== CREATING STORE CATCHMENTS ==========")

    projected_stores = stores.to_crs("EPSG:32644")

    projected_stores["geometry"] = (
        projected_stores.geometry.buffer(
            projected_stores["catchment_radius_m"]
        )
    )

    catchments = projected_stores[
        [
            "store_id",
            "store_name",
            "catchment_radius_m",
            "geometry"
        ]
    ].copy()

    os.makedirs("visualizations", exist_ok=True)

    catchments.to_crs("EPSG:4326").to_file(
        CATCHMENT_OUTPUT,
        driver="GeoJSON"
    )

    print("Catchments created:", len(catchments))
    print("Catchment radius:", 500, "metres")
    print("CRS:", catchments.crs)

    return catchments


# ==========================================================
# STEP 3: SPATIAL JOIN
# ==========================================================

def perform_spatial_join(gps, catchments):

    print("\n========== PERFORMING SPATIAL JOIN ==========")

    gps_projected = gps.to_crs("EPSG:32644")

    matches = gpd.sjoin(
        gps_projected,
        catchments[
            ["store_id", "store_name", "geometry"]
        ],
        how="left",
        predicate="within"
    )

    matched = matches[
        matches["store_id"].notna()
    ].copy()

    unmatched_count = (
        matches["store_id"].isna().sum()
    )

    print("Total GPS observations:", len(gps_projected))

    print("Matched observations:", len(matched))

    print("Unmatched observations:", unmatched_count)

    print(
        "Matched percentage:",
        round(
            len(matched) / len(gps_projected) * 100,
            2
        ),
        "%"
    )

    print(
        "Devices matched:",
        matched["device_id"].nunique()
    )

    print(
        "Stores receiving observations:",
        matched["store_id"].nunique()
    )

    return matched


# ==========================================================
# STEP 4: HOURLY UNIQUE VISITORS
# ==========================================================

def calculate_hourly_footfall(matched):

    print("\n========== HOURLY UNIQUE VISITORS ==========")

    matched["date"] = pd.to_datetime(
        matched["date"]
    ).dt.date

    hourly = (
        matched.groupby(
            ["store_id", "store_name", "date", "hour"]
        )["device_id"]
        .nunique()
        .reset_index(name="unique_visitors")
    )

    hourly.to_csv(
        HOURLY_OUTPUT,
        index=False
    )

    print("Hourly aggregation rows:", len(hourly))

    print("\nHourly footfall sample:")

    print(hourly.head(15).to_string(index=False))

    return hourly


# ==========================================================
# STEP 5: DAILY UNIQUE VISITORS
# ==========================================================

def calculate_daily_visitors(matched):

    print("\n========== DAILY UNIQUE VISITORS ==========")

    daily = (
        matched.groupby(
            ["store_id", "store_name", "date"]
        )["device_id"]
        .nunique()
        .reset_index(name="unique_visitors")
    )

    daily.to_csv(
        DAILY_OUTPUT,
        index=False
    )

    print(daily.to_string(index=False))

    return daily


# ==========================================================
# STEP 6: DEVICE-STORE VISIT RECORDS
# ==========================================================

def calculate_device_visits(matched):

    print("\n========== DEVICE-STORE VISIT ANALYSIS ==========")

    visits = (
        matched.groupby(
            ["device_id", "store_id", "store_name", "date"]
        )
        .agg(
            first_observation=("timestamp", "min"),
            last_observation=("timestamp", "max"),
            total_observations=("timestamp", "count"),
            observed_hours=("hour", "nunique")
        )
        .reset_index()
    )

    visits.to_csv(
        DEVICE_OUTPUT,
        index=False
    )

    print("Device-store-date records:", len(visits))

    print(
        "Devices visiting multiple stores on the same day:",
        visits.groupby(
            ["device_id", "date"]
        )["store_id"].nunique().gt(1).sum()
    )

    return visits


# ==========================================================
# STEP 7: CATCHMENT OVERLAP SUMMARY
# ==========================================================

def calculate_store_summary(matched):

    print("\n========== STORE CATCHMENT SUMMARY ==========")

    summary = (
        matched.groupby(
            ["store_id", "store_name"]
        )
        .agg(
            total_observations=("device_id", "size"),
            unique_devices=("device_id", "nunique")
        )
        .reset_index()
        .sort_values(
            "unique_devices",
            ascending=False
        )
    )

    print(summary.to_string(index=False))

    return summary


# ==========================================================
# MAIN PIPELINE
# ==========================================================

def main():

    print("\n" + "=" * 60)
    print("GEOPULSE STORE CATCHMENT ANALYSIS")
    print("=" * 60)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    gps, stores = load_data()

    catchments = create_catchments(stores)

    matched = perform_spatial_join(
        gps,
        catchments
    )

    matched.drop(
        columns=["geometry", "index_right"],
        errors="ignore"
    ).to_csv(
        MATCHED_OUTPUT,
        index=False
    )

    hourly = calculate_hourly_footfall(matched)

    daily = calculate_daily_visitors(matched)

    visits = calculate_device_visits(matched)

    summary = calculate_store_summary(matched)

    print("\n========== PIPELINE COMPLETED ==========")

    print("Generated files:")
    print(MATCHED_OUTPUT)
    print(HOURLY_OUTPUT)
    print(DAILY_OUTPUT)
    print(DEVICE_OUTPUT)
    print(CATCHMENT_OUTPUT)


if __name__ == "__main__":
    main()