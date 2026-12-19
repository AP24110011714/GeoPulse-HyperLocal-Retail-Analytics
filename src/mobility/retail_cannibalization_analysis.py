"""
GeoPulse: Retail Cannibalization Analysis

Measures simulated visitor overlap between store catchments.

Important:
This is a visitor-overlap proxy, not a measurement of
actual customer loss, lost revenue, or causal cannibalization.
"""

import os
import itertools
import pandas as pd


# ==========================================================
# CONFIGURATION
# ==========================================================

INPUT_FILE = "data/processed/gps_store_catchment_matches.csv"

OUTPUT_DIR = "data/processed"

PAIR_DAILY_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "store_pair_daily_overlap.csv"
)

PAIR_SUMMARY_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "store_pair_cannibalization.csv"
)

TARGET_SUMMARY_OUTPUT = os.path.join(
    OUTPUT_DIR,
    "store_a_b_cannibalization_summary.csv"
)

TARGET_STORE_A = "STORE_A"
TARGET_STORE_B = "STORE_B"

PERIODS = {
    "Morning": (6, 11),
    "Evening": (17, 21),
    "All Day": (0, 23)
}


# ==========================================================
# STEP 1: LOAD DATA
# ==========================================================

def load_data():

    print("\n========== LOADING MATCHED MOBILITY DATA ==========")

    df = pd.read_csv(INPUT_FILE)

    df["timestamp"] = pd.to_datetime(df["timestamp"])

    df["date"] = pd.to_datetime(
        df["date"]
    ).dt.date

    df["hour"] = pd.to_numeric(
        df["hour"],
        errors="coerce"
    )

    df = df.dropna(
        subset=["device_id", "store_id", "date", "hour"]
    )

    df["hour"] = df["hour"].astype(int)

    print("Matched observations:", len(df))
    print("Unique devices:", df["device_id"].nunique())
    print("Stores:", df["store_id"].nunique())
    print("Simulation dates:", df["date"].nunique())

    return df


# ==========================================================
# STEP 2: CREATE DEVICE-STORE-DATE MEMBERSHIPS
# ==========================================================

def prepare_visits(df):

    print("\n========== PREPARING DEVICE VISITS ==========")

    records = []

    for period, (start_hour, end_hour) in PERIODS.items():

        subset = df[
            df["hour"].between(start_hour, end_hour)
        ].copy()

        visits = (
            subset.groupby(
                ["device_id", "store_id", "date"]
            )
            .agg(
                first_observation=("timestamp", "min"),
                last_observation=("timestamp", "max"),
                observation_count=("timestamp", "count")
            )
            .reset_index()
        )

        visits["period"] = period

        records.append(visits)

        print(
            f"{period}: {len(visits)} device-store-date records"
        )

    result = pd.concat(
        records,
        ignore_index=True
    )

    return result


# ==========================================================
# STEP 3: CALCULATE DAILY STORE-PAIR OVERLAP
# ==========================================================

def calculate_daily_overlap(visits):

    print("\n========== DAILY STORE-PAIR OVERLAP ==========")

    stores = sorted(visits["store_id"].unique())

    pairs = list(
        itertools.combinations(stores, 2)
    )

    results = []

    dates = sorted(visits["date"].unique())

    for store_a, store_b in pairs:

        for date in dates:

            for period in PERIODS:

                subset = visits[
                    (visits["date"] == date)
                    & (visits["period"] == period)
                ]

                devices_a = set(
                    subset.loc[
                        subset["store_id"] == store_a,
                        "device_id"
                    ]
                )

                devices_b = set(
                    subset.loc[
                        subset["store_id"] == store_b,
                        "device_id"
                    ]
                )

                shared = devices_a.intersection(devices_b)

                union = devices_a.union(devices_b)

                overlap_a = (
                    len(shared) / len(devices_a) * 100
                    if devices_a else 0
                )

                overlap_b = (
                    len(shared) / len(devices_b) * 100
                    if devices_b else 0
                )

                jaccard = (
                    len(shared) / len(union) * 100
                    if union else 0
                )

                results.append({

                    "date": date,

                    "period": period,

                    "store_a": store_a,

                    "store_b": store_b,

                    "store_a_devices": len(devices_a),

                    "store_b_devices": len(devices_b),

                    "shared_devices": len(shared),

                    "overlap_pct_of_a": round(
                        overlap_a, 2
                    ),

                    "overlap_pct_of_b": round(
                        overlap_b, 2
                    ),

                    "jaccard_similarity_pct": round(
                        jaccard, 2
                    )

                })

    result = pd.DataFrame(results)

    result.to_csv(
        PAIR_DAILY_OUTPUT,
        index=False
    )

    print("Store pairs:", len(pairs))
    print("Daily comparison records:", len(result))

    return result


# ==========================================================
# STEP 4: AGGREGATE STORE-PAIR METRICS
# ==========================================================

def calculate_pair_summary(daily):

    print("\n========== STORE-PAIR SUMMARY ==========")

    summary = (
        daily.groupby(
            ["store_a", "store_b", "period"]
        )
        .agg(
            total_store_a_device_days=(
                "store_a_devices", "sum"
            ),
            total_store_b_device_days=(
                "store_b_devices", "sum"
            ),
            shared_device_days=(
                "shared_devices", "sum"
            ),
            average_daily_overlap_pct=(
                "overlap_pct_of_a", "mean"
            )
        )
        .reset_index()
    )

    summary["overlap_pct_of_a"] = (
        summary["shared_device_days"]
        / summary["total_store_a_device_days"]
        .replace(0, pd.NA)
        * 100
    )

    summary["overlap_pct_of_a"] = (
        summary["overlap_pct_of_a"]
        .fillna(0)
        .round(2)
    )

    summary["average_daily_overlap_pct"] = (
        summary["average_daily_overlap_pct"].round(2)
    )

    summary.to_csv(
        PAIR_SUMMARY_OUTPUT,
        index=False
    )

    print(
        summary[
            summary["period"].isin(
                ["Morning", "Evening", "All Day"]
            )
        ]
        .sort_values(
            "overlap_pct_of_a",
            ascending=False
        )
        .head(15)
        .to_string(index=False)
    )

    return summary


# ==========================================================
# STEP 5: STORE A VS STORE B ANALYSIS
# ==========================================================

def analyze_target_stores(summary):

    print("\n========== STORE A VS STORE B ==========")

    target = summary[
        (summary["store_a"] == TARGET_STORE_A)
        & (summary["store_b"] == TARGET_STORE_B)
    ].copy()

    if target.empty:

        print("Target store pair not found.")

        return

    target.to_csv(
        TARGET_SUMMARY_OUTPUT,
        index=False
    )

    print(
        target[
            [
                "period",
                "total_store_a_device_days",
                "total_store_b_device_days",
                "shared_device_days",
                "overlap_pct_of_a",
                "average_daily_overlap_pct"
            ]
        ].to_string(index=False)
    )


# ==========================================================
# STEP 6: IDENTIFY HIGHEST OVERLAP PAIRS
# ==========================================================

def identify_top_pairs(summary):

    print("\n========== TOP OVERLAPPING STORE PAIRS ==========")

    all_day = summary[
        summary["period"] == "All Day"
    ].copy()

    top = all_day.sort_values(
        "overlap_pct_of_a",
        ascending=False
    ).head(10)

    print(
        top[
            [
                "store_a",
                "store_b",
                "shared_device_days",
                "overlap_pct_of_a"
            ]
        ].to_string(index=False)
    )


# ==========================================================
# MAIN PIPELINE
# ==========================================================

def main():

    print("\n" + "=" * 65)
    print("GEOPULSE RETAIL CANNIBALIZATION ANALYSIS")
    print("=" * 65)

    os.makedirs(
        OUTPUT_DIR,
        exist_ok=True
    )

    df = load_data()

    visits = prepare_visits(df)

    daily = calculate_daily_overlap(visits)

    summary = calculate_pair_summary(daily)

    analyze_target_stores(summary)

    identify_top_pairs(summary)

    print("\n========== PIPELINE COMPLETED ==========")

    print("\nGenerated files:")

    print(PAIR_DAILY_OUTPUT)
    print(PAIR_SUMMARY_OUTPUT)
    print(TARGET_SUMMARY_OUTPUT)


if __name__ == "__main__":
    main()