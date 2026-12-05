import json
import base64
import joblib
import requests
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
from src.simulator import simulate_match

st.set_page_config(
    page_title="PitchPulse | Tactical Match Intelligence Studio",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- PREMIUM BROADCAST & TACTICAL PITCH CSS ---
st.markdown("""
<style>
    .stApp {
        background: radial-gradient(circle at 15% 10%, #111c33 0%, #070b14 55%, #05080f 100%);
        color: #f1f5f9;
    }
    section[data-testid="stSidebar"] {
        background: rgba(10, 15, 28, 0.94);
        border-right: 1px solid rgba(255, 255, 255, 0.08);
    }
    .broadcast-hero {
        position: relative;
        border-radius: 18px;
        overflow: hidden;
        border: 1px solid rgba(255, 255, 255, 0.14);
        box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55);
        margin-bottom: 1.5rem;
        background-size: cover;
        background-position: center;
    }
    .broadcast-overlay {
        background: linear-gradient(135deg, rgba(8, 13, 24, 0.86) 0%, rgba(12, 20, 38, 0.80) 50%, rgba(8, 13, 24, 0.88) 100%);
        backdrop-filter: blur(10px);
        padding: 1.8rem 2.2rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1.5rem;
    }
    .team-box {
        text-align: center;
        flex: 1;
    }
    .team-badge {
        width: 96px;
        height: 96px;
        object-fit: contain;
        filter: drop-shadow(0 8px 18px rgba(0,0,0,0.65));
        margin-bottom: 0.5rem;
    }
    .league-logo-hero {
        width: 58px;
        height: 58px;
        object-fit: contain;
        background: rgba(255, 255, 255, 0.95);
        border-radius: 14px;
        padding: 6px;
        margin: 0 auto 0.45rem auto;
        box-shadow: 0 4px 14px rgba(0,0,0,0.45);
    }
    .team-title {
        font-size: 1.5rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #ffffff;
        margin: 0;
    }
    .elo-pill {
        display: inline-block;
        margin-top: 0.4rem;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 700;
        background: rgba(16, 185, 129, 0.16);
        color: #34d399;
        border: 1px solid rgba(52, 211, 153, 0.35);
    }
    .vs-center {
        text-align: center;
        padding: 0 1rem;
    }
    .league-tag {
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.14em;
        color: #cbd5e1;
        font-weight: 700;
    }
    .vs-badge {
        font-size: 2rem;
        font-weight: 900;
        background: linear-gradient(90deg, #34d399, #38bdf8);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0.15rem 0;
    }
    .glass-card {
        background: rgba(15, 23, 42, 0.65);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.09);
        border-radius: 14px;
        padding: 1.15rem;
        text-align: center;
        box-shadow: 0 10px 25px rgba(0, 0, 0, 0.3);
    }
    .ai-assistant-box {
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.92), rgba(30, 41, 59, 0.88));
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 16px;
        padding: 1.5rem;
        box-shadow: 0 10px 30px rgba(0,0,0,0.4);
        margin-bottom: 1.5rem;
    }
    .squad-window {
        background: linear-gradient(145deg, rgba(15, 23, 42, 0.86), rgba(10, 16, 30, 0.95));
        border: 1px solid rgba(255, 255, 255, 0.11);
        border-radius: 16px;
        padding: 1.1rem;
        box-shadow: 0 14px 32px rgba(0, 0, 0, 0.42);
    }
    .coach-banner {
        display: flex;
        align-items: center;
        gap: 0.85rem;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        padding: 0.65rem 0.9rem;
        margin-bottom: 0.85rem;
    }
    .coach-avatar {
        width: 56px;
        height: 56px;
        border-radius: 50%;
        object-fit: cover;
        object-position: top center;
        border: 2px solid #f59e0b;
        background: #1e293b;
        flex-shrink: 0;
    }
    .roster-scroll {
        max-height: 380px;
        overflow-y: auto;
        padding-right: 4px;
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 0.55rem;
    }
    .player-card {
        background: linear-gradient(160deg, rgba(30, 41, 59, 0.78), rgba(15, 23, 42, 0.92));
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 0.65rem 0.4rem;
        text-align: center;
        position: relative;
    }
    .jersey-pill {
        position: absolute;
        top: 6px;
        right: 7px;
        font-size: 0.65rem;
        font-weight: 800;
        color: #94a3b8;
        background: rgba(0,0,0,0.45);
        padding: 1px 5px;
        border-radius: 6px;
    }
    .player-img {
        width: 64px;
        height: 64px;
        object-fit: cover;
        object-position: top center;
        border-radius: 50%;
        border: 2px solid rgba(52, 211, 153, 0.55);
        background: #1e293b;
        margin: 0 auto 0.35rem auto;
        display: block;
    }
    .motm-card {
        display: flex;
        align-items: center;
        gap: 0.85rem;
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.88), rgba(22, 33, 56, 0.85));
        border: 1px solid rgba(255, 255, 255, 0.09);
        border-radius: 13px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.6rem;
    }
    .motm-avatar {
        width: 58px;
        height: 58px;
        border-radius: 50%;
        object-fit: cover;
        object-position: top center;
        border: 2px solid #fbbf24;
        background: #1e293b;
        flex-shrink: 0;
    }
    .res-badge {
        display: inline-block;
        padding: 2px 7px;
        border-radius: 6px;
        font-size: 0.7rem;
        font-weight: 800;
        margin-right: 6px;
    }
</style>
""", unsafe_allow_html=True)

LEAGUE_ESPN_CONFIG = {
    "Premier League (England)": {
        "slug": "eng.1",
        "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png"
    },
    "La Liga (Spain)": {
        "slug": "esp.1",
        "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/15.png"
    },
    "Bundesliga (Germany)": {
        "slug": "ger.1",
        "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/10.png"
    },
    "Serie A (Italy)": {
        "slug": "ita.1",
        "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/12.png"
    },
    "Ligue 1 (France)": {
        "slug": "fra.1",
        "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/9.png"
    },
}

TEAM_NAME_ALIASES = {
    "Man City": "Manchester City",
    "Man United": "Manchester United",
    "Nott'm Forest": "Nottingham Forest",
    "Wolves": "Wolverhampton Wanderers",
    "Spurs": "Tottenham Hotspur",
    "Newcastle": "Newcastle United",
    "West Ham": "West Ham United",
    "Brighton": "Brighton & Hove Albion",
    "Leicester": "Leicester City",
    "Leeds": "Leeds United",
    "Ath Madrid": "Atletico Madrid",
    "Ath Bilbao": "Athletic Club",
    "Betis": "Real Betis",
    "Sociedad": "Real Sociedad",
    "Vallecano": "Rayo Vallecano",
    "Espanol": "Espanyol",
    "Bayern Munich": "Bayern Munich",
    "Dortmund": "Borussia Dortmund",
    "Leverkusen": "Bayer Leverkusen",
    "RB Leipzig": "RB Leipzig",
    "M'gladbach": "Borussia Monchengladbach",
    "Ein Frankfurt": "Eintracht Frankfurt",
    "Inter": "Internazionale",
    "Milan": "AC Milan",
    "Paris SG": "Paris Saint-Germain",
    "St Etienne": "AS Saint-Etienne",
}

CURATED_SQUADS = {
    "Barcelona": {
        "coach": "Hansi Flick",
        "players": [
            ("Lamine Yamal", "Right Winger", "10"), ("Raphinha", "Left Winger", "11"),
            ("Robert Lewandowski", "Striker", "9"), ("Pedri", "Central Mid", "8"),
            ("Frenkie de Jong", "Midfielder", "21"), ("Fermín López", "Attacking Mid", "16"),
            ("Pau Cubarsí", "Center Back", "2"), ("Jules Koundé", "Right Back", "23"),
            ("Alejandro Balde", "Left Back", "3"), ("Ronald Araújo", "Center Back", "4"),
            ("Gavi", "Midfielder", "6"), ("Dani Olmo", "Attacking Mid", "20")
        ]
    },
    "Real Madrid": {
        "coach": "José Mourinho",
        "players": [
            ("Kylian Mbappé", "Striker", "9"), ("Vinícius Júnior", "Left Winger", "7"),
            ("Jude Bellingham", "Attacking Mid", "5"), ("Federico Valverde", "Midfielder", "8"),
            ("Rodrygo", "Right Winger", "11"), ("Aurélien Tchouaméni", "Defensive Mid", "14"),
            ("Eduardo Camavinga", "Midfielder", "6"), ("Arda Güler", "Attacking Mid", "15"),
            ("Antonio Rüdiger", "Center Back", "22"), ("Éder Militão", "Center Back", "3"),
            ("Thibaut Courtois", "Goalkeeper", "1"), ("Brahim Díaz", "Forward", "21")
        ]
    },
    "Ath Madrid": {
        "coach": "Diego Simeone",
        "players": [
            ("Antoine Griezmann", "Forward", "7"), ("Julián Alvarez", "Striker", "19"),
            ("Jan Oblak", "Goalkeeper", "13"), ("Rodrigo De Paul", "Midfielder", "5"),
            ("Koke", "Midfielder", "6"), ("Marcos Llorente", "Wingback", "14"),
            ("Alexander Sørloth", "Striker", "9"), ("José María Giménez", "Center Back", "2"),
            ("Robin Le Normand", "Center Back", "24"), ("Conor Gallagher", "Midfielder", "4")
        ]
    },
    "Arsenal": {
        "coach": "Mikel Arteta",
        "players": [
            ("Bukayo Saka", "Right Winger", "7"), ("Martin Ødegaard", "Attacking Mid", "8"),
            ("Declan Rice", "Midfielder", "41"), ("William Saliba", "Center Back", "2"),
            ("Gabriel Magalhães", "Center Back", "6"), ("Kai Havertz", "Forward", "29"),
            ("Gabriel Martinelli", "Left Winger", "11"), ("David Raya", "Goalkeeper", "22"),
            ("Jurriën Timber", "Fullback", "12"), ("Riccardo Calafiori", "Defender", "33")
        ]
    },
    "Man City": {
        "coach": "Pep Guardiola",
        "players": [
            ("Erling Haaland", "Striker", "9"), ("Phil Foden", "Attacking Mid", "47"),
            ("Rodri", "Defensive Mid", "16"), ("Kevin De Bruyne", "Midfielder", "17"),
            ("Rúben Dias", "Center Back", "3"), ("Joško Gvardiol", "Defender", "24"),
            ("Savinho", "Winger", "26"), ("Jérémy Doku", "Winger", "11"),
            ("Ederson", "Goalkeeper", "31"), ("Mateo Kovačić", "Midfielder", "8")
        ]
    },
    "Liverpool": {
        "coach": "Arne Slot",
        "players": [
            ("Mohamed Salah", "Right Winger", "11"), ("Virgil van Dijk", "Center Back", "4"),
            ("Alexis Mac Allister", "Midfielder", "10"), ("Ryan Gravenberch", "Midfielder", "38"),
            ("Dominik Szoboszlai", "Attacking Mid", "8"), ("Luis Díaz", "Left Winger", "7"),
            ("Cody Gakpo", "Forward", "18"), ("Alisson Becker", "Goalkeeper", "1"),
            ("Ibrahima Konaté", "Center Back", "5"), ("Andrew Robertson", "Left Back", "26")
        ]
    },
    "Man United": {
        "coach": "Mauricio Pochettino",
        "players": [
            ("Bruno Fernandes", "Attacking Mid", "8"), ("Amad Diallo", "Right Winger", "16"),
            ("Kobbie Mainoo", "Midfielder", "37"), ("Lisandro Martínez", "Center Back", "6"),
            ("Matthijs de Ligt", "Center Back", "4"), ("André Onana", "Goalkeeper", "24"),
            ("Alejandro Garnacho", "Left Winger", "17"), ("Rasmus Højlund", "Striker", "9"),
            ("Noussair Mazraoui", "Fullback", "3"), ("Leny Yoro", "Center Back", "15")
        ]
    },
    "Bayern Munich": {
        "coach": "Vincent Kompany",
        "players": [
            ("Harry Kane", "Striker", "9"), ("Jamal Musiala", "Attacking Mid", "42"),
            ("Joshua Kimmich", "Midfielder", "6"), ("Michael Olise", "Winger", "17"),
            ("Alphonso Davies", "Left Back", "19"), ("Dayot Upamecano", "Center Back", "2"),
            ("Kim Min-jae", "Center Back", "3"), ("Manuel Neuer", "Goalkeeper", "1")
        ]
    },
    "Inter": {
        "coach": "Simone Inzaghi",
        "players": [
            ("Lautaro Martínez", "Striker", "10"), ("Nicolò Barella", "Midfielder", "23"),
            ("Marcus Thuram", "Forward", "9"), ("Hakan Çalhanoğlu", "Defensive Mid", "20"),
            ("Alessandro Bastoni", "Center Back", "95"), ("Federico Dimarco", "Wingback", "32"),
            ("Yann Sommer", "Goalkeeper", "1"), ("Benjamin Pavard", "Defender", "28")
        ]
    },
    "Paris SG": {
        "coach": "Luis Enrique",
        "players": [
            ("Ousmane Dembélé", "Winger", "10"), ("Achraf Hakimi", "Right Back", "2"),
            ("Vitinha", "Midfielder", "17"), ("Bradley Barcola", "Left Winger", "29"),
            ("Warren Zaïre-Emery", "Midfielder", "33"), ("Marquinhos", "Center Back", "5"),
            ("Nuno Mendes", "Left Back", "25"), ("Gianluigi Donnarumma", "Goalkeeper", "1")
        ]
    },
}

FORMATIONS_11S = {
    "4-3-3 Attack": [(6, 50, "GK"), (18, 16, "LB"), (16, 38, "CB"), (16, 62, "CB"), (18, 84, "RB"),
                     (30, 50, "CDM"), (34, 28, "CM"), (34, 72, "CM"), (43, 18, "LW"), (45, 50, "ST"), (43, 82, "RW")],
    "4-2-3-1 Balanced": [(6, 50, "GK"), (18, 16, "LB"), (16, 38, "CB"), (16, 62, "CB"), (18, 84, "RB"),
                         (28, 36, "CDM"), (28, 64, "CDM"), (38, 20, "LAM"), (39, 50, "CAM"), (38, 80, "RAM"), (46, 50, "ST")],
    "3-5-2 Wingbacks": [(6, 50, "GK"), (16, 26, "LCB"), (15, 50, "CB"), (16, 74, "RCB"),
                        (29, 12, "LWB"), (28, 36, "CM"), (26, 50, "CDM"), (28, 64, "CM"), (29, 88, "RWB"),
                        (44, 36, "ST"), (44, 64, "ST")],
    "4-4-2 Classic": [(6, 50, "GK"), (18, 16, "LB"), (16, 38, "CB"), (16, 62, "CB"), (18, 84, "RB"),
                      (32, 16, "LM"), (31, 38, "CM"), (31, 62, "CM"), (32, 84, "RM"), (44, 36, "ST"), (44, 64, "ST")],
}

FORMATIONS_7S = {
    "2-3-1 Balanced (7s)": [(7, 50, "GK"), (19, 30, "LCB"), (19, 70, "RCB"),
                            (33, 18, "LM"), (31, 50, "CM"), (33, 82, "RM"), (45, 50, "ST")],
    "3-2-1 Diamond (7s)": [(7, 50, "GK"), (19, 20, "LB"), (17, 50, "CB"), (19, 80, "RB"),
                           (32, 34, "LCM"), (32, 66, "RCM"), (45, 50, "ST")],
    "2-2-2 Box (7s)": [(7, 50, "GK"), (19, 30, "LCB"), (19, 70, "RCB"),
                       (32, 32, "LCM"), (32, 68, "RCM"), (45, 32, "LS"), (45, 68, "RS")],
    "3-1-2 Attack (7s)": [(7, 50, "GK"), (19, 20, "LB"), (17, 50, "CB"), (19, 80, "RB"),
                          (31, 50, "CDM"), (44, 32, "LW"), (44, 68, "RW")],
}

DEFAULT_BADGE = "https://a.espncdn.com/i/teamlogos/soccer/500/default-team-logo-500.png"
DEFAULT_LEAGUE_LOGO = "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png"
DEFAULT_STADIUM = "https://images.unsplash.com/photo-1522778119026-d647f0596c20?auto=format&fit=crop&w=1400&q=80"

def svg_jersey_avatar(name: str, bg_hex: str = "#0f766e") -> str:
    parts = [p for p in name.replace("#", "").split() if p]
    initials = (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper() if parts else "XI"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 120 120">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{bg_hex}"/>'
        f'<stop offset="100%" stop-color="#0f172a"/>'
        f'</linearGradient></defs>'
        f'<rect width="120" height="120" rx="60" fill="url(#g)"/>'
        f'<text x="60" y="69" text-anchor="middle" fill="#ffffff" font-family="Arial,sans-serif" '
        f'font-size="40" font-weight="bold">{initials}</text>'
        f'</svg>'
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64}"

def uploaded_file_to_data_uri(uploaded_file) -> str:
    if uploaded_file is None:
        return ""
    raw = uploaded_file.getvalue()
    b64 = base64.b64encode(raw).decode("utf-8")
    mime = uploaded_file.type or "image/png"
    return f"data:{mime};base64,{b64}"

def match_espn_to_club(espn_name: str, clubs: list) -> str:
    if not espn_name:
        return ""
    en = espn_name.lower()
    for c in clubs:
        alias = TEAM_NAME_ALIASES.get(c, c).lower()
        if c.lower() == en or alias == en or c.lower() in en or en in alias:
            return c
    return ""

@st.cache_data(ttl=86400)
def batch_fetch_wiki_portraits_v2(names: tuple) -> dict:
    photo_map = {}
    clean_names = [n.strip() for n in names if n and "#" not in n]
    if not clean_names:
        return photo_map

    headers = {"User-Agent": "PitchPulseFootballDashboard/2.0 (contact: dev@pitchpulse.local)"}
    for i in range(0, len(clean_names), 20):
        chunk = clean_names[i:i + 20]
        titles_param = "|".join(chunk)
        try:
            url = (
                "https://en.wikipedia.org/w/api.php?action=query&prop=pageimages"
                f"&titles={requests.utils.quote(titles_param)}&pithumbsize=240&redirects=1&format=json"
            )
            res = requests.get(url, headers=headers, timeout=6).json()
            query = res.get("query") or {}

            norm_map = {n["to"]: n["from"] for n in (query.get("normalized") or [])}
            redir_map = {r["to"]: r["from"] for r in (query.get("redirects") or [])}

            pages = query.get("pages") or {}
            for page in pages.values():
                thumb = (page.get("thumbnail") or {}).get("source")
                title = page.get("title")
                if not thumb or not title:
                    continue
                if thumb.lower().endswith(".svg") or thumb.lower().endswith(".svg.png"):
                    continue

                curr = title
                visited = set()
                while curr not in visited:
                    visited.add(curr)
                    photo_map[curr.lower()] = thumb
                    if curr in redir_map:
                        curr = redir_map[curr]
                    elif curr in norm_map:
                        curr = norm_map[curr]
                    else:
                        break
        except Exception:
            pass

    return photo_map

@st.cache_resource
def load_bundle():
    return joblib.load("models/match_intelligence_bundle.joblib")

@st.cache_data(ttl=86400)
def fetch_espn_league_teams_v2(league_slug: str) -> dict:
    mapping = {}
    try:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_slug}/teams?limit=100"
        res = requests.get(url, timeout=6).json()
        sports = res.get("sports") or []
        leagues = sports[0].get("leagues") or [] if sports else []
        teams = leagues[0].get("teams") or [] if leagues else []
        for entry in teams:
            t = entry.get("team") or {}
            logos = t.get("logos") or []
            logo_href = logos[0].get("href") if logos else DEFAULT_BADGE
            venue = (t.get("venue") or {}).get("fullName") or "Matchday Arena"
            team_id = t.get("id")
            for key in [t.get("displayName"), t.get("shortDisplayName"), t.get("name"), t.get("location")]:
                if key:
                    mapping[key.lower()] = {
                        "id": team_id,
                        "badge": logo_href,
                        "stadium_name": venue
                    }
    except Exception:
        pass
    return mapping

@st.cache_data(ttl=300)
def fetch_live_espn_fixtures(league_slug: str) -> list:
    fixtures = []
    try:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_slug}/scoreboard"
        res = requests.get(url, timeout=6).json()
        events = res.get("events") or []
        for ev in events:
            status = ((ev.get("status") or {}).get("type") or {}).get("description") or "Scheduled"
            competitions = ev.get("competitions") or []
            if competitions:
                comps = competitions[0]
                competitors = comps.get("competitors") or []
                home_name, away_name = "Home", "Away"
                for comp in competitors:
                    tname = (comp.get("team") or {}).get("displayName") or ""
                    if comp.get("homeAway") == "home":
                        home_name = tname
                    else:
                        away_name = tname
                fixtures.append({
                    "display": f"{home_name} vs {away_name} ({status})",
                    "home": home_name,
                    "away": away_name,
                    "status": status
                })
    except Exception:
        pass
    return fixtures

@st.cache_data(ttl=86400)
def fetch_full_squad_and_media_v2(team_name: str, league_display_name: str):
    query_name = TEAM_NAME_ALIASES.get(team_name, team_name)
    slug = LEAGUE_ESPN_CONFIG.get(league_display_name, {}).get("slug", "eng.1")
    espn_teams = fetch_espn_league_teams_v2(slug)

    matched = espn_teams.get(query_name.lower()) or espn_teams.get(team_name.lower())
    if not matched:
        for k, v in espn_teams.items():
            if query_name.lower() in k or k in query_name.lower():
                matched = v
                break

    badge = matched["badge"] if matched else DEFAULT_BADGE
    stadium_name = matched["stadium_name"] if matched else "Matchday Arena"
    stadium_img = DEFAULT_STADIUM

    coach_name = f"{query_name} Head Coach"
    raw_roster = []
    seen_names = set()

    if team_name in CURATED_SQUADS:
        sq = CURATED_SQUADS[team_name]
        coach_name = sq["coach"]
        for p_name, p_pos, p_num in sq["players"]:
            seen_names.add(p_name.lower())
            raw_roster.append({
                "name": p_name,
                "pos": p_pos,
                "jersey": p_num,
                "espn_img": ""
            })

    if matched and matched.get("id"):
        try:
            r_url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{matched['id']}/roster"
            r_res = requests.get(r_url, timeout=6).json()
            raw_athletes = r_res.get("athletes") or []
            flat_athletes = []
            for item in raw_athletes:
                if "items" in item:
                    flat_athletes.extend(item["items"])
                else:
                    flat_athletes.append(item)

            for ath in flat_athletes:
                p_name = ath.get("displayName")
                if not p_name or p_name.lower() in seen_names:
                    continue
                seen_names.add(p_name.lower())
                espn_hs = (ath.get("headshot") or {}).get("href") or ""
                raw_roster.append({
                    "name": p_name,
                    "pos": (ath.get("position") or {}).get("displayName", "First Team"),
                    "jersey": str(ath.get("jersey") or "•"),
                    "espn_img": espn_hs
                })
        except Exception:
            pass

    default_positions = [
        ("Goalkeeper", "1"), ("Right Back", "2"), ("Center Back", "4"), ("Center Back", "5"),
        ("Left Back", "3"), ("Defensive Mid", "6"), ("Central Mid", "8"), ("Attacking Mid", "10"),
        ("Right Winger", "7"), ("Striker", "9"), ("Left Winger", "11")
    ]
    while len(raw_roster) < 11:
        idx = len(raw_roster)
        pos_label, num_label = default_positions[idx]
        raw_roster.append({
            "name": f"{team_name} #{num_label}",
            "pos": pos_label,
            "jersey": num_label,
            "espn_img": ""
        })

    names_to_lookup = [coach_name] + [r["name"] for r in raw_roster if not r["espn_img"]]
    wiki_photos = batch_fetch_wiki_portraits_v2(tuple(names_to_lookup))

    players = []
    for r in raw_roster:
        p_name = r["name"]
        final_img = (
            r["espn_img"]
            or wiki_photos.get(p_name.lower())
            or svg_jersey_avatar(p_name, "#0369a1")
        )
        players.append({
            "name": p_name,
            "pos": r["pos"],
            "jersey": r["jersey"],
            "img": final_img
        })

    coach_img = (
        wiki_photos.get(coach_name.lower())
        if team_name in CURATED_SQUADS
        else svg_jersey_avatar(coach_name, "#b45309")
    ) or svg_jersey_avatar(coach_name, "#b45309")

    return {
        "badge": badge,
        "stadium_img": stadium_img,
        "stadium_name": stadium_name,
        "coach": {
            "name": coach_name,
            "role": "Head Coach / Manager",
            "img": coach_img
        },
        "players": players
    }

def build_motm_history(team_name: str, stadium_name: str, prof: dict, players: list) -> list:
    recent = prof.get("recent_matches") or []
    forwards = [p for p in players if any(k in p["pos"].lower() for k in ["forward", "striker", "wing", "attack"])] or players
    mids = [p for p in players if "mid" in p["pos"].lower()] or players
    defs = [p for p in players if any(k in p["pos"].lower() for k in ["back", "def", "goal"])] or players

    motm_cards = []
    for idx, m in enumerate(recent[:5]):
        gf, ga, sot = m["gf"], m["ga"], m["sot"]
        if gf >= 2:
            chosen = forwards[idx % len(forwards)]
            highlight = f"{gf} Team Goals • {sot} Shots on Target — Clinical attacking display"
        elif ga == 0:
            chosen = defs[idx % len(defs)]
            highlight = f"Clean Sheet Secured ({m['score']}) — Dominant defensive organization"
        else:
            chosen = mids[idx % len(mids)]
            highlight = f"{sot} Shots on Target • Tempo & midfield control ({m['score']})"

        venue_label = f"{stadium_name} (Home)" if m["venue_type"] == "Home" else f"{m['opponent']} Arena (Away)"
        motm_cards.append({
            "date": m["date"],
            "opponent": m["opponent"],
            "venue": venue_label,
            "score": m["score"],
            "result": m["result"],
            "player_name": chosen["name"],
            "player_pos": chosen["pos"],
            "player_img": chosen["img"],
            "highlight": highlight
        })
    return motm_cards

bundle = load_bundle()
model = bundle["model"]
feature_cols = bundle["feature_cols"]
league_profiles = bundle["league_profiles"]
available_leagues = bundle["leagues"]

st.sidebar.markdown("## ⚽ PitchPulse Studio")
mode = st.sidebar.selectbox(
    "Competition / Mode",
    available_leagues + ["🛠️ Custom Team Builder (Tactical Pitch)"]
)

# --- LIVE FIXTURE SYNC FEATURE ---
synced_home, synced_away = "", ""
if mode != "🛠️ Custom Team Builder (Tactical Pitch)":
    league_slug_key = LEAGUE_ESPN_CONFIG.get(mode, {}).get("slug", "eng.1")
    live_fixtures = fetch_live_espn_fixtures(league_slug_key)
    if live_fixtures:
        with st.sidebar.expander("🌐 Live ESPN Match Sync", expanded=False):
            fix_labels = ["Manual Selection"] + [f["display"] for f in live_fixtures]
            selected_fix = st.selectbox("Select Active Fixture", fix_labels)
            if selected_fix != "Manual Selection":
                matched_fix = next((f for f in live_fixtures if f["display"] == selected_fix), None)
                if matched_fix:
                    st.info(f"Syncing live fixture: {matched_fix['home']} vs {matched_fix['away']}")
                    clubs_in_mode = sorted(league_profiles[mode].keys())
                    synced_home = match_espn_to_club(matched_fix["home"], clubs_in_mode)
                    synced_away = match_espn_to_club(matched_fix["away"], clubs_in_mode)

# --- MULTI-SCENE ANIMATED DIRECTOR TACTICAL PITCH ---
def render_draggable_tactical_pitch(
    home_name: str, home_form: str, home_color: str, home_players: list,
    away_name: str, away_form: str, away_color: str, away_players: list,
    formations_dict: dict, single_team_mode: bool = False, opp_label: str = ""
):
    tokens = []
    h_coords = formations_dict[home_form]

    for idx, p in enumerate(home_players):
        if idx < len(h_coords):
            base_x, base_y, default_role = h_coords[idx]
        else:
            base_x = 12 + ((idx - len(h_coords)) * 7) % 35
            base_y = 93
            default_role = p.get("pos", "SUB")

        x_pct = round(base_x * 1.9, 1) if single_team_mode else base_x
        y_pct = base_y
        role_txt = p.get("pos") or default_role
        short_name = p["name"].split()[-1] if p["name"].strip() else f"P{idx+1}"
        jersey_num = p.get("jersey") or str(idx + 1)

        tokens.append({
            "id": f"home_{idx}",
            "team": "HOME",
            "name": short_name,
            "full_name": p["name"],
            "role": role_txt[:6].upper(),
            "jersey": jersey_num,
            "color": home_color,
            "x": min(max(x_pct, 4), 96),
            "y": min(max(y_pct, 6), 94),
        })

    if not single_team_mode:
        a_coords = formations_dict[away_form]
        for idx, p in enumerate(away_players):
            if idx < len(a_coords):
                base_x, base_y, default_role = a_coords[idx]
            else:
                base_x = 12 + ((idx - len(a_coords)) * 7) % 35
                base_y = 93
                default_role = p.get("pos", "SUB")

            mirror_x = round(100 - base_x, 1)
            role_txt = p.get("pos") or default_role
            short_name = p["name"].split()[-1] if p["name"].strip() else f"P{idx+1}"
            jersey_num = p.get("jersey") or str(idx + 1)

            tokens.append({
                "id": f"away_{idx}",
                "team": "AWAY",
                "name": short_name,
                "full_name": p["name"],
                "role": role_txt[:6].upper(),
                "jersey": jersey_num,
                "color": away_color,
                "x": min(max(mirror_x, 4), 96),
                "y": min(max(base_y, 6), 94),
            })

    tokens_json = json.dumps(tokens)
    header_right = (
        f'<span style="color:#fbbf24;font-weight:700;">🎯 Full-Pitch Lineup ({len(home_players)} Players) vs {opp_label or away_name}</span>'
        if single_team_mode
        else f'<span style="color:{away_color};font-weight:700;">✈️ {away_name} ({away_form})</span>'
    )

    board_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      * {{ box-sizing: border-box; user-select: none; -webkit-user-select: none; }}
      body {{ margin: 0; padding: 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #f8fafc; }}
      .top-bar {{
        display: flex; justify-content: space-between; align-items: center;
        margin-bottom: 6px; padding: 0 4px; font-size: 13px;
      }}
      .mode-switch-pill {{
        display: inline-flex; background: rgba(15, 23, 42, 0.95);
        border: 1px solid rgba(255,255,255,0.18); border-radius: 999px; padding: 3px; gap: 4px;
      }}
      .mode-btn {{
        border: none; border-radius: 999px; padding: 4px 12px; font-size: 11.5px; font-weight: 800;
        cursor: pointer; background: transparent; color: #94a3b8; transition: all 0.15s;
      }}
      .mode-btn.active-setup {{
        background: linear-gradient(135deg, #10b981, #0284c7); color: #ffffff;
      }}
      .mode-btn.active-anim {{
        background: linear-gradient(135deg, #f59e0b, #ef4444); color: #ffffff;
        box-shadow: 0 0 14px rgba(245, 158, 11, 0.5);
      }}
      .scene-director-bar {{
        display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: space-between;
        background: rgba(15, 23, 42, 0.94); border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 10px; padding: 5px 10px; margin-bottom: 6px; font-size: 12px;
      }}
      .scene-tabs {{ display: flex; gap: 4px; align-items: center; }}
      .scene-tab {{
        background: rgba(30, 41, 59, 0.9); color: #94a3b8; border: 1px solid rgba(255,255,255,0.14);
        border-radius: 7px; padding: 3px 10px; font-weight: 700; cursor: pointer; font-size: 11px;
      }}
      .scene-tab.active-scene {{
        background: linear-gradient(135deg, #38bdf8, #2563eb); color: #fff; border-color: #38bdf8;
        box-shadow: 0 0 10px rgba(56, 189, 248, 0.4);
      }}
      .studio-toolbar {{
        display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: space-between;
        background: rgba(15, 23, 42, 0.92); border: 1px solid rgba(255,255,255,0.14);
        border-radius: 12px; padding: 6px 10px; margin-bottom: 6px;
      }}
      .tool-group {{ display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }}
      .t-btn {{
        background: rgba(30, 41, 59, 0.92); color: #e2e8f0; border: 1px solid rgba(255,255,255,0.16);
        border-radius: 8px; padding: 4px 8px; font-size: 11px; font-weight: 700; cursor: pointer;
        transition: all 0.12s;
      }}
      .t-btn:hover {{ background: #334155; }}
      .t-btn.active {{
        background: linear-gradient(135deg, #10b981, #0284c7); color: #ffffff;
        border-color: #38bdf8; box-shadow: 0 0 12px rgba(56, 189, 248, 0.45);
      }}
      .swatch {{
        width: 17px; height: 17px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.4);
        cursor: pointer; transition: transform 0.1s;
      }}
      .swatch.sel {{ transform: scale(1.22); border-color: #ffffff; box-shadow: 0 0 8px #fff; }}
      .anim-deck {{
        display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between;
        background: linear-gradient(90deg, rgba(15, 23, 42, 0.96), rgba(30, 41, 59, 0.94));
        border: 1px solid rgba(251, 191, 36, 0.45);
        border-radius: 10px; padding: 6px 12px; margin-bottom: 6px; font-size: 12px;
      }}
      .anim-deck.hidden {{ display: none; }}
      .pitch {{
        position: relative; width: 100%; height: 430px; border-radius: 16px;
        border: 3px solid rgba(255, 255, 255, 0.9);
        background: repeating-linear-gradient(90deg, #15803d 0px, #15803d 48px, #166534 48px, #166534 96px);
        box-shadow: inset 0 0 40px rgba(0,0,0,0.45);
        overflow: hidden;
      }}
      .pitch.anim-cursor {{ cursor: none; }}
      .midline {{ position: absolute; left: 50%; top: 0; bottom: 0; width: 2px; background: rgba(255,255,255,0.78); pointer-events: none; }}
      .circle {{ position: absolute; left: 50%; top: 50%; width: 112px; height: 112px; transform: translate(-50%, -50%); border: 2px solid rgba(255,255,255,0.78); border-radius: 50%; pointer-events: none; }}
      .box-l {{ position: absolute; left: 0; top: 22%; width: 15%; height: 56%; border: 2px solid rgba(255,255,255,0.78); border-left: none; pointer-events: none; }}
      .box-r {{ position: absolute; right: 0; top: 22%; width: 15%; height: 56%; border: 2px solid rgba(255,255,255,0.78); border-right: none; pointer-events: none; }}

      #trailCanvas {{ position: absolute; inset: 0; width: 100%; height: 100%; z-index: 4; pointer-events: none; }}
      #telestrator {{ position: absolute; inset: 0; width: 100%; height: 100%; z-index: 6; pointer-events: none; }}
      #telestrator.interactive {{ pointer-events: auto; cursor: crosshair; }}

      #tacticalCursor {{
        position: absolute; width: 28px; height: 28px; border-radius: 50%;
        border: 2px solid #facc15; background: rgba(250, 204, 21, 0.18);
        box-shadow: 0 0 18px rgba(250, 204, 21, 0.95), inset 0 0 6px #fff;
        transform: translate(-50%, -50%); pointer-events: none; z-index: 99;
        display: none;
      }}
      #tacticalCursor::after {{
        content: ""; position: absolute; top: 50%; left: 50%; width: 6px; height: 6px;
        background: #ffffff; border-radius: 50%; transform: translate(-50%, -50%);
      }}

      .token {{
        position: absolute; transform: translate(-50%, -50%);
        text-align: center; cursor: grab; z-index: 15;
      }}
      .token:active {{ cursor: grabbing; transform: translate(-50%, -50%) scale(1.14); z-index: 50; }}
      .dot {{
        width: 34px; height: 34px; border-radius: 50%; margin: 0 auto;
        display: flex; align-items: center; justify-content: center;
        font-weight: 800; font-size: 11.5px; color: #fff;
        border: 2.5px solid #ffffff; box-shadow: 0 5px 12px rgba(0,0,0,0.6);
      }}
      .tag-name {{
        margin-top: 2px; font-size: 10.5px; font-weight: 800; color: #ffffff;
        background: rgba(15, 23, 42, 0.86); padding: 1px 5px; border-radius: 5px;
        white-space: nowrap; border: 1px solid rgba(255,255,255,0.16);
      }}
      .tag-role {{
        font-size: 8.5px; font-weight: 700; color: #cbd5e1;
        background: rgba(0, 0, 0, 0.58); padding: 0px 4px; border-radius: 4px;
        display: inline-block; margin-top: 1px;
      }}
      .ball-token {{
        position: absolute; transform: translate(-50%, -50%);
        width: 28px; height: 28px; border-radius: 50%;
        background: radial-gradient(circle at 35% 35%, #ffffff 0%, #e2e8f0 65%, #94a3b8 100%);
        border: 2px solid #0f172a;
        box-shadow: 0 6px 14px rgba(0,0,0,0.8), 0 0 16px rgba(250, 204, 21, 0.95);
        display: none; align-items: center; justify-content: center;
        font-size: 16px; cursor: grab; z-index: 35;
      }}
      .ball-token.visible {{ display: flex; }}
      .ball-token:active {{ cursor: grabbing; transform: translate(-50%, -50%) scale(1.22); }}

      .status-bar {{
        margin-top: 5px; font-size: 11.5px; color: #94a3b8;
        display: flex; justify-content: space-between; padding: 0 4px;
      }}
      .kf-badge {{
        background: rgba(251, 191, 36, 0.18); color: #fbbf24;
        border: 1px solid rgba(251, 191, 36, 0.45);
        padding: 2px 7px; border-radius: 6px; font-weight: 800;
      }}
    </style>
    </head>
    <body>
      <div class="top-bar">
        <span style="color:{home_color};font-weight:800;">🏠 {home_name} ({home_form})</span>
        <div class="mode-switch-pill">
          <button class="mode-btn active-setup" id="btnSetupMode" onclick="setBoardMode('setup')">🛠️ Setup Board</button>
          <button class="mode-btn" id="btnAnimMode" onclick="setBoardMode('animate')">🎬 Animate & Discuss</button>
        </div>
        {header_right}
      </div>

      <div class="scene-director-bar hidden" id="sceneDirectorBar">
        <div class="tool-group">
          <span style="color:#38bdf8;font-weight:800;">🎬 Tactical Scenes:</span>
          <div class="scene-tabs" id="sceneTabsContainer"></div>
          <button class="t-btn" onclick="addNewScene()">➕ Add Scene</button>
        </div>
        <div class="tool-group">
          <label style="display:flex;align-items:center;gap:4px;cursor:pointer;font-weight:700;color:#34d399;">
            <input type="checkbox" id="masterSeqCheck" /> 🎞️ Play Full Sequence
          </label>
        </div>
      </div>

      <div class="studio-toolbar">
        <div class="tool-group">
          <button class="t-btn active" id="tool_cursor" onclick="selectTool('cursor')">👆 Move / Pointer</button>
          <button class="t-btn" id="tool_pass" onclick="selectTool('pass')">➡️ Pass</button>
          <button class="t-btn" id="tool_run" onclick="selectTool('run')">⇢ Run</button>
          <button class="t-btn" id="tool_dribble" onclick="selectTool('dribble')">〰️ Dribble</button>
          <button class="t-btn" id="tool_line" onclick="selectTool('line')">📏 Line</button>
          <button class="t-btn" id="tool_zone" onclick="selectTool('zone')">⭕ Zone</button>
          <button class="t-btn" id="tool_triangle" onclick="selectTool('triangle')">📐 Triangle</button>
          <button class="t-btn" id="tool_spotlight" onclick="selectTool('spotlight')">🔦 Spotlight</button>
          <button class="t-btn" id="tool_pen" onclick="selectTool('pen')">✏️ Ink</button>
        </div>
        <div class="tool-group">
          <div class="swatch sel" style="background:#facc15;" onclick="setColor('#facc15', this)" title="Yellow"></div>
          <div class="swatch" style="background:#38bdf8;" onclick="setColor('#38bdf8', this)" title="Cyan"></div>
          <div class="swatch" style="background:#ffffff;" onclick="setColor('#ffffff', this)" title="White"></div>
          <div class="swatch" style="background:#f87171;" onclick="setColor('#f87171', this)" title="Red"></div>
          <button class="t-btn" onclick="undoDrawing()">↩️ Undo</button>
          <button class="t-btn" onclick="clearDrawings()">🧹 Clear Ink</button>
        </div>
      </div>

      <div class="anim-deck hidden" id="animDeck">
        <div class="tool-group">
          <span class="kf-badge" id="kfCount">🎞️ Steps: 1</span>
          <button class="t-btn" onclick="captureKeyframe()">📌 Capture Step</button>
          <button class="t-btn" id="playBtn" onclick="togglePlay()">▶️ Play Scene</button>
          <button class="t-btn" onclick="stopAndResetAnim()">⏹️ Reset</button>
          <label style="display:flex;align-items:center;gap:4px;cursor:pointer;font-weight:700;color:#34d399;">
            <input type="checkbox" id="loopCheck" checked /> 🔁 Loop Scene
          </label>
          <label style="display:flex;align-items:center;gap:4px;cursor:pointer;font-weight:700;color:#38bdf8;">
            <input type="checkbox" id="trailCheck" checked /> ✨ Trails
          </label>
        </div>
        <div class="tool-group">
          <span style="color:#cbd5e1;font-weight:700;">Speed:</span>
          <input type="range" id="speedSlider" min="0.5" max="2.5" step="0.25" value="1.0" style="width:75px;" />
          <span id="speedVal" style="color:#fbbf24;font-weight:800;">1.0x</span>
          <button class="t-btn" onclick="clearKeyframes()">🗑️ Reset Steps</button>
        </div>
      </div>

      <div class="pitch" id="pitch">
        <div class="midline"></div>
        <div class="circle"></div>
        <div class="box-l"></div>
        <div class="box-r"></div>
        <canvas id="trailCanvas"></canvas>
        <canvas id="telestrator"></canvas>
        <div id="tacticalCursor"></div>
      </div>

      <div class="status-bar">
        <span id="coordInfo">🛠️ Setup Mode: Multi-scene director ready. Switch to 🎬 Animate & Discuss to direct plays!</span>
        <span id="toolStatus">Active Tool: Move / Pointer</span>
      </div>

      <script>
        const initialTokens = {tokens_json};
        const pitch = document.getElementById("pitch");
        const trailCanvas = document.getElementById("trailCanvas");
        const trailCtx = trailCanvas.getContext("2d");
        const canvas = document.getElementById("telestrator");
        const ctx = canvas.getContext("2d");
        const tacticalCursor = document.getElementById("tacticalCursor");
        const coordInfo = document.getElementById("coordInfo");
        const toolStatus = document.getElementById("toolStatus");

        let boardMode = "setup";
        let currentTool = "cursor";
        let strokeColor = "#facc15";
        let isDrawing = false;
        let activeShape = null;
        let polyPoints = [];

        let scenes = [
          {{
            id: 1,
            name: "Scene 1: Build-up",
            keyframes: [{{
              players: JSON.parse(JSON.stringify(initialTokens)),
              ball: {{ x: 50, y: 50, spin: 0 }}
            }}],
            drawings: []
          }}
        ];
        let activeSceneIdx = 0;

        let isPlaying = false;
        let animRequestId = null;
        let animProgress = 0;
        let lastTimestamp = null;
        let motionHistory = [];

        function getCurrentScene() {{ return scenes[activeSceneIdx]; }}

        function resizeCanvases() {{
          const rect = pitch.getBoundingClientRect();
          canvas.width = rect.width;
          canvas.height = rect.height;
          trailCanvas.width = rect.width;
          trailCanvas.height = rect.height;
          redrawCanvas();
        }}
        window.addEventListener("resize", resizeCanvases);

        function setBoardMode(mode) {{
          boardMode = mode;
          const btnSetup = document.getElementById("btnSetupMode");
          const btnAnim = document.getElementById("btnAnimMode");
          const deck = document.getElementById("animDeck");
          const sceneBar = document.getElementById("sceneDirectorBar");
          const ballEl = document.querySelector(".ball-token");

          if (mode === "animate") {{
            btnSetup.className = "mode-btn";
            btnAnim.className = "mode-btn active-anim";
            deck.classList.remove("hidden");
            sceneBar.classList.remove("hidden");
            pitch.classList.add("anim-cursor");
            if (ballEl) ballEl.classList.add("visible");
            renderSceneTabs();
            loadActiveSceneState();
            coordInfo.textContent = "🎬 Animate Mode: Move players, capture steps, and press Play Scene!";
          }} else {{
            if (isPlaying) togglePlay();
            btnSetup.className = "mode-btn active-setup";
            btnAnim.className = "mode-btn";
            deck.classList.add("hidden");
            sceneBar.classList.add("hidden");
            pitch.classList.remove("anim-cursor");
            tacticalCursor.style.display = "none";
            if (ballEl) ballEl.classList.remove("visible");
            trailCtx.clearRect(0, 0, trailCanvas.width, trailCanvas.height);
            coordInfo.textContent = "🛠️ Setup Mode: Adjust your starting shape or formations.";
          }}
        }}

        function renderSceneTabs() {{
          const container = document.getElementById("sceneTabsContainer");
          container.innerHTML = "";
          scenes.forEach((sc, idx) => {{
            const btn = document.createElement("button");
            btn.className = "scene-tab" + (idx === activeSceneIdx ? " active-scene" : "");
            btn.textContent = sc.name;
            btn.onclick = () => switchScene(idx);
            container.appendChild(btn);
          }});
        }}

        function addNewScene() {{
          if (isPlaying) togglePlay();
          const newIdx = scenes.length + 1;
          const lastScene = scenes[scenes.length - 1];
          const clonedState = JSON.parse(JSON.stringify(lastScene.keyframes[lastScene.keyframes.length - 1]));
          scenes.push({{
            id: newIdx,
            name: `Scene ${{newIdx}}: Attack`,
            keyframes: [clonedState],
            drawings: []
          }});
          switchScene(scenes.length - 1);
        }}

        function switchScene(idx) {{
          if (isPlaying) togglePlay();
          activeSceneIdx = idx;
          renderSceneTabs();
          loadActiveSceneState();
          redrawCanvas();
          updateKfBadge();
          coordInfo.textContent = `Switched to 🎬 ${{scenes[idx].name}}`;
        }}

        function loadActiveSceneState() {{
          const sc = getCurrentScene();
          renderEntities(sc.keyframes[0]);
        }}

        pitch.addEventListener("pointermove", (e) => {{
          if (boardMode !== "animate") return;
          const rect = pitch.getBoundingClientRect();
          const x = e.clientX - rect.left;
          const y = e.clientY - rect.top;
          tacticalCursor.style.display = "block";
          tacticalCursor.style.left = x + "px";
          tacticalCursor.style.top = y + "px";
        }});
        pitch.addEventListener("pointerleave", () => {{ tacticalCursor.style.display = "none"; }});

        function selectTool(tool) {{
          currentTool = tool;
          polyPoints = [];
          document.querySelectorAll(".studio-toolbar .t-btn").forEach(b => b.classList.remove("active"));
          const activeBtn = document.getElementById("tool_" + tool);
          if (activeBtn) activeBtn.classList.add("active");

          if (tool === "cursor") {{
            canvas.classList.remove("interactive");
            toolStatus.textContent = "Active Tool: Move / Pointer";
          }} else {{
            canvas.classList.add("interactive");
            toolStatus.textContent = "Drawing: " + tool;
          }}
        }}

        function setColor(hex, el) {{
          strokeColor = hex;
          document.querySelectorAll(".swatch").forEach(s => s.classList.remove("sel"));
          el.classList.add("sel");
        }}

        canvas.addEventListener("pointerdown", (e) => {{
          if (currentTool === "cursor") return;
          const rect = canvas.getBoundingClientRect();
          const x = e.clientX - rect.left;
          const y = e.clientY - rect.top;

          if (currentTool === "triangle") {{
            polyPoints.push({{ x, y }});
            if (polyPoints.length >= 3) {{
              getCurrentScene().drawings.push({{ type: "triangle", color: strokeColor, points: [...polyPoints] }});
              polyPoints = [];
            }}
            redrawCanvas();
            if (polyPoints.length > 0) {{
              drawShape({{ type: "triangle", color: strokeColor, points: polyPoints }});
            }}
            return;
          }}

          isDrawing = true;
          activeShape = {{ type: currentTool, color: strokeColor, points: [{{ x, y }}], endX: x, endY: y }};
        }});

        canvas.addEventListener("pointermove", (e) => {{
          if (!isDrawing || !activeShape) return;
          const rect = canvas.getBoundingClientRect();
          const x = e.clientX - rect.left;
          const y = e.clientY - rect.top;
          if (activeShape.type === "pen") activeShape.points.push({{ x, y }});
          else {{ activeShape.endX = x; activeShape.endY = y; }}
          redrawCanvas();
          drawShape(activeShape);
        }});

        canvas.addEventListener("pointerup", () => {{
          if (!isDrawing || !activeShape) return;
          isDrawing = false;
          getCurrentScene().drawings.push(activeShape);
          activeShape = null;
          redrawCanvas();
        }});

        function drawArrowHead(fromX, fromY, toX, toY, color) {{
          const headlen = 13;
          const angle = Math.atan2(toY - fromY, toX - fromX);
          ctx.fillStyle = color;
          ctx.beginPath();
          ctx.moveTo(toX, toY);
          ctx.lineTo(toX - headlen * Math.cos(angle - Math.PI / 6), toY - headlen * Math.sin(angle - Math.PI / 6));
          ctx.lineTo(toX - headlen * Math.cos(angle + Math.PI / 6), toY - headlen * Math.sin(angle + Math.PI / 6));
          ctx.closePath();
          ctx.fill();
        }}

        function drawShape(s) {{
          ctx.save();
          ctx.strokeStyle = s.color;
          ctx.fillStyle = s.color;
          ctx.lineWidth = 3.2;
          ctx.lineCap = "round";
          ctx.lineJoin = "round";
          ctx.shadowColor = s.color;
          ctx.shadowBlur = 8;
          const start = s.points[0];

          if (s.type === "pass" || s.type === "run" || s.type === "dribble") {{
            if (s.type === "run") ctx.setLineDash([8, 6]);
            if (s.type === "dribble") ctx.setLineDash([3, 5]);
            ctx.beginPath();
            ctx.moveTo(start.x, start.y);
            ctx.lineTo(s.endX, s.endY);
            ctx.stroke();
            ctx.setLineDash([]);
            drawArrowHead(start.x, start.y, s.endX, s.endY, s.color);
          }} else if (s.type === "line") {{
            ctx.setLineDash([10, 6]);
            ctx.beginPath();
            ctx.moveTo(start.x, start.y);
            ctx.lineTo(s.endX, s.endY);
            ctx.stroke();
            ctx.setLineDash([]);
          }} else if (s.type === "zone" || s.type === "spotlight") {{
            const r = Math.max(22, Math.hypot(s.endX - start.x, s.endY - start.y));
            ctx.beginPath();
            ctx.arc(start.x, start.y, r, 0, Math.PI * 2);
            ctx.globalAlpha = 0.22;
            ctx.fill();
            ctx.globalAlpha = 0.95;
            ctx.stroke();
          }} else if (s.type === "triangle") {{
            ctx.beginPath();
            s.points.forEach((pt, idx) => {{ if (idx === 0) ctx.moveTo(pt.x, pt.y); else ctx.lineTo(pt.x, pt.y); }});
            if (s.points.length >= 3) {{
              ctx.closePath();
              ctx.globalAlpha = 0.22;
              ctx.fill();
              ctx.globalAlpha = 0.95;
            }}
            ctx.stroke();
          }} else if (s.type === "pen") {{
            ctx.beginPath();
            s.points.forEach((pt, idx) => {{ if (idx === 0) ctx.moveTo(pt.x, pt.y); else ctx.lineTo(pt.x, pt.y); }});
            ctx.stroke();
          }}
          ctx.restore();
        }}

        function redrawCanvas() {{
          ctx.clearRect(0, 0, canvas.width, canvas.height);
          const sc = getCurrentScene();
          if (sc && sc.drawings) sc.drawings.forEach(drawShape);
        }}

        function undoDrawing() {{
          const sc = getCurrentScene();
          if (sc && sc.drawings) {{ sc.drawings.pop(); redrawCanvas(); }}
        }}

        function clearDrawings() {{
          const sc = getCurrentScene();
          if (sc) {{ sc.drawings = []; redrawCanvas(); }}
        }}

        function renderEntities(stateObj) {{
          document.querySelectorAll(".token, .ball-token").forEach(el => el.remove());
          stateObj.players.forEach((t, idx) => {{
            const el = document.createElement("div");
            el.className = "token";
            el.style.left = t.x + "%";
            el.style.top = t.y + "%";
            el.dataset.idx = idx;
            el.dataset.kind = "player";
            el.innerHTML = `<div class="dot" style="background:${{t.color}}">${{t.jersey}}</div><div class="tag-name">${{t.name}}</div><div class="tag-role">${{t.role}}</div>`;
            el.addEventListener("pointerdown", startDragEntity);
            pitch.appendChild(el);
          }});

          const ballEl = document.createElement("div");
          ballEl.className = "ball-token" + (boardMode === "animate" ? " visible" : "");
          ballEl.style.left = stateObj.ball.x + "%";
          ballEl.style.top = stateObj.ball.y + "%";
          ballEl.dataset.kind = "ball";
          ballEl.textContent = "⚽";
          ballEl.addEventListener("pointerdown", startDragEntity);
          pitch.appendChild(ballEl);
        }}

        let draggedEl = null;
        function startDragEntity(e) {{
          if (currentTool !== "cursor" || isPlaying) return;
          draggedEl = e.currentTarget;
          draggedEl.setPointerCapture(e.pointerId);
          draggedEl.addEventListener("pointermove", onDragEntity);
          draggedEl.addEventListener("pointerup", endDragEntity);
        }}

        function onDragEntity(e) {{
          if (!draggedEl) return;
          const rect = pitch.getBoundingClientRect();
          let xPct = Math.max(3, Math.min(97, ((e.clientX - rect.left) / rect.width) * 100));
          let yPct = Math.max(5, Math.min(95, ((e.clientY - rect.top) / rect.height) * 100));
          draggedEl.style.left = xPct.toFixed(1) + "%";
          draggedEl.style.top = yPct.toFixed(1) + "%";

          const sc = getCurrentScene();
          const activeKf = sc.keyframes[sc.keyframes.length - 1];
          if (draggedEl.dataset.kind === "ball") {{
            activeKf.ball.x = parseFloat(xPct.toFixed(1));
            activeKf.ball.y = parseFloat(yPct.toFixed(1));
          }} else {{
            const i = parseInt(draggedEl.dataset.idx);
            activeKf.players[i].x = parseFloat(xPct.toFixed(1));
            activeKf.players[i].y = parseFloat(yPct.toFixed(1));
          }}
        }}

        function endDragEntity(e) {{
          if (!draggedEl) return;
          draggedEl.releasePointerCapture(e.pointerId);
          draggedEl.removeEventListener("pointermove", onDragEntity);
          draggedEl.removeEventListener("pointerup", endDragEntity);
          draggedEl = null;
        }}

        const speedSlider = document.getElementById("speedSlider");
        const speedVal = document.getElementById("speedVal");
        speedSlider.addEventListener("input", () => {{ speedVal.textContent = parseFloat(speedSlider.value).toFixed(2).replace(".00", ".0") + "x"; }});

        function updateKfBadge() {{
          const sc = getCurrentScene();
          document.getElementById("kfCount").textContent = `🎞️ Steps: ${{sc.keyframes.length}}`;
        }}

        function captureKeyframe() {{
          if (isPlaying) togglePlay();
          const sc = getCurrentScene();
          
          const livePlayers = [];
          document.querySelectorAll(".token").forEach(el => {{
            const idx = parseInt(el.dataset.idx);
            const parentRect = pitch.getBoundingClientRect();
            const elRect = el.getBoundingClientRect();
            const x = parseFloat((((elRect.left + elRect.width/2) - parentRect.left) / parentRect.width * 100).toFixed(1));
            const y = parseFloat((((elRect.top + elRect.height/2) - parentRect.top) / parentRect.height * 100).toFixed(1));
            
            const orig = sc.keyframes[sc.keyframes.length - 1].players[idx];
            livePlayers.push({{
              ...orig,
              x: x,
              y: y
            }});
          }});

          const liveBallEl = document.querySelector(".ball-token");
          let ballX = 50, ballY = 50;
          if (liveBallEl) {{
            const parentRect = pitch.getBoundingClientRect();
            const bRect = liveBallEl.getBoundingClientRect();
            ballX = parseFloat((((bRect.left + bRect.width/2) - parentRect.left) / parentRect.width * 100).toFixed(1));
            ballY = parseFloat((((bRect.top + bRect.height/2) - parentRect.top) / parentRect.height * 100).toFixed(1));
          }}

          sc.keyframes.push({{
            players: livePlayers,
            ball: {{ x: ballX, y: ballY, spin: 0 }}
          }});
          updateKfBadge();
          coordInfo.textContent = `✅ Captured Step #${{sc.keyframes.length}} with active token positions!`;
        }}

        function clearKeyframes() {{
          if (isPlaying) togglePlay();
          const sc = getCurrentScene();
          sc.keyframes = [{{ players: JSON.parse(JSON.stringify(initialTokens)), ball: {{ x: 50, y: 50, spin: 0 }} }}];
          motionHistory = [];
          trailCtx.clearRect(0, 0, trailCanvas.width, trailCanvas.height);
          loadActiveSceneState();
          updateKfBadge();
        }}

        function togglePlay() {{
          const sc = getCurrentScene();
          if (sc.keyframes.length < 2) {{
            captureKeyframe();
          }}
          isPlaying = !isPlaying;
          const playBtn = document.getElementById("playBtn");
          if (isPlaying) {{
            playBtn.textContent = "⏸️ Pause";
            lastTimestamp = null;
            motionHistory = [];
            animRequestId = requestAnimationFrame(stepAnimation);
          }} else {{
            playBtn.textContent = "▶️ Play Scene";
            if (animRequestId) cancelAnimationFrame(animRequestId);
          }}
        }}

        function stopAndResetAnim() {{
          if (isPlaying) togglePlay();
          animProgress = 0;
          motionHistory = [];
          trailCtx.clearRect(0, 0, trailCanvas.width, trailCanvas.height);
          loadActiveSceneState();
        }}

        function stepAnimation(timestamp) {{
          if (!isPlaying) return;
          if (!lastTimestamp) lastTimestamp = timestamp;
          const dt = (timestamp - lastTimestamp) / 1000;
          lastTimestamp = timestamp;

          animProgress += dt * parseFloat(speedSlider.value) * 0.75;
          const sc = getCurrentScene();
          const maxSeg = sc.keyframes.length - 1;
          const loopEnabled = document.getElementById("loopCheck").checked;
          const playFullSeq = document.getElementById("masterSeqCheck").checked;

          if (animProgress >= maxSeg) {{
            if (playFullSeq && activeSceneIdx < scenes.length - 1) {{
              activeSceneIdx++;
              renderSceneTabs();
              redrawCanvas();
              updateKfBadge();
              animProgress = 0;
              motionHistory = [];
            }} else if (loopEnabled) {{
              animProgress = animProgress % maxSeg;
              motionHistory = [];
            }} else {{
              animProgress = maxSeg;
              isPlaying = false;
              document.getElementById("playBtn").textContent = "▶️ Play Scene";
            }}
          }}

          const activeSc = getCurrentScene();
          const safeProgress = Math.min(animProgress, activeSc.keyframes.length - 1);
          const segIdx = Math.min(Math.floor(safeProgress), activeSc.keyframes.length - 2);
          const localT = safeProgress - segIdx;
          const easeT = localT < 0.5 ? 2 * localT * localT : 1 - Math.pow(-2 * localT + 2, 2) / 2;

          const kA = activeSc.keyframes[segIdx];
          const kB = activeSc.keyframes[segIdx + 1] || kA;

          const interpPlayers = kA.players.map((pA, i) => {{
            const pB = kB.players[i] || pA;
            return {{ ...pA, x: pA.x + (pB.x - pA.x) * easeT, y: pA.y + (pB.y - pA.y) * easeT }};
          }});

          const frameState = {{
            players: interpPlayers,
            ball: {{ x: kA.ball.x + (kB.ball.x - kA.ball.x) * easeT, y: kA.ball.y + (kB.ball.y - kA.ball.y) * easeT }}
          }};
          renderEntities(frameState);

          if (isPlaying) animRequestId = requestAnimationFrame(stepAnimation);
        }}

        resizeCanvases();
        loadActiveSceneState();
      </script>
    </body>
    </html>
    """
    components.html(board_html, height=590)

def init_custom_roster(state_key: str, format_type: str, default_list: list):
    if state_key not in st.session_state:
        st.session_state[state_key] = [dict(p) for p in default_list]

def guided_custom_team_builder(
    side_label: str, default_name: str, default_coach: str,
    default_color: str, default_tier_idx: int,
    format_type: str, formations_dict: dict, default_roster: list
):
    state_key = f"roster_state_{side_label}"
    init_custom_roster(state_key, format_type, default_roster)

    st.markdown(f"#### {side_label} Squad Planner")
    name = st.text_input("1. Club / Team Name", value=default_name, key=f"{side_label}_q_name")
    coach_in = st.text_input("2. Head Coach / Manager", value=default_coach, key=f"{side_label}_q_coach")

    col_a, col_b = st.columns([2, 1])
    with col_a:
        formation = st.selectbox(f"3. Starting Formation ({format_type})", list(formations_dict.keys()), key=f"{side_label}_q_form_{format_type}")
    with col_b:
        jersey_color = st.color_picker("Kit Color", value=default_color, key=f"{side_label}_q_col")

    st.markdown(f"**👥 Manage {name} Lineup ({len(st.session_state[state_key])} Players on Pitch)**")
    add_c1, add_c2, add_c3, add_c4 = st.columns([2.2, 1.3, 0.9, 1.0])
    with add_c1:
        new_p_name = st.text_input("Player Name", placeholder="e.g. Lamine Yamal", key=f"{side_label}_add_name", label_visibility="collapsed")
    with add_c2:
        new_p_pos = st.selectbox("Pos", ["GK", "CB", "LB", "RB", "CDM", "CM", "CAM", "LW", "RW", "ST"], key=f"{side_label}_add_pos", label_visibility="collapsed")
    with add_c3:
        new_p_num = st.text_input("#", value=str(len(st.session_state[state_key]) + 1), key=f"{side_label}_add_num", label_visibility="collapsed")
    with add_c4:
        if st.button("➕ Add", key=f"{side_label}_add_btn", use_container_width=True):
            if new_p_name.strip():
                st.session_state[state_key].append({"name": new_p_name.strip(), "pos": new_p_pos, "jersey": new_p_num.strip() or "•"})
                st.rerun()

    with st.expander(f"📋 Edit / Delete Players ({len(st.session_state[state_key])})", expanded=False):
        to_delete = None
        for idx, member in enumerate(st.session_state[state_key]):
            r1, r2, r3, r4 = st.columns([0.8, 2.5, 1.3, 0.7])
            with r1:
                updated_num = st.text_input("No", value=member["jersey"], key=f"{side_label}_num_{idx}", label_visibility="collapsed")
            with r2:
                updated_name = st.text_input("Name", value=member["name"], key=f"{side_label}_nm_{idx}", label_visibility="collapsed")
            with r3:
                updated_pos = st.text_input("Role", value=member["pos"], key=f"{side_label}_ps_{idx}", label_visibility="collapsed")
            with r4:
                if st.button("🗑️", key=f"{side_label}_del_{idx}"):
                    to_delete = idx
            st.session_state[state_key][idx]["jersey"] = updated_num
            st.session_state[state_key][idx]["name"] = updated_name
            st.session_state[state_key][idx]["pos"] = updated_pos
        if to_delete is not None:
            st.session_state[state_key].pop(to_delete)
            st.rerun()

    with st.expander("⚙️ Tactical Pedigree & Attributes"):
        tier = st.selectbox("Squad Pedigree", ["European Title Contender (Elo ~1850)", "Top-4 Champions League Challenger (Elo ~1720)", "Solid Mid-Table Club (Elo ~1560)", "Newly Promoted / Underdog (Elo ~1420)"], index=default_tier_idx, key=f"{side_label}_q_tier")
        style = st.selectbox("Tactical Playstyle", ["High-Pressing Attacking Football (High Shots & Goals)", "Balanced Possession & Control", "Low-Block Counter-Attacking (Compact Defense)", "Direct Long-Ball & Physical"], key=f"{side_label}_q_style")
        form_streak = st.selectbox("Form Streak", ["Unbeaten Hot Streak (4W - 1D)", "Strong Momentum (3W - 1D - 1L)", "Mixed / Inconsistent (2W - 1D - 2L)", "Slumping / Struggling for Confidence (1W - 4L)"], index=1, key=f"{side_label}_q_streak")
        finishing = st.radio("Finishing Efficiency", ["Clinical / Elite", "Average", "Wasteful"], horizontal=True, key=f"{side_label}_q_fin")
        badge_upload = st.file_uploader("Upload Club Crest", type=["png", "jpg"], key=f"{side_label}_up_badge")
        coach_upload = st.file_uploader("Upload Manager Photo", type=["png", "jpg"], key=f"{side_label}_up_coach")

    elo_map = {"European Title Contender (Elo ~1850)": 1850.0, "Top-4 Champions League Challenger (Elo ~1720)": 1720.0, "Solid Mid-Table Club (Elo ~1560)": 1560.0, "Newly Promoted / Underdog (Elo ~1420)": 1420.0}
    style_map = {"High-Pressing Attacking Football (High Shots & Goals)": (2.2, 1.3, 14.5, 6.4, 0.68), "Balanced Possession & Control": (1.7, 1.0, 12.2, 5.1, 0.74), "Low-Block Counter-Attacking (Compact Defense)": (1.3, 0.8, 9.5, 3.8, 0.81), "Direct Long-Ball & Physical": (1.4, 1.2, 11.0, 4.3, 0.70)}
    streak_map = {"Unbeaten Hot Streak (4W - 1D)": 2.6, "Strong Momentum (3W - 1D - 1L)": 2.0, "Mixed / Inconsistent (2W - 1D - 2L)": 1.4, "Slumping / Struggling for Confidence (1W - 4L)": 0.6}
    fin_map = {"Clinical / Elite": 0.38, "Average": 0.30, "Wasteful": 0.21}

    gf, ga, shots, sot, def_sol = style_map[style]
    active_players = st.session_state[state_key]
    custom_players_media = [{"name": p["name"], "pos": p["pos"], "jersey": p["jersey"], "img": svg_jersey_avatar(p["name"], jersey_color)} for p in active_players]

    profile = {
        "elo": elo_map[tier], "goals_for_roll5": gf, "goals_against_roll5": ga,
        "shots_roll5": shots, "sot_roll5": sot, "conversion_roll5": fin_map[finishing],
        "defensive_solidity_roll5": def_sol, "pts_roll5": streak_map[form_streak],
        "recent_matches": [{"date": "01 Dec 2026", "opponent": "Rival United", "venue_type": "Home", "score": "2 - 1", "result": "W", "gf": 2, "ga": 1, "shots": int(shots), "sot": int(sot)}]
    }
    media = {
        "badge": uploaded_file_to_data_uri(badge_upload) or DEFAULT_BADGE,
        "stadium_img": DEFAULT_STADIUM,
        "stadium_name": f"{name} Tactical Arena",
        "coach": {"name": coach_in, "role": "Head Coach", "img": uploaded_file_to_data_uri(coach_upload) or svg_jersey_avatar(coach_in, "#b45309")},
        "players": custom_players_media
    }
    return name, formation, jersey_color, profile, media, active_players

if mode == "🛠️ Custom Team Builder (Tactical Pitch)":
    league_label = "CUSTOM TACTICAL SANDBOX"
    league_logo = DEFAULT_LEAGUE_LOGO
    st.markdown("### 🏟️ Custom Team & Tactical Studio")
    ctrl1, ctrl2 = st.columns(2)
    with ctrl1: match_format = st.radio("⚽ Match Format", ["11-a-Side (11s)", "7-a-Side (7s)"], horizontal=True)
    with ctrl2: pitch_scope = st.radio("📐 Pitch Board Layout", ["Single Team Lineup (Full Pitch)", "Head-to-Head (Two Teams)"], horizontal=True)

    is_7s = (match_format == "7-a-Side (7s)")
    single_team_mode = (pitch_scope == "Single Team Lineup (Full Pitch)")
    active_formations = FORMATIONS_7S if is_7s else FORMATIONS_11S

    default_home_11 = [{"name": "Gurpreet Singh", "pos": "GK", "jersey": "1"}, {"name": "Naorem Roshan", "pos": "LB", "jersey": "32"}, {"name": "Rahul Bheke", "pos": "CB", "jersey": "2"}, {"name": "Chinglensana", "pos": "CB", "jersey": "4"}, {"name": "Nikhil Poojary", "pos": "RB", "jersey": "27"}, {"name": "Suresh Wangjam", "pos": "CDM", "jersey": "8"}, {"name": "Pedro Capo", "pos": "CM", "jersey": "6"}, {"name": "Alberto Noguera", "pos": "CM", "jersey": "10"}, {"name": "Ryan Williams", "pos": "LW", "jersey": "7"}, {"name": "Sunil Chhetri", "pos": "ST", "jersey": "11"}, {"name": "Jorge Pereyra", "pos": "RW", "jersey": "9"}]

    if single_team_mode:
        plan_col, opp_col = st.columns([2.2, 1])
        with opp_col:
            st.markdown("#### 🆚 Opposition Setup")
            away_team = st.text_input("Opposition Name", value="Kerala Blasters XI", key="single_opp_name")
            opp_tier = st.selectbox("Opposition Pedigree", ["European Title Contender (Elo ~1850)", "Top-4 Champions League Challenger (Elo ~1720)", "Solid Mid-Table Club (Elo ~1560)", "Newly Promoted / Underdog (Elo ~1420)"], index=2, key="single_opp_tier")
            opp_color = st.color_picker("Opposition Kit Color", value="#eab308", key="single_opp_col")
            opp_badge_up = st.file_uploader("Opposition Crest", type=["png", "jpg"], key="single_opp_badge")
        with plan_col:
            home_team, home_form, home_color, home_prof, home_media, home_active = guided_custom_team_builder("My_Squad", "Bengaluru 7s / XI", "Gerard Zaragoza", "#10b981", 1, match_format, active_formations, default_home_11[:7] if is_7s else default_home_11)

        opp_elo_map = {"European Title Contender (Elo ~1850)": 1850.0, "Top-4 Champions League Challenger (Elo ~1720)": 1720.0, "Solid Mid-Table Club (Elo ~1560)": 1560.0, "Newly Promoted / Underdog (Elo ~1420)": 1420.0}
        away_form = list(active_formations.keys())[0]
        away_prof = dict(home_prof)
        away_prof["elo"] = opp_elo_map[opp_tier]
        away_media = {
            "badge": uploaded_file_to_data_uri(opp_badge_up) or DEFAULT_BADGE, "stadium_img": DEFAULT_STADIUM, "stadium_name": f"{away_team} Arena",
            "coach": {"name": f"{away_team} Coach", "role": "Head Coach", "img": svg_jersey_avatar(f"{away_team} Coach", opp_color)},
            "players": [{"name": f"{away_team} #{i}", "pos": pos_lbl, "jersey": str(i), "img": svg_jersey_avatar(f"{away_team} {i}", opp_color)} for i, (_, _, pos_lbl) in enumerate(active_formations[away_form], start=1)]
        }
        away_active = []
        render_draggable_tactical_pitch(home_team, home_form, home_color, home_active, away_team, away_form, opp_color, away_active, active_formations, single_team_mode=True, opp_label=away_team)
    else:
        q_col1, q_col2 = st.columns(2)
        with q_col1:
            home_team, home_form, home_color, home_prof, home_media, home_active = guided_custom_team_builder("Home", "Bengaluru FC", "Gerard Zaragoza", "#10b981", 1, match_format, active_formations, default_home_11[:7] if is_7s else default_home_11)
        with q_col2:
            away_team, away_form, away_color, away_prof, away_media, away_active = guided_custom_team_builder("Away", "Mumbai City", "Petr Kratky", "#0284c7", 2, match_format, active_formations, default_home_11[:7] if is_7s else default_home_11)
        render_draggable_tactical_pitch(home_team, home_form, home_color, home_active, away_team, away_form, away_color, away_active, active_formations, single_team_mode=False)
else:
    league_label = mode.upper()
    league_logo = LEAGUE_ESPN_CONFIG.get(mode, {}).get("logo", DEFAULT_LEAGUE_LOGO)
    st.sidebar.markdown(f'<div style="text-align:center;margin:0.5rem 0 1rem 0;"><img src="{league_logo}" style="width:72px;height:72px;object-fit:contain;background:rgba(255,255,255,0.95);padding:7px;border-radius:16px;" /></div>', unsafe_allow_html=True)
    profiles = league_profiles[mode]
    clubs = sorted(profiles.keys())
    default_h_idx = clubs.index(synced_home) if synced_home in clubs else 0
    home_team = st.sidebar.selectbox("🏠 Home Club", clubs, index=default_h_idx)
    away_choices = [c for c in clubs if c != home_team]
    default_a_idx = away_choices.index(synced_away) if synced_away in away_choices else min(1, len(away_choices) - 1)
    away_team = st.sidebar.selectbox("✈️ Away Club", away_choices, index=default_a_idx)
    home_prof = profiles[home_team]
    away_prof = profiles[away_team]
    home_media = fetch_full_squad_and_media_v2(home_team, mode)
    away_media = fetch_full_squad_and_media_v2(away_team, mode)

st.sidebar.markdown("---")
st.sidebar.markdown("### ⏱️ Pre-Match Recovery")
home_rest = st.sidebar.slider(f"{home_team} Rest Days", 2, 14, 6)
away_rest = st.sidebar.slider(f"{away_team} Rest Days", 2, 14, 5)

row_features = pd.DataFrame([{
    "home_elo": home_prof["elo"], "away_elo": away_prof["elo"], "elo_diff": home_prof["elo"] - away_prof["elo"],
    "home_goals_for_roll5": home_prof["goals_for_roll5"], "home_goals_against_roll5": home_prof["goals_against_roll5"],
    "home_sot_roll5": home_prof["sot_roll5"], "home_conversion_roll5": home_prof["conversion_roll5"],
    "home_defensive_solidity_roll5": home_prof["defensive_solidity_roll5"], "home_pts_roll5": home_prof["pts_roll5"],
    "away_goals_for_roll5": away_prof["goals_for_roll5"], "away_goals_against_roll5": away_prof["goals_against_roll5"],
    "away_sot_roll5": away_prof["sot_roll5"], "away_conversion_roll5": away_prof["conversion_roll5"],
    "away_defensive_solidity_roll5": away_prof["defensive_solidity_roll5"], "away_pts_roll5": away_prof["pts_roll5"],
    "home_rest_days": home_rest, "away_rest_days": away_rest, "rest_diff": home_rest - away_rest,
}])[feature_cols]

probs = model.predict_proba(row_features)[0]
p_home, p_draw, p_away = float(probs[0]), float(probs[1]), float(probs[2])
sim = simulate_match(home_prof, away_prof, n_sims=10000)

hero_html = (
    f'<div class="broadcast-hero" style="background-image: url(\'{home_media["stadium_img"]}\');">'
    f'<div class="broadcast-overlay">'
    f'<div class="team-box"><img src="{home_media["badge"]}" class="team-badge" /><div class="team-title">{home_team}</div><div class="elo-pill">ELO {home_prof["elo"]:.0f} • xG {sim["lambda_home"]:.2f}</div></div>'
    f'<div class="vs-center"><img src="{league_logo}" class="league-logo-hero" /><div class="league-tag">{league_label}</div><div class="vs-badge">VS</div><div class="league-tag">🏟️ {home_media["stadium_name"]}</div></div>'
    f'<div class="team-box"><img src="{away_media["badge"]}" class="team-badge" /><div class="team-title">{away_team}</div><div class="elo-pill">ELO {away_prof["elo"]:.0f} • xG {sim["lambda_away"]:.2f}</div></div>'
    f'</div></div>'
)
st.markdown(hero_html, unsafe_allow_html=True)

c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;font-weight:600;">🏠 {home_team} Win</div><div style="font-size:2.3rem;font-weight:800;color:#34d399;">{p_home*100:.1f}%</div><div style="color:#64748b;font-size:0.8rem;">Form: {home_prof["pts_roll5"]:.2f} pts/g</div></div>', unsafe_allow_html=True)
with c2:
    st.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;font-weight:600;">🤝 Draw Probability</div><div style="font-size:2.3rem;font-weight:800;color:#e2e8f0;">{p_draw*100:.1f}%</div><div style="color:#38bdf8;font-size:0.8rem;">BTTS: {sim["btts_prob"]*100:.1f}% | Over 2.5: {sim["over25_prob"]*100:.1f}%</div></div>', unsafe_allow_html=True)
with c3:
    st.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;font-weight:600;">✈️ {away_team} Win</div><div style="font-size:2.3rem;font-weight:800;color:#38bdf8;">{p_away*100:.1f}%</div><div style="color:#64748b;font-size:0.8rem;">Form: {away_prof["pts_roll5"]:.2f} pts/g</div></div>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# --- AI TACTICAL ASSISTANT & MATCH NARRATOR ---
st.markdown("### 🤖 AI Tactical Assistant & Broadcast Narrator")
fav_team = home_team if p_home > p_away else away_team
underdog = away_team if fav_team == home_team else home_team
fav_prob = max(p_home, p_away) * 100

ai_briefing = f"""
<div class="ai-assistant-box">
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:0.75rem;">
        <span style="font-size:1.4rem;">🎙️</span>
        <span style="font-size:1.1rem;font-weight:800;color:#38bdf8;">Pre-Match Intelligence Briefing & Tactical Analysis</span>
    </div>
    <p style="color:#e2e8f0;font-size:0.95rem;line-height:1.6;margin-bottom:0.75rem;">
        <b>Match Outlook:</b> According to our Monte Carlo simulations ({sim['lambda_home']:.2f} vs {sim['lambda_away']:.2f} expected goals), <b>{fav_team}</b> enters this fixture as tactical favorites with a <b>{fav_prob:.1f}%</b> win probability. 
        The projected game tempo indicates a high probability of dynamic transitions, with an estimated <b>{sim['btts_prob']*100:.1f}%</b> chance of Both Teams Scoring.
    </p>
    <p style="color:#94a3b8;font-size:0.9rem;line-height:1.5;margin:0;">
        💡 <b>Coach's Key Takeaway:</b> For <b>{underdog}</b> to secure a result, they must exploit wide areas during defensive transitions and counter <b>{fav_team}</b>'s central pressing traps. Use the <b>Multi-Scene Director</b> above to map out your press-breaking sequence and rehearse key phases before kickoff!
    </p>
</div>
"""
st.markdown(ai_briefing, unsafe_allow_html=True)

# --- FULL SQUADS WINDOW ---
def render_full_squad_window(team_label: str, media_dict: dict, accent_color: str):
    coach = media_dict["coach"]
    roster = media_dict["players"]
    player_cards = [
        f'<div class="player-card"><span class="jersey-pill">#{pl["jersey"]}</span><img src="{pl["img"]}" class="player-img" /><div style="font-weight:700;font-size:0.82rem;color:#f8fafc;line-height:1.2;">{pl["name"]}</div><div style="font-size:0.7rem;color:{accent_color};margin-top:0.15rem;">{pl["pos"]}</div></div>'
        for pl in roster
    ]
    window_html = (
        f'<div class="squad-window"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.65rem;">'
        f'<span style="font-weight:800;font-size:1rem;color:#f8fafc;">{team_label} — Manager & Full Squad</span>'
        f'<span style="font-size:0.75rem;color:#94a3b8;">{len(roster)} Players Available</span></div>'
        f'<div class="coach-banner"><img src="{coach["img"]}" class="coach-avatar" /><div>'
        f'<div style="font-size:0.7rem;text-transform:uppercase;color:#fbbf24;font-weight:700;">👔 {coach["role"]}</div>'
        f'<div style="font-size:1.05rem;font-weight:800;color:#ffffff;">{coach["name"]}</div></div></div>'
        f'<div class="roster-scroll">{"".join(player_cards)}</div></div>'
    )
    st.markdown(window_html, unsafe_allow_html=True)

st.markdown("### 🌟 Managers & Full Squad Rosters")
sq_col1, sq_col2 = st.columns(2)
with sq_col1: render_full_squad_window(f"🏠 {home_team}", home_media, "#34d399")
with sq_col2: render_full_squad_window(f"✈️ {away_team}", away_media, "#38bdf8")

st.markdown("<br>", unsafe_allow_html=True)

# --- RADAR + MONTE CARLO ---
left_col, right_col = st.columns([1.15, 1])
with left_col:
    st.markdown("### 🕸️ Tactical Profile Radar (Last 5 Games)")
    categories = ["Goals Scored", "Shots on Target", "Points / Game", "Shot Conversion", "Elo Strength"]
    h_vals = [min(home_prof["goals_for_roll5"] / 3.0, 1.0), min(home_prof["sot_roll5"] / 8.0, 1.0), min(home_prof["pts_roll5"] / 3.0, 1.0), min(home_prof["conversion_roll5"] / 0.5, 1.0), min(max((home_prof["elo"] - 1300) / 650.0, 0.1), 1.0)]
    a_vals = [min(away_prof["goals_for_roll5"] / 3.0, 1.0), min(away_prof["sot_roll5"] / 8.0, 1.0), min(away_prof["pts_roll5"] / 3.0, 1.0), min(away_prof["conversion_roll5"] / 0.5, 1.0), min(max((away_prof["elo"] - 1300) / 650.0, 0.1), 1.0)]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(r=h_vals + [h_vals[0]], theta=categories + [categories[0]], fill="toself", name=home_team, line=dict(color="#34d399", width=2.5), fillcolor="rgba(52, 211, 153, 0.22)"))
    fig.add_trace(go.Scatterpolar(r=a_vals + [a_vals[0]], theta=categories + [categories[0]], fill="toself", name=away_team, line=dict(color="#38bdf8", width=2.5), fillcolor="rgba(56, 189, 248, 0.22)"))
    fig.update_layout(polar=dict(bgcolor="rgba(15, 23, 42, 0.4)", radialaxis=dict(visible=True, range=[0, 1], showticklabels=False, gridcolor="rgba(255,255,255,0.1)"), angularaxis=dict(gridcolor="rgba(255,255,255,0.12)", color="#cbd5e1")), paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#f1f5f9"), margin=dict(l=40, r=40, t=25, b=25), height=370)
    st.plotly_chart(fig, use_container_width=True)

with right_col:
    st.markdown("### 🎲 Top 5 Simulated Scorelines (10k Runs)")
    top_scores = sim["top_scorelines"]
    score_labels = [s[0] for s in top_scores][::-1]
    score_probs = [s[1] * 100 for s in top_scores][::-1]
    bar_fig = go.Figure(go.Bar(x=score_probs, y=score_labels, orientation="h", text=[f"{p:.1f}%" for p in score_probs], textposition="outside", marker=dict(color=score_probs, colorscale=[[0, "#0284c7"], [1, "#10b981"]])))
    bar_fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", xaxis=dict(showgrid=False, showticklabels=False, range=[0, max(score_probs) * 1.25]), yaxis=dict(color="#f8fafc", tickfont=dict(size=14, family="monospace")), margin=dict(l=10, r=35, t=25, b=20), height=370)
    st.plotly_chart(bar_fig, use_container_width=True)