import os
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import ConfusionMatrixDisplay, confusion_matrix


def generate_portfolio_visuals(
    data_path="data/processed/featured_matches.csv",
    bundle_path="models/match_intelligence_bundle.joblib",
    assets_dir="assets"
):
    os.makedirs(assets_dir, exist_ok=True)
    plt.style.use("dark_background")

    df = pd.read_csv(data_path).sort_values("Date").reset_index(drop=True)
    bundle = joblib.load(bundle_path)

    model = bundle["model"]
    model_name = bundle["model_name"]
    feature_cols = bundle["feature_cols"]
    team_profiles = bundle["team_profiles"]

    # Recreate exact chronological 80/20 test split
    split_idx = int(len(df) * 0.80)
    X_test = df[feature_cols].iloc[split_idx:]
    y_test = df["target"].iloc[split_idx:]
    y_pred = model.predict(X_test)

    # ---------------------------------------------------------
    # 1. Confusion Matrix Heatmap
    # ---------------------------------------------------------
    cm = confusion_matrix(y_test, y_pred)
    fig, ax = plt.subplots(figsize=(7, 5.5))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["Home Win", "Draw", "Away Win"],
        yticklabels=["Home Win", "Draw", "Away Win"],
        cbar=False,
        annot_kws={"size": 13, "weight": "bold"},
        ax=ax
    )
    ax.set_title(f"{model_name} — Out-of-Sample Confusion Matrix", fontsize=13, fontweight="bold", pad=14)
    ax.set_xlabel("Predicted Outcome", fontsize=11, labelpad=10)
    ax.set_ylabel("Actual Outcome", fontsize=11, labelpad=10)
    plt.tight_layout()
    cm_path = os.path.join(assets_dir, "confusion_matrix.png")
    plt.savefig(cm_path, dpi=300)
    plt.close()

    # ---------------------------------------------------------
    # 2. Top 12 Feature Importances / Coefficients
    # ---------------------------------------------------------
    if hasattr(model, "feature_importances_"):
        importances = model.feature_importances_
    elif hasattr(model, "named_steps"):
        # For Logistic Regression pipeline, use mean absolute standardized coefficient across classes
        clf = model.named_steps["logisticregression"]
        importances = np.mean(np.abs(clf.coef_), axis=0)
    else:
        importances = np.ones(len(feature_cols))

    feat_df = (
        pd.DataFrame({"Feature": feature_cols, "Importance": importances})
        .sort_values("Importance", ascending=False)
        .head(12)
    )

    fig, ax = plt.subplots(figsize=(9, 5.5))
    sns.barplot(
        data=feat_df,
        x="Importance",
        y="Feature",
        hue="Feature",
        palette="viridis",
        legend=False,
        ax=ax
    )
    ax.set_title(f"Top 12 Predictive Signals ({model_name})", fontsize=13, fontweight="bold", pad=14)
    ax.set_xlabel("Relative Signal Weight", fontsize=11)
    ax.set_ylabel("")
    plt.tight_layout()
    fi_path = os.path.join(assets_dir, "feature_importance.png")
    plt.savefig(fi_path, dpi=300)
    plt.close()

    # ---------------------------------------------------------
    # 3. Dynamic Elo Power Rankings (Top 15 Clubs)
    # ---------------------------------------------------------
    elo_df = (
        pd.DataFrame([
            {"Club": club, "Elo": stats["elo"]}
            for club, stats in team_profiles.items()
        ])
        .sort_values("Elo", ascending=False)
        .head(15)
    )

    fig, ax = plt.subplots(figsize=(9, 6))
    bars = sns.barplot(
        data=elo_df,
        x="Elo",
        y="Club",
        hue="Club",
        palette="crest",
        legend=False,
        ax=ax
    )
    ax.set_xlim(elo_df["Elo"].min() - 40, elo_df["Elo"].max() + 35)
    for container in ax.containers:
        ax.bar_label(container, fmt="%.0f", padding=5, fontsize=9.5, color="white")

    ax.set_title("Dynamic Club Elo Power Rankings (Top 15)", fontsize=13, fontweight="bold", pad=14)
    ax.set_xlabel("Elo Rating (Base = 1500)", fontsize=11)
    ax.set_ylabel("")
    plt.tight_layout()
    elo_path = os.path.join(assets_dir, "elo_leaderboard.png")
    plt.savefig(elo_path, dpi=300)
    plt.close()

    print("Success! Generated 3 portfolio charts in /assets:")
    print(f"  1. {cm_path}")
    print(f"  2. {fi_path}")
    print(f"  3. {elo_path}")
    print("\nTop 5 Most Important Features:")
    for _, row in feat_df.head(5).iterrows():
        print(f"  - {row['Feature']}: {row['Importance']:.4f}")


if __name__ == "__main__":
    generate_portfolio_visuals()