"""
GeoPulse: Mobility Data Pipeline Validation

Validates synthetic GPS observations, store catchment matches,
and aggregated device-store visits before warehouse loading.
"""

from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

GPS_FILE = ROOT / "data/raw/mobile_gps_pings.csv"
MATCH_FILE = ROOT / "data/processed/gps_store_catchment_matches.csv"
VISIT_FILE = ROOT / "data/processed/device_store_visits.csv"
STORE_FILE = ROOT / "data/raw/coffee_store_locations.csv"


def validate_columns(df, required, name):
    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(f"{name}: Missing columns: {sorted(missing)}")

    print(f"[PASS] {name}: Required columns present")


def main():

    print("\n========== GEOPULSE DATA VALIDATION ==========\n")

    gps = pd.read_csv(GPS_FILE)
    matches = pd.read_csv(MATCH_FILE)
    visits = pd.read_csv(VISIT_FILE)
    stores = pd.read_csv(STORE_FILE)

    validate_columns(
        gps,
        ["device_id", "latitude", "longitude", "timestamp",
         "date", "hour", "data_type"],
        "Raw GPS"
    )

    validate_columns(
        matches,
        ["device_id", "latitude", "longitude", "timestamp",
         "store_id", "date", "hour"],
        "Catchment Matches"
    )

    validate_columns(
        visits,
        ["device_id", "store_id", "date",
         "total_observations", "observed_hours"],
        "Device Store Visits"
    )

    validate_columns(
        stores,
        ["store_id", "latitude", "longitude",
         "catchment_radius_m"],
        "Store Locations"
    )

    # ------------------------------------------------
    # Record counts
    # ------------------------------------------------

    print("\n========== RECORD COUNTS ==========")

    print(f"Raw GPS observations: {len(gps):,}")
    print(f"Matched observations: {len(matches):,}")
    print(f"Unmatched observations: {len(gps) - len(matches):,}")
    print(f"Device-store-date visits: {len(visits):,}")
    print(f"Stores: {stores['store_id'].nunique()}")

    matched_percentage = len(matches) / len(gps) * 100

    print(f"Catchment match percentage: {matched_percentage:.2f}%")

    # ------------------------------------------------
    # Missing values
    # ------------------------------------------------

    print("\n========== MISSING VALUE CHECK ==========")

    for name, df in [
        ("GPS", gps),
        ("Matches", matches),
        ("Visits", visits),
        ("Stores", stores)
    ]:

        missing = int(df.isna().sum().sum())

        print(f"{name} missing values: {missing}")

        if missing > 0:
            raise ValueError(f"{name} contains missing values")

    print("[PASS] No missing values")

    # ------------------------------------------------
    # Coordinate validation
    # ------------------------------------------------

    print("\n========== COORDINATE VALIDATION ==========")

    valid_gps = (
        gps["latitude"].between(-90, 90).all()
        and gps["longitude"].between(-180, 180).all()
    )

    valid_matches = (
        matches["latitude"].between(-90, 90).all()
        and matches["longitude"].between(-180, 180).all()
    )

    print(f"Raw GPS coordinates valid: {valid_gps}")
    print(f"Matched GPS coordinates valid: {valid_matches}")

    if not valid_gps or not valid_matches:
        raise ValueError("Invalid GPS coordinates detected")

    # ------------------------------------------------
    # Store consistency
    # ------------------------------------------------

    print("\n========== STORE VALIDATION ==========")

    known_stores = set(stores["store_id"])
    matched_stores = set(matches["store_id"])
    visit_stores = set(visits["store_id"])

    unknown_stores = (
        matched_stores - known_stores
    ) | (
        visit_stores - known_stores
    )

    print(f"Known store IDs: {len(known_stores)}")
    print(f"Stores in matches: {len(matched_stores)}")
    print(f"Stores in visits: {len(visit_stores)}")

    if unknown_stores:
        raise ValueError(f"Unknown store IDs: {unknown_stores}")

    print("[PASS] All store IDs are valid")

    # ------------------------------------------------
    # Aggregation consistency
    # ------------------------------------------------

    print("\n========== VISIT AGGREGATION VALIDATION ==========")

    grouped = (
        matches.groupby(
            ["device_id", "store_id", "date"]
        )
        .size()
        .reset_index(name="calculated_observations")
    )

    comparison = visits.merge(
        grouped,
        on=["device_id", "store_id", "date"],
        how="outer",
        indicator=True
    )

    if not (comparison["_merge"] == "both").all():
        raise ValueError("Visit aggregation keys do not match")

    if not (
        comparison["total_observations"]
        == comparison["calculated_observations"]
    ).all():
        raise ValueError("Observation totals do not match")

    print("[PASS] Device-store-date aggregation matches")
    
    # ------------------------------------------------
    # Duplicate checks
    # ------------------------------------------------

    print("\n========== DUPLICATE CHECK ==========")

    duplicate_visits = visits.duplicated(
        subset=["device_id", "store_id", "date"]
    ).sum()

    print(f"Duplicate visit groups: {duplicate_visits}")

    if duplicate_visits:
        raise ValueError("Duplicate device-store-date records found")

    print("[PASS] No duplicate visit groups")

    # ------------------------------------------------
    # Final summary
    # ------------------------------------------------

    print("\n========== VALIDATION RESULT ==========")

    print("STATUS: ALL CHECKS PASSED")
    print("Dataset is ready for the next warehouse preparation step.")
    print("\nNOTE: The observations are synthetic, not real customer GPS data.")


if __name__ == "__main__":
    main()
