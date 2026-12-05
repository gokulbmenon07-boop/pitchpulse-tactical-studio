from collections import Counter
import numpy as np


def simulate_match(home_prof: dict, away_prof: dict, n_sims: int = 10000, seed: int = 42) -> dict:
    """
    Estimate expected goals (lambda_home, lambda_away) from rolling attacking/defensive
    form + Dynamic Elo differential, then run n_sims Poisson Monte Carlo scoreline simulations.
    """
    rng = np.random.default_rng(seed)

    # Blend attacking output with opponent vulnerability + home advantage
    home_attack = 0.55 * home_prof["goals_for_roll5"] + 0.45 * away_prof["goals_against_roll5"]
    away_attack = 0.55 * away_prof["goals_for_roll5"] + 0.45 * home_prof["goals_against_roll5"]

    # Adjust expected goals slightly by Elo strength gap (capped for realistic scorelines)
    elo_diff = home_prof["elo"] - away_prof["elo"]
    elo_factor = np.clip(elo_diff / 1200.0, -0.35, 0.35)

    lambda_home = float(np.clip((home_attack + 0.18) * (1.0 + elo_factor), 0.35, 3.8))
    lambda_away = float(np.clip(away_attack * (1.0 - elo_factor), 0.25, 3.5))

    home_goals = rng.poisson(lambda_home, size=n_sims)
    away_goals = rng.poisson(lambda_away, size=n_sims)

    scorelines = [f"{int(h)}-{int(a)}" for h, a in zip(home_goals, away_goals)]
    counts = Counter(scorelines)
    top_scorelines = [(score, cnt / n_sims) for score, cnt in counts.most_common(5)]

    btts_prob = float(np.mean((home_goals > 0) & (away_goals > 0)))
    over25_prob = float(np.mean((home_goals + away_goals) > 2))

    return {
        "lambda_home": round(lambda_home, 2),
        "lambda_away": round(lambda_away, 2),
        "top_scorelines": top_scorelines,
        "btts_prob": round(btts_prob, 4),
        "over25_prob": round(over25_prob, 4),
    }