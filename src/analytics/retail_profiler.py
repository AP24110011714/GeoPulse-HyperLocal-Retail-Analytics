import logging
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "vijayawada_retail_clean.csv"
OUTPUT_DIR = PROJECT_ROOT / "reports"
VISUAL_DIR = PROJECT_ROOT / "visualizations"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
VISUAL_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def generate_retail_analysis():

    logging.info("Starting GeoPulse retail analysis.")

    df = pd.read_csv(INPUT_FILE)

    if df.empty:
        raise ValueError("The cleaned dataset is empty.")

    category_counts = (
        df["shop"]
        .value_counts()
        .rename_axis("retail_category")
        .reset_index(name="store_count")
    )

    category_counts["percentage"] = (
        category_counts["store_count"] / len(df) * 100
    ).round(2)

    category_counts.to_csv(
        OUTPUT_DIR / "retail_category_analysis.csv",
        index=False
    )

    category_counts.head(15).plot(
        x="retail_category",
        y="store_count",
        kind="bar",
        legend=False,
        figsize=(12, 6)
    )

    plt.title("Top 15 Retail Categories in Vijayawada")
    plt.xlabel("Retail Category")
    plt.ylabel("Number of Mapped Retail Locations")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()

    plt.savefig(
        VISUAL_DIR / "retail_category_distribution.png",
        dpi=300
    )

    plt.close()

    logging.info("Total retail locations: %s", len(df))
    logging.info("Unique retail categories: %s", df["shop"].nunique())
    logging.info("Retail analysis completed successfully.")


if __name__ == "__main__":
    generate_retail_analysis()