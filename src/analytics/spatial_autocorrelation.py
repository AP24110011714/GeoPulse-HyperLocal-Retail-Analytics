import os
import numpy as np
import pandas as pd
import geopandas as gpd
import folium

from shapely import wkt
from libpysal.weights import Queen
from esda.moran import Moran, Moran_Local


# ============================================================
# FILE PATHS
# ============================================================

DATA_PATH = "data/processed/retail_grid_analysis.csv"

OUTPUT_PATH = "data/processed/retail_spatial_autocorrelation.csv"

SUMMARY_PATH = "reports/spatial_autocorrelation_summary.csv"

MAP_PATH = "visualizations/vijayawada_lisa_clusters.html"


# ============================================================
# BENJAMINI-HOCHBERG FDR CORRECTION
# ============================================================

def apply_fdr_correction(p_values):

    p_values = np.asarray(p_values, dtype=float)

    n = len(p_values)

    sorted_indices = np.argsort(p_values)

    sorted_p = p_values[sorted_indices]

    adjusted = sorted_p * n / np.arange(1, n + 1)

    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]

    adjusted = np.clip(adjusted, 0, 1)

    corrected_p = np.empty(n)

    corrected_p[sorted_indices] = adjusted

    return corrected_p


# ============================================================
# MAIN ANALYSIS
# ============================================================

def main():

    print("=" * 65)
    print("GLOBAL AND LOCAL MORAN'S I SPATIAL AUTOCORRELATION")
    print("=" * 65)

    # Set random seed for reproducibility
    np.random.seed(42)

    # Create output directories if they do not exist
    os.makedirs("data/processed", exist_ok=True)
    os.makedirs("reports", exist_ok=True)
    os.makedirs("visualizations", exist_ok=True)

    # --------------------------------------------------------
    # 1. LOAD DATA
    # --------------------------------------------------------

    print("\n1. Loading retail grid dataset...")

    data = pd.read_csv(DATA_PATH)

    data["geometry"] = data["geometry"].apply(wkt.loads)

    grid = gpd.GeoDataFrame(
        data,
        geometry="geometry",
        crs="EPSG:32644"
    )

    grid = grid.sort_values("grid_id").reset_index(drop=True)

    if grid["retail_count"].isnull().any():
        raise ValueError("Retail count contains missing values.")

    if (grid["retail_count"] < 0).any():
        raise ValueError("Retail count contains negative values.")

    y = grid["retail_count"].astype(float).values

    if np.var(y) == 0:
        raise ValueError("Retail counts have no variation.")

    print("Total grid cells:", len(grid))
    print("Total mapped retail establishments:", int(y.sum()))

    print("\nNote: Results use the retail counts in the")
    print("existing retail_grid_analysis.csv dataset.")

    # --------------------------------------------------------
    # 2. QUEEN CONTIGUITY SPATIAL WEIGHTS
    # --------------------------------------------------------

    print("\n2. Constructing Queen Contiguity Weights...")

    weights = Queen.from_dataframe(
        grid,
        ids=grid["grid_id"].tolist()
    )

    weights.transform = "R"

    print("Spatial units:", weights.n)
    print("Disconnected cells:", len(weights.islands))
    print("Average neighbours:", round(weights.mean_neighbors, 2))

    if weights.islands:
        raise ValueError(
            "Disconnected grid cells detected. "
            "Check the spatial grid before continuing."
        )

    # --------------------------------------------------------
    # 3. GLOBAL MORAN'S I
    # --------------------------------------------------------

    print("\n3. Calculating Global Moran's I...")

    moran = Moran(
        y,
        weights,
        permutations=999
    )

    print("\n" + "=" * 65)
    print("GLOBAL MORAN'S I RESULTS")
    print("=" * 65)

    print(f"Moran's I:       {moran.I:.6f}")
    print(f"Expected I:      {moran.EI:.6f}")
    print(f"Z-score:         {moran.z_sim:.6f}")
    print(f"P-value:         {moran.p_sim:.6f}")

    if moran.p_sim < 0.05:

        if moran.I > 0:
            global_interpretation = "Significant Positive Spatial Autocorrelation"

        elif moran.I < 0:
            global_interpretation = "Significant Negative Spatial Autocorrelation"

        else:
            global_interpretation = "No Spatial Autocorrelation"

    else:
        global_interpretation = "No Statistically Significant Spatial Autocorrelation"

    print("\nInterpretation:")
    print(global_interpretation)

    # --------------------------------------------------------
    # 4. LOCAL MORAN'S I (LISA)
    # --------------------------------------------------------

    print("\n4. Calculating Local Moran's I (LISA)...")

    lisa = Moran_Local(
        y,
        weights,
        permutations=999
    )

    grid["local_moran_i"] = lisa.Is

    grid["local_p_value"] = lisa.p_sim

    grid["local_z_score"] = lisa.z_sim

    grid["quadrant"] = lisa.q

    # --------------------------------------------------------
    # 5. FDR MULTIPLE TESTING CORRECTION
    # --------------------------------------------------------

    print("\n5. Applying Benjamini-Hochberg FDR Correction...")

    grid["fdr_adjusted_p_value"] = apply_fdr_correction(
        grid["local_p_value"].values
    )

    # --------------------------------------------------------
    # 6. IDENTIFY LISA CLUSTERS
    # --------------------------------------------------------

    print("\n6. Identifying Local Spatial Clusters...")

    cluster_labels = {
        1: "High-High",
        2: "Low-High",
        3: "Low-Low",
        4: "High-Low"
    }

    grid["cluster_type"] = grid["quadrant"].map(cluster_labels)

    grid["spatial_pattern"] = np.where(
        grid["fdr_adjusted_p_value"] < 0.05,
        grid["cluster_type"],
        "Not Significant"
    )

    print("\nLISA CLUSTER COUNTS")

    print(
        grid["spatial_pattern"]
        .value_counts()
        .to_string()
    )

    # --------------------------------------------------------
    # 7. GENERATE CSV OUTPUT
    # --------------------------------------------------------

    print("\n7. Generating spatial autocorrelation CSV...")

    output_data = pd.DataFrame(
        grid.drop(columns="geometry")
    )

    output_data.to_csv(
        OUTPUT_PATH,
        index=False
    )

    # --------------------------------------------------------
    # 8. GENERATE SUMMARY REPORT
    # --------------------------------------------------------

    print("\n8. Generating summary report...")

    summary = (
        grid.groupby("spatial_pattern")
        .agg(
            grid_cells=("grid_id", "count"),
            total_retail=("retail_count", "sum"),
            average_retail_count=("retail_count", "mean"),
            average_local_moran=("local_moran_i", "mean"),
            average_p_value=("local_p_value", "mean"),
            average_fdr_p_value=("fdr_adjusted_p_value", "mean")
        )
        .reset_index()
    )

    summary.to_csv(
        SUMMARY_PATH,
        index=False
    )

    print("\nLISA SUMMARY")

    print(summary.to_string(index=False))

    # --------------------------------------------------------
    # 9. GENERATE INTERACTIVE LISA MAP
    # --------------------------------------------------------

    print("\n9. Generating interactive LISA cluster map...")

    grid_wgs84 = grid.to_crs(epsg=4326)

    center = grid_wgs84.geometry.union_all().centroid

    lisa_map = folium.Map(
        location=[center.y, center.x],
        zoom_start=12,
        tiles="CartoDB positron"
    )

    color_mapping = {
        "High-High": "red",
        "Low-Low": "blue",
        "High-Low": "orange",
        "Low-High": "purple",
        "Not Significant": "lightgray"
    }

    def style_function(feature):

        pattern = feature["properties"]["spatial_pattern"]

        return {
            "fillColor": color_mapping.get(pattern, "gray"),
            "color": "black",
            "weight": 0.6,
            "fillOpacity": 0.65
        }

    tooltip = folium.GeoJsonTooltip(
        fields=[
            "grid_id",
            "retail_count",
            "local_moran_i",
            "local_p_value",
            "fdr_adjusted_p_value",
            "spatial_pattern"
        ],
        aliases=[
            "Grid ID:",
            "Retail Count:",
            "Local Moran's I:",
            "Raw P-value:",
            "FDR Adjusted P-value:",
            "Spatial Pattern:"
        ],
        localize=True
    )

    folium.GeoJson(
        grid_wgs84.to_json(),
        name="LISA Spatial Clusters",
        style_function=style_function,
        tooltip=tooltip
    ).add_to(lisa_map)

    # --------------------------------------------------------
    # 10. ADD MAP LEGEND
    # --------------------------------------------------------

    legend_html = """
    <div style="
        position: fixed;
        bottom: 35px;
        left: 35px;
        width: 205px;
        background-color: white;
        border: 2px solid grey;
        z-index: 9999;
        padding: 10px;
        font-size: 13px;
    ">
    <b>LISA Cluster Legend</b><br><br>

    <span style="color:red;">&#9632;</span> High-High<br>
    <span style="color:blue;">&#9632;</span> Low-Low<br>
    <span style="color:orange;">&#9632;</span> High-Low<br>
    <span style="color:purple;">&#9632;</span> Low-High<br>
    <span style="color:lightgray;">&#9632;</span> Not Significant<br>

    <br>
    <b>Significance:</b> FDR adjusted p &lt; 0.05
    </div>
    """

    lisa_map.get_root().html.add_child(
        folium.Element(legend_html)
    )

    folium.LayerControl().add_to(lisa_map)

    lisa_map.save(MAP_PATH)

    # --------------------------------------------------------
    # 11. FINAL OUTPUT
    # --------------------------------------------------------

    print("\n" + "=" * 65)
    print("SPATIAL AUTOCORRELATION ANALYSIS COMPLETED")
    print("=" * 65)

    print("\nGlobal Moran's I:", round(moran.I, 6))
    print("Global P-value:", round(moran.p_sim, 6))
    print("Interpretation:", global_interpretation)

    print("\nGenerated Files:")

    print("1.", OUTPUT_PATH)
    print("2.", SUMMARY_PATH)
    print("3.", MAP_PATH)

    print("\nAnalysis completed successfully!")


# ============================================================
# PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()