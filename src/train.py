import os
import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import log_loss, accuracy_score
from features import generate_all_features

FEATURE_COLS = [
    "home_elo", "away_elo", "elo_diff",
    "home_goals_for_roll5", "home_goals_against_roll5", "home_sot_roll5",
    "home_conversion_roll5", "home_defensive_solidity_roll5", "home_pts_roll5",
    "away_goals_for_roll5", "away_goals_against_roll5", "away_sot_roll5",
    "away_conversion_roll5", "away_defensive_solidity_roll5", "away_pts_roll5",
    "home_rest_days", "away_rest_days", "rest_diff"
]

TARGET_MAP = {"H": 0, "D": 1, "A": 2}

def train_and_bundle():
    df, league_profiles = generate_all_features()
    df = df.sort_values("Date").reset_index(drop=True)

    X = df[FEATURE_COLS]
    y = df["FTR"].map(TARGET_MAP)

    split_idx = int(len(df) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    model = XGBClassifier(
        n_estimators=250,
        max_depth=4,
        learning_rate=0.04,
        subsample=0.85,
        colsample_bytree=0.85,
        objective="multi:softprob",
        num_class=3,
        eval_metric="mlogloss",
        random_state=42
    )
    model.fit(X_train, y_train)

    probs = model.predict_proba(X_test)
    preds = np.argmax(probs, axis=1)
    print(f"Out-of-Sample Multi-Class Log-Loss: {log_loss(y_test, probs):.4f}")
    print(f"Out-of-Sample Accuracy: {accuracy_score(y_test, preds):.2%}")

    model.fit(X, y)

    os.makedirs("models", exist_ok=True)
    bundle = {
        "model": model,
        "feature_cols": FEATURE_COLS,
        "league_profiles": league_profiles,
        "leagues": list(league_profiles.keys())
    }
    joblib.dump(bundle, "models/match_intelligence_bundle.joblib")
    print("Saved multi-league production bundle to models/match_intelligence_bundle.joblib")

if __name__ == "__main__":
    train_and_bundle()