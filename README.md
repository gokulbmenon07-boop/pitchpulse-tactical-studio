# ⚽ PitchPulse: Premier League Match Intelligence & Simulation Lab

An end-to-end machine learning pipeline and interactive analytics dashboard that predicts English Premier League match outcomes (**Home Win / Draw / Away Win**) and simulates **10,000 Monte Carlo scorelines** per fixture.

![Elo Leaderboard](assets/elo_leaderboard.png)

---

## 🎯 Engineering Highlights
- **Zero-Leakage Time-Series Pipeline:** Merges 6 seasons (2,030 matches) of historical Premier League match logs, enforcing strict chronological sorting and shifted rolling windows (`.shift(1).rolling(5)`) so future match data never leaks into pre-match features.
- **Dynamic Club Elo Engine:** Tracks long-term club strength (`base = 1500`) updated match-by-match with goal-margin multipliers and home-field advantage adjustments.
- **Tactical Efficiency & Fatigue Modeling:** Engineers rolling shot-on-target conversion rates, defensive solidity metrics, rest-day recovery windows, and direct head-to-head matchup differentials.
- **Multi-Model Benchmarking:** Evaluates **Logistic Regression**, **Random Forest**, and **XGBoost** on a strict chronological 80/20 train-test split, selecting the champion model via **Multi-Class Log-Loss** for calibrated probabilities.
- **10,000-Run Monte Carlo Scoreline Simulator:** Estimates fixture Expected Goals ($\lambda_{\text{home}}, \lambda_{\text{away}}$) and runs Poisson simulations to surface top probable scorelines, Over/Under 2.5 goals, and BTTS probabilities.

---

## 📊 Model Explainability & Diagnostics

| Feature Importance | Out-of-Sample Confusion Matrix |
| :---: | :---: |
| ![Feature Importance](assets/feature_importance.png) | ![Confusion Matrix](assets/confusion_matrix.png) |

### Key Analytical Findings
- **Defensive Vulnerability Drives Upsets:** A home team's 5-game rolling goals conceded (`home_goals_against_roll5`) and defensive solidity rank among the strongest predictors of match outcomes.
- **Elo + Form Synergy:** Combining long-term club class (`home_elo`, `elo_diff`) with short-term attacking output (`away_goals_for_roll5`) produces well-calibrated outcome probabilities.

---

## 🗂️ Repository Structure
```text
football-match-intelligence/
├── app.py                     # Interactive Streamlit & Plotly Match Lab UI
├── requirements.txt           # Pinned Python dependencies
├── assets/                    # High-resolution diagnostic & Elo ranking charts
├── data/
│   ├── raw/                   # Historical Premier League match CSVs
│   └── processed/             # Cleaned & feature-engineered datasets
├── models/
│   └── match_intelligence_bundle.joblib  # Production model + club profiles
└── src/
    ├── data_loader.py         # Multi-season ingestion & chronological cleaning
    ├── features.py            # Dynamic Elo & shifted 5-game rolling form engine
    ├── train.py               # Chronological 80/20 benchmark & model serialization
    ├── simulator.py           # 10,000-run Poisson Monte Carlo simulation engine
    └── evaluate.py            # Model explainability & visual asset generator