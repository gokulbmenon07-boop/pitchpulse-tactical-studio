import os
import pandas as pd

LEAGUES = {
    "Premier League (England)": "E0",
    "La Liga (Spain)": "SP1",
    "Bundesliga (Germany)": "D1",
    "Serie A (Italy)": "I1",
    "Ligue 1 (France)": "F1",
}

SEASONS = ["2122", "2223", "2324", "2425", "2526", "2627"]

REQUIRED_COLS = [
    "Date", "HomeTeam", "AwayTeam",
    "FTHG", "FTAG", "FTR",
    "HS", "AS", "HST", "AST"
]

def fetch_and_clean_all_leagues(output_path="data/processed/all_leagues_cleaned.csv"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    all_frames = []

    for league_name, code in LEAGUES.items():
        print(f"Fetching {league_name} ({code})...")
        for season in SEASONS:
            url = f"https://www.football-data.co.uk/mmz4281/{season}/{code}.csv"
            try:
                df = pd.read_csv(url, encoding="latin1")
                if not all(col in df.columns for col in REQUIRED_COLS):
                    continue
                df = df[REQUIRED_COLS].dropna(subset=["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]).copy()
                df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
                df = df.dropna(subset=["Date"])
                df["League"] = league_name
                df["Season"] = season
                all_frames.append(df)
            except Exception as e:
                print(f"  Skipped {code} {season}: {e}")

    full_df = pd.concat(all_frames, ignore_index=True)
    full_df = full_df.sort_values(["League", "Date"]).reset_index(drop=True)
    full_df.to_csv(output_path, index=False)
    print(f"\nSaved {len(full_df):,} total matches across {full_df['League'].nunique()} leagues to {output_path}")
    return full_df

if __name__ == "__main__":
    fetch_and_clean_all_leagues()