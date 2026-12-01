import logging
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_FILE = PROJECT_ROOT / "data" / "raw" / "vijayawada_retail.csv"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

CLEAN_FILE = PROCESSED_DIR / "vijayawada_retail_clean.csv"
REPORT_FILE = PROCESSED_DIR / "data_quality_report.txt"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def validate_retail_data():

    logging.info("Starting GeoPulse data validation.")

    if not RAW_FILE.exists():
        raise FileNotFoundError(f"Raw dataset not found: {RAW_FILE}")

    df = pd.read_csv(RAW_FILE)

    original_count = len(df)

    logging.info("Loaded %s retail records.", original_count)

    required_columns = ["shop", "latitude", "longitude"]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Required columns missing: {missing_columns}"
        )

    df = df.copy()

    # Remove records without essential information
    df = df.dropna(
        subset=["shop", "latitude", "longitude"]
    ).copy()

    # Normalize text fields
    df["shop"] = df["shop"].astype(str).str.strip()

    if "name" in df.columns:
        df["name"] = df["name"].str.strip()

    # Convert coordinates into numeric values
    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )

    df = df.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    # Validate geographic coordinate ranges
    valid_coordinates = (
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    )

    df = df[valid_coordinates].copy()

    # Remove duplicate OpenStreetMap elements
    if {"element", "id"}.issubset(df.columns):
        df = df.drop_duplicates(
            subset=["element", "id"]
        )
    else:
        df = df.drop_duplicates()

    # Save cleaned dataset
    df.to_csv(CLEAN_FILE, index=False)

    # Generate data quality report
    removed_records = original_count - len(df)

    report = [
        "GEOPULSE DATA QUALITY REPORT",
        "============================",
        f"Original records: {original_count}",
        f"Cleaned records: {len(df)}",
        f"Removed records: {removed_records}",
        f"Duplicate records remaining: {df.duplicated().sum()}",
        "",
        "Missing values:",
        df.isnull().sum().to_string(),
        "",
        "Data types:",
        df.dtypes.to_string()
    ]

    REPORT_FILE.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    logging.info("Data validation completed successfully.")
    logging.info("Original records: %s", original_count)
    logging.info("Cleaned records: %s", len(df))
    logging.info("Removed records: %s", removed_records)
    logging.info("Cleaned dataset: %s", CLEAN_FILE)
    logging.info("Quality report: %s", REPORT_FILE)


if __name__ == "__main__":
    validate_retail_data()