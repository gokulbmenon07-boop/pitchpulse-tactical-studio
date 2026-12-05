import os
import numpy as np
import pandas as pd

def safe_int(val, default=0):
    return int(val) if pd.notna(val) else default

def build_league_features(df_league):
    df = df_league.sort_values("Date").reset_index(drop=True).copy()
    elo_dict = {}
    base_elo = 1500.0
    k_factor = 20.0
    home_adv = 65.0

    home_elos, away_elos = [], []

    for _, row in df.iterrows():
        h, a = row["HomeTeam"], row["AwayTeam"]
        h_elo = elo_dict.get(h, base_elo)
        a_elo = elo_dict.get(a, base_elo)
        home_elos.append(h_elo)
        away_elos.append(a_elo)

        exp_h = 1.0 / (1.0 + 10.0 ** ((a_elo - (h_elo + home_adv)) / 400.0))
        if row["FTR"] == "H":
            actual_h = 1.0
        elif row["FTR"] == "D":
            actual_h = 0.5
        else:
            actual_h = 0.0

        goal_diff = abs(row["FTHG"] - row["FTAG"])
        mult = np.log(goal_diff + 1.0) + 1.0 if goal_diff > 1 else 1.0
        shift = k_factor * mult * (actual_h - exp_h)

        elo_dict[h] = h_elo + shift
        elo_dict[a] = a_elo - shift

    df["home_elo"] = home_elos
    df["away_elo"] = away_elos
    df["elo_diff"] = df["home_elo"] - df["away_elo"]

    records = []
    for idx, row in df.iterrows():
        h_pts = 3 if row["FTR"] == "H" else (1 if row["FTR"] == "D" else 0)
        a_pts = 3 if row["FTR"] == "A" else (1 if row["FTR"] == "D" else 0)
        records.append({
            "match_idx": idx, "Date": row["Date"], "Team": row["HomeTeam"],
            "Opponent": row["AwayTeam"], "is_home": 1,
            "gf": safe_int(row["FTHG"]), "ga": safe_int(row["FTAG"]),
            "shots": safe_int(row["HS"]), "sot": safe_int(row["HST"]),
            "sot_against": safe_int(row["AST"]), "pts": h_pts
        })
        records.append({
            "match_idx": idx, "Date": row["Date"], "Team": row["AwayTeam"],
            "Opponent": row["HomeTeam"], "is_home": 0,
            "gf": safe_int(row["FTAG"]), "ga": safe_int(row["FTHG"]),
            "shots": safe_int(row["AS"]), "sot": safe_int(row["AST"]),
            "sot_against": safe_int(row["HST"]), "pts": a_pts
        })

    tdf = pd.DataFrame(records).sort_values(["Team", "Date", "match_idx"]).reset_index(drop=True)
    tdf["conv_rate"] = np.where(tdf["sot"] > 0, tdf["gf"] / tdf["sot"], 0.0)
    tdf["def_solidity"] = np.where(tdf["sot_against"] > 0, 1.0 - (tdf["ga"] / tdf["sot_against"]), 1.0)

    g = tdf.groupby("Team")
    tdf["gf_roll5"] = g["gf"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    tdf["ga_roll5"] = g["ga"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    tdf["sot_roll5"] = g["sot"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    tdf["conv_roll5"] = g["conv_rate"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    tdf["def_roll5"] = g["def_solidity"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    tdf["pts_roll5"] = g["pts"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    tdf["rest_days"] = g["Date"].diff().dt.days.fillna(7).clip(1, 14)

    home_stats = tdf[tdf["is_home"] == 1].set_index("match_idx")
    away_stats = tdf[tdf["is_home"] == 0].set_index("match_idx")

    for col, out_col in [
        ("gf_roll5", "home_goals_for_roll5"),
        ("ga_roll5", "home_goals_against_roll5"),
        ("sot_roll5", "home_sot_roll5"),
        ("conv_roll5", "home_conversion_roll5"),
        ("def_roll5", "home_defensive_solidity_roll5"),
        ("pts_roll5", "home_pts_roll5"),
        ("rest_days", "home_rest_days"),
    ]:
        df[out_col] = df.index.map(home_stats[col])

    for col, out_col in [
        ("gf_roll5", "away_goals_for_roll5"),
        ("ga_roll5", "away_goals_against_roll5"),
        ("sot_roll5", "away_sot_roll5"),
        ("conv_roll5", "away_conversion_roll5"),
        ("def_roll5", "away_defensive_solidity_roll5"),
        ("pts_roll5", "away_pts_roll5"),
        ("rest_days", "away_rest_days"),
    ]:
        df[out_col] = df.index.map(away_stats[col])

    df["rest_diff"] = df["home_rest_days"] - df["away_rest_days"]
    df = df.dropna().reset_index(drop=True)

    latest_profiles = {}
    for team, grp in tdf.groupby("Team"):
        last5 = grp.tail(5)
        recent_matches = []
        for _, m in last5.iloc[::-1].iterrows():
            res_tag = "W" if m["pts"] == 3 else ("D" if m["pts"] == 1 else "L")
            recent_matches.append({
                "date": m["Date"].strftime("%d %b %Y"),
                "opponent": m["Opponent"],
                "venue_type": "Home" if m["is_home"] == 1 else "Away",
                "score": f"{safe_int(m['gf'])} - {safe_int(m['ga'])}",
                "result": res_tag,
                "gf": safe_int(m["gf"]),
                "ga": safe_int(m["ga"]),
                "shots": safe_int(m["shots"]),
                "sot": safe_int(m["sot"]),
            })

        latest_profiles[team] = {
            "elo": round(float(elo_dict.get(team, base_elo)), 1),
            "goals_for_roll5": round(float(last5["gf"].mean()), 2),
            "goals_against_roll5": round(float(last5["ga"].mean()), 2),
            "shots_roll5": round(float(last5["shots"].mean()), 2),
            "sot_roll5": round(float(last5["sot"].mean()), 2),
            "conversion_roll5": round(float(last5["conv_rate"].mean()), 3),
            "defensive_solidity_roll5": round(float(last5["def_solidity"].mean()), 3),
            "pts_roll5": round(float(last5["pts"].mean()), 2),
            "recent_matches": recent_matches,
        }

    return df, latest_profiles

def generate_all_features(input_path="data/processed/all_leagues_cleaned.csv", output_path="data/processed/all_leagues_features.csv"):
    raw_df = pd.read_csv(input_path, parse_dates=["Date"])
    featured_frames = []
    league_profiles = {}

    for league_name, grp in raw_df.groupby("League"):
        feat_df, profiles = build_league_features(grp)
        featured_frames.append(feat_df)
        league_profiles[league_name] = profiles

    full_feat = pd.concat(featured_frames, ignore_index=True).sort_values("Date").reset_index(drop=True)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    full_feat.to_csv(output_path, index=False)
    print(f"Engineered {len(full_feat):,} feature rows across {len(league_profiles)} leagues.")
    return full_feat, league_profiles

if __name__ == "__main__":
    generate_all_features()