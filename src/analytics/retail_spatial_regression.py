"""
GeoPulse: Retail Spatial Regression Analysis

Study Area:
Vijayawada, Andhra Pradesh, India

Models:
1. Poisson Regression
2. Negative Binomial Regression
3. Zero-Inflated Negative Binomial Regression

Additional Analysis:
- Model comparison using AIC and BIC
- Regression coefficient analysis
- Statistical significance testing
- Predicted versus observed retail counts
- Pearson residual analysis
- Spatial autocorrelation using Global Moran's I
"""

import os
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import geopandas as gpd
import statsmodels.api as sm

from shapely import wkt
from statsmodels.discrete.discrete_model import NegativeBinomial
from statsmodels.discrete.count_model import ZeroInflatedNegativeBinomialP
from libpysal.weights import Queen
from esda.moran import Moran


# ============================================================
# CONFIGURATION
# ============================================================

INPUT_FILE = "data/processed/retail_grid_analysis.csv"

PROCESSED_DIR = "data/processed"
REPORT_DIR = "reports"
VISUALIZATION_DIR = "visualizations"

RANDOM_SEED = 42
PERMUTATIONS = 999

REQUIRED_COLUMNS = [
    "grid_id",
    "geometry",
    "retail_count",
    "nearest_retail_m",
    "area_sq_km"
]


# ============================================================
# CREATE OUTPUT DIRECTORIES
# ============================================================

def create_directories():

    os.makedirs(PROCESSED_DIR, exist_ok=True)
    os.makedirs(REPORT_DIR, exist_ok=True)
    os.makedirs(VISUALIZATION_DIR, exist_ok=True)


# ============================================================
# LOAD AND VALIDATE DATA
# ============================================================

def load_data():

    print("\n========== LOADING DATA ==========")

    if not os.path.exists(INPUT_FILE):
        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    df = pd.read_csv(INPUT_FILE)

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    if df.empty:
        raise ValueError("Input dataset is empty.")

    if df["grid_id"].duplicated().any():
        raise ValueError("Duplicate grid IDs detected.")

    numeric_columns = [
        "retail_count",
        "nearest_retail_m",
        "area_sq_km"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    if df[numeric_columns].isnull().any().any():
        raise ValueError(
            "Missing or invalid numeric values detected."
        )

    if not np.isfinite(
        df[numeric_columns].to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "Infinite numeric values detected."
        )

    if (df["retail_count"] < 0).any():
        raise ValueError(
            "Retail counts cannot be negative."
        )

    if not np.allclose(
        df["retail_count"],
        np.round(df["retail_count"])
    ):
        raise ValueError(
            "Retail counts must be whole numbers."
        )

    if (df["nearest_retail_m"] < 0).any():
        raise ValueError(
            "Nearest retail distances cannot be negative."
        )

    if (df["area_sq_km"] <= 0).any():
        raise ValueError(
            "Grid area must be greater than zero."
        )

    if df["geometry"].isnull().any():
        raise ValueError(
            "Missing geometry values detected."
        )

    df["retail_count"] = df["retail_count"].astype(int)

    print("Dataset loaded successfully.")
    print("Grid cells:", len(df))
    print("Total retail establishments:", df["retail_count"].sum())
    print("Zero-retail grids:", (df["retail_count"] == 0).sum())

    return df


# ============================================================
# PREPARE REGRESSION VARIABLES
# ============================================================

def prepare_variables(df):

    print("\n========== PREPARING VARIABLES ==========")

    y = df["retail_count"].astype(float)

    # Log transformation reduces skewness in distance.
    log_distance = np.log1p(df["nearest_retail_m"])

    distance_std = log_distance.std(ddof=0)

    if distance_std == 0:
        raise ValueError(
            "Nearest retail distance has no variation."
        )

    standardized_distance = (
        log_distance - log_distance.mean()
    ) / distance_std

    X = pd.DataFrame({
        "const": 1.0,
        "log_nearest_distance": standardized_distance
    }, index=df.index)

    print("Target variable: retail_count")
    print("Predictor: standardized log(1 + nearest_retail_m)")
    print("Observations:", len(y))

    return y, X


# ============================================================
# MODEL CONVERGENCE CHECK
# ============================================================

def check_convergence(model, model_name):

    if model_name == "Poisson Regression":
        return True

    mle_results = getattr(
        model,
        "mle_retvals",
        {}
    )

    return bool(mle_results.get("converged", False))


# ============================================================
# FIT REGRESSION MODELS
# ============================================================

def fit_models(y, X):

    print("\n========== FITTING REGRESSION MODELS ==========")

    models = {}

    # --------------------------------------------------------
    # 1. POISSON REGRESSION
    # --------------------------------------------------------

    print("\nFitting Poisson Regression...")

    poisson_model = sm.GLM(
        y,
        X,
        family=sm.families.Poisson()
    ).fit()

    models["Poisson Regression"] = poisson_model

    print("Poisson Regression fitted.")

    # --------------------------------------------------------
    # 2. NEGATIVE BINOMIAL REGRESSION
    # --------------------------------------------------------

    print("\nFitting Negative Binomial Regression...")

    nb_model = NegativeBinomial(
        y,
        X,
        loglike_method="nb2"
    )

    nb_results = nb_model.fit(
        method="bfgs",
        maxiter=1000,
        disp=False
    )

    models["Negative Binomial Regression"] = nb_results

    print("Negative Binomial Regression fitted.")

    # --------------------------------------------------------
    # 3. ZERO-INFLATED NEGATIVE BINOMIAL
    # --------------------------------------------------------

    print("\nFitting Zero-Inflated Negative Binomial...")

    inflation_X = pd.DataFrame(
        {"inflate_const": np.ones(len(y))},
        index=y.index
    )

    zinb_model = ZeroInflatedNegativeBinomialP(
        endog=y,
        exog=X,
        exog_infl=inflation_X,
        inflation="logit",
        p=2
    )

    zinb_results = zinb_model.fit(
        method="bfgs",
        maxiter=1000,
        disp=False
    )

    models["Zero-Inflated Negative Binomial"] = zinb_results

    print("Zero-Inflated Negative Binomial fitted.")

    return models


# ============================================================
# MODEL COMPARISON
# ============================================================

def compare_models(models):

    print("\n========== MODEL COMPARISON ==========")

    comparison = []

    for name, model in models.items():

        converged = check_convergence(
            model,
            name
        )

        log_likelihood = float(model.llf)
        parameter_count = len(model.params)
        observations = int(model.nobs)

        aic = -2 * log_likelihood + 2 * parameter_count

        bic = (
            -2 * log_likelihood
            + np.log(observations) * parameter_count
        )

        comparison.append({
            "Model": name,
            "AIC": aic,
            "BIC": bic,
            "Log_Likelihood": log_likelihood,
            "Parameters": parameter_count,
            "Converged": converged
        })

    comparison_df = pd.DataFrame(comparison)

    comparison_df = comparison_df.sort_values(
        by="AIC"
    ).reset_index(drop=True)

    comparison_df.to_csv(
        os.path.join(
            REPORT_DIR,
            "retail_regression_model_comparison.csv"
        ),
        index=False
    )

    print(comparison_df.to_string(index=False))

    converged_models = comparison_df[
        comparison_df["Converged"]
    ]

    if converged_models.empty:
        raise RuntimeError(
            "No regression model converged successfully."
        )

    best_model_name = converged_models.iloc[0]["Model"]

    print("\nBest converged model by AIC:")
    print(best_model_name)

    return comparison_df, best_model_name


# ============================================================
# REGRESSION COEFFICIENT ANALYSIS
# ============================================================

def save_coefficients(models):

    print("\n========== COEFFICIENT ANALYSIS ==========")

    coefficient_records = []

    for model_name, model in models.items():

        params = pd.Series(model.params)

        standard_errors = pd.Series(
            model.bse,
            index=params.index
        )

        p_values = pd.Series(
            model.pvalues,
            index=params.index
        )

        for variable in params.index:

            p_value = float(p_values[variable])

            if p_value < 0.001:
                significance = "***"
            elif p_value < 0.01:
                significance = "**"
            elif p_value < 0.05:
                significance = "*"
            else:
                significance = "Not Significant"

            coefficient_records.append({
                "Model": model_name,
                "Variable": variable,
                "Coefficient": float(params[variable]),
                "Standard_Error": float(
                    standard_errors[variable]
                ),
                "P_Value": p_value,
                "Significance": significance
            })

    coefficient_df = pd.DataFrame(
        coefficient_records
    )

    coefficient_df.to_csv(
        os.path.join(
            REPORT_DIR,
            "retail_regression_coefficients.csv"
        ),
        index=False
    )

    print(coefficient_df.to_string(index=False))

    return coefficient_df


# ============================================================
# PREDICTION AND PEARSON RESIDUAL ANALYSIS
# ============================================================

def generate_predictions(df, y, X, models, best_model_name):

    print("\n========== PREDICTION ANALYSIS ==========")

    best_model = models[best_model_name]

    predicted = np.asarray(
        best_model.predict(X),
        dtype=float
    )

    predicted = np.maximum(predicted, 0)

    if not np.isfinite(predicted).all():
        raise ValueError(
            "Invalid predicted values detected."
        )

    # Pearson residuals are calculated using the
    # Negative Binomial variance function.
    # This provides a consistent NB2 residual diagnostic.
    nb_model = models["Negative Binomial Regression"]

    nb_alpha = float(
        pd.Series(nb_model.params).iloc[-1]
    )

    nb_alpha = max(nb_alpha, 0)

    nb_mean = np.asarray(
        nb_model.predict(X),
        dtype=float
    )

    nb_mean = np.maximum(nb_mean, 1e-10)

    nb_variance = (
        nb_mean + nb_alpha * (nb_mean ** 2)
    )

    pearson_residuals = (
        y.to_numpy() - nb_mean
    ) / np.sqrt(
        np.maximum(nb_variance, 1e-10)
    )

    prediction_df = df[
        ["grid_id", "retail_count", "nearest_retail_m"]
    ].copy()

    prediction_df["predicted_retail_count"] = predicted

    prediction_df["nb_predicted_retail_count"] = nb_mean

    prediction_df["pearson_residual"] = pearson_residuals

    prediction_df["absolute_error"] = np.abs(
        prediction_df["retail_count"]
        - prediction_df["predicted_retail_count"]
    )

    output_file = os.path.join(
        PROCESSED_DIR,
        "retail_regression_predictions.csv"
    )

    prediction_df.to_csv(
        output_file,
        index=False
    )

    mae = np.mean(
        np.abs(y.to_numpy() - predicted)
    )

    rmse = np.sqrt(
        np.mean((y.to_numpy() - predicted) ** 2)
    )

    print("Selected model:", best_model_name)
    print("Mean Absolute Error:", round(mae, 4))
    print("Root Mean Squared Error:", round(rmse, 4))
    print("Average predicted retail count:", round(predicted.mean(), 4))

    print("\nPrediction dataset saved:")
    print(output_file)

    return prediction_df, nb_mean, pearson_residuals


# ============================================================
# SPATIAL RESIDUAL AUTOCORRELATION
# ============================================================

def spatial_residual_analysis(
    df,
    pearson_residuals
):

    print("\n========== SPATIAL RESIDUAL ANALYSIS ==========")

    geometry = df["geometry"].apply(
        lambda value: (
            wkt.loads(value)
            if isinstance(value, str)
            else value
        )
    )

    spatial_df = gpd.GeoDataFrame(
        df.copy(),
        geometry=geometry,
        crs="EPSG:32644"
    )

    if spatial_df.geometry.isnull().any():
        raise ValueError(
            "Invalid geometry detected."
        )

    if not spatial_df.geometry.is_valid.all():
        raise ValueError(
            "Invalid grid geometry detected."
        )

    # Queen contiguity spatial weights.
    weights = Queen.from_dataframe(
        spatial_df,
        use_index=False
    )

    weights.transform = "R"

    print("Spatial units:", weights.n)
    print("Disconnected units:", len(weights.islands))
    print(
        "Average neighbours:",
        round(
            np.mean(
                [len(neighbours) for neighbours in weights.neighbors.values()]
            ),
            2
        )
    )

    if len(weights.islands) > 0:
        raise ValueError(
            "Disconnected grid cells detected. "
            "Review the spatial grid before Moran analysis."
        )

    if len(pearson_residuals) != weights.n:
        raise ValueError(
            "Residual count does not match spatial units."
        )

    # Set the random seed before running permutations.
    np.random.seed(RANDOM_SEED)

    moran_result = Moran(
        pearson_residuals,
        weights,
        permutations=PERMUTATIONS
    )

    print("\nGLOBAL MORAN'S I RESULTS")

    print("Moran's I:", round(moran_result.I, 6))
    print("Expected I:", round(moran_result.EI, 6))
    print("Z-score:", round(moran_result.z_sim, 6))
    print("Permutation p-value:", round(moran_result.p_sim, 6))

    if moran_result.p_sim < 0.05:

        if moran_result.I > 0:
            interpretation = "Positive spatial autocorrelation"
        elif moran_result.I < 0:
            interpretation = "Negative spatial autocorrelation"
        else:
            interpretation = "No meaningful spatial autocorrelation"

    else:
        interpretation = "No statistically significant spatial autocorrelation"

    print("Interpretation:", interpretation)

    diagnostics = pd.DataFrame([{
        "Spatial_Units": weights.n,
        "Disconnected_Units": len(weights.islands),
        "Moran_I": moran_result.I,
        "Expected_I": moran_result.EI,
        "Z_Score": moran_result.z_sim,
        "Permutation_P_Value": moran_result.p_sim,
        "Permutations": PERMUTATIONS,
        "Interpretation": interpretation
    }])

    diagnostics.to_csv(
        os.path.join(
            REPORT_DIR,
            "retail_regression_spatial_diagnostics.csv"
        ),
        index=False
    )

    return spatial_df


# ============================================================
# VISUALIZATIONS
# ============================================================

def create_visualizations(
    y,
    predicted,
    pearson_residuals,
    df
):

    print("\n========== GENERATING VISUALIZATIONS ==========")

    # --------------------------------------------------------
    # 1. ACTUAL VS PREDICTED
    # --------------------------------------------------------

    plt.figure(figsize=(9, 6))

    plt.scatter(
        y,
        predicted,
        alpha=0.7
    )

    maximum = max(
        float(np.max(y)),
        float(np.max(predicted)),
        1
    )

    plt.plot(
        [0, maximum],
        [0, maximum],
        linestyle="--"
    )

    plt.xlabel("Actual Retail Count")
    plt.ylabel("Predicted Retail Count")

    plt.title(
        "Actual vs Predicted Retail Counts"
    )

    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        os.path.join(
            VISUALIZATION_DIR,
            "retail_regression_actual_vs_predicted.png"
        ),
        dpi=300
    )

    plt.close()

    # --------------------------------------------------------
    # 2. PEARSON RESIDUAL DISTRIBUTION
    # --------------------------------------------------------

    plt.figure(figsize=(9, 6))

    plt.hist(
        pearson_residuals,
        bins=30,
        edgecolor="black"
    )

    plt.axvline(
        0,
        linestyle="--"
    )

    plt.xlabel("Pearson Residual")
    plt.ylabel("Frequency")

    plt.title(
        "Negative Binomial Pearson Residual Distribution"
    )

    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        os.path.join(
            VISUALIZATION_DIR,
            "retail_regression_residual_distribution.png"
        ),
        dpi=300
    )

    plt.close()

    # --------------------------------------------------------
    # 3. DISTANCE VS RETAIL COUNT
    # --------------------------------------------------------

    plt.figure(figsize=(9, 6))

    plt.scatter(
        df["nearest_retail_m"],
        df["retail_count"],
        alpha=0.7
    )

    plt.xlabel("Nearest Retail Distance (meters)")
    plt.ylabel("Retail Count")

    plt.title(
        "Nearest Retail Distance vs Retail Count"
    )

    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        os.path.join(
            VISUALIZATION_DIR,
            "retail_distance_count_relationship.png"
        ),
        dpi=300
    )

    plt.close()

    print("Three visualizations generated successfully.")


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    print("\n")
    print("=" * 65)
    print("GEOPULSE: RETAIL SPATIAL REGRESSION ANALYSIS")
    print("Study Area: Vijayawada, Andhra Pradesh, India")
    print("=" * 65)

    create_directories()

    df = load_data()

    y, X = prepare_variables(df)

    models = fit_models(y, X)

    comparison_df, best_model_name = compare_models(
        models
    )

    coefficient_df = save_coefficients(
        models
    )

    prediction_df, nb_mean, pearson_residuals = generate_predictions(
        df,
        y,
        X,
        models,
        best_model_name
    )

    spatial_residual_analysis(
        df,
        pearson_residuals
    )

    selected_predictions = prediction_df[
        "predicted_retail_count"
    ].to_numpy()

    create_visualizations(
        y.to_numpy(),
        selected_predictions,
        pearson_residuals,
        df
    )

    print("\n")
    print("=" * 65)
    print("GEOPULSE REGRESSION ANALYSIS COMPLETED")
    print("=" * 65)

    print("\nBest Model:", best_model_name)

    print("\nGenerated Reports:")
    print("- reports/retail_regression_model_comparison.csv")
    print("- reports/retail_regression_coefficients.csv")
    print("- reports/retail_regression_spatial_diagnostics.csv")

    print("\nGenerated Processed Data:")
    print("- data/processed/retail_regression_predictions.csv")

    print("\nGenerated Visualizations:")
    print("- visualizations/retail_regression_actual_vs_predicted.png")
    print("- visualizations/retail_regression_residual_distribution.png")
    print("- visualizations/retail_distance_count_relationship.png")

    print("\nAll analysis steps completed.")


if __name__ == "__main__":
    main()