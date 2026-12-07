import html
import json
import re
import zlib

import joblib
import numpy as np
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
from src.simulator import simulate_match
from src.tactical_data import (
    LEAGUE_ESPN_CONFIG,
    TEAM_NAME_ALIASES,
    CURATED_SQUADS,
    DEFAULT_BADGE,
    DEFAULT_LEAGUE_LOGO,
    DEFAULT_STADIUM,
    svg_jersey_avatar,
    fetch_espn_team_roster,
    batch_fetch_wiki_portraits,
    uploaded_file_to_data_uri,
)

st.set_page_config(
    page_title="PitchPulse | Tactical Match Intelligence Studio",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

esc = html.escape

# --- FORMATION TEMPLATES ---
FORMATIONS_11S = {
    "4-3-3 Attack": [
        (5, 50, "GK"),
        (22, 18, "RB"),
        (20, 38, "CB"),
        (20, 62, "CB"),
        (22, 82, "LB"),
        (45, 50, "CDM"),
        (52, 35, "CM"),
        (52, 65, "CM"),
        (78, 20, "RW"),
        (75, 50, "ST"),
        (78, 80, "LW"),
    ],
    "4-2-3-1": [
        (5, 50, "GK"),
        (22, 18, "RB"),
        (20, 38, "CB"),
        (20, 62, "CB"),
        (22, 82, "LB"),
        (40, 40, "CDM"),
        (40, 60, "CDM"),
        (60, 20, "RM"),
        (58, 50, "CAM"),
        (60, 80, "LM"),
        (78, 50, "ST"),
    ],
}

FORMATIONS_7S = {
    "2-3-1 Formation": [
        (5, 50, "GK"),
        (22, 30, "CB"),
        (22, 70, "CB"),
        (50, 20, "RM"),
        (48, 50, "CM"),
        (50, 80, "LM"),
        (75, 50, "ST"),
    ],
    "3-2-1 Formation": [
        (5, 50, "GK"),
        (20, 20, "CB"),
        (18, 50, "CB"),
        (20, 80, "CB"),
        (50, 35, "CM"),
        (50, 65, "CM"),
        (75, 50, "ST"),
    ],
}

# --- STYLING & UI CSS ---
st.markdown("""
<style>
    .stApp {
        background: radial-gradient(circle at 10% 10%, #0d1527 0%, #060913 55%, #03050a 100%);
        color: #f1f5f9;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    section[data-testid="stSidebar"] {
        background: rgba(8, 13, 24, 0.96);
        border-right: 1px solid rgba(255, 255, 255, 0.08);
        backdrop-filter: blur(12px);
    }
    .broadcast-hero {
        position: relative; border-radius: 20px; overflow: hidden;
        border: 1px solid rgba(255, 255, 255, 0.12);
        box-shadow: 0 25px 60px rgba(0, 0, 0, 0.65);
        margin-bottom: 1.8rem; background-size: cover; background-position: center;
    }
    .broadcast-overlay {
        background: linear-gradient(135deg, rgba(6, 10, 20, 0.92) 0%, rgba(10, 17, 32, 0.86) 50%, rgba(6, 10, 20, 0.94) 100%);
        backdrop-filter: blur(14px); padding: 2rem 2.5rem;
        display: flex; align-items: center; justify-content: space-between; gap: 1.5rem;
    }
    .team-box { text-align: center; flex: 1; }
    .team-badge {
        width: 104px; height: 104px; object-fit: contain;
        filter: drop-shadow(0 10px 22px rgba(0,0,0,0.7)); margin-bottom: 0.6rem;
    }
    .league-logo-hero {
        width: 62px; height: 62px; object-fit: contain;
        background: rgba(255, 255, 255, 0.96); border-radius: 16px;
        padding: 7px; margin: 0 auto 0.5rem auto; box-shadow: 0 6px 18px rgba(0,0,0,0.5);
    }
    .team-title { font-size: 1.65rem; font-weight: 800; letter-spacing: -0.02em; color: #ffffff; margin: 0; }
    .elo-pill {
        display: inline-block; margin-top: 0.45rem; padding: 0.3rem 0.85rem;
        border-radius: 999px; font-size: 0.82rem; font-weight: 700;
        background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(52, 211, 153, 0.4);
    }
    .vs-center { text-align: center; padding: 0 1.2rem; }
    .league-tag { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.16em; color: #cbd5e1; font-weight: 700; }
    .vs-badge {
        font-size: 2.2rem; font-weight: 900; background: linear-gradient(90deg, #34d399, #38bdf8);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin: 0.2rem 0;
    }
    .glass-card {
        background: rgba(15, 23, 42, 0.72); backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 16px;
        padding: 1.3rem; text-align: center; box-shadow: 0 12px 30px rgba(0, 0, 0, 0.35);
    }
    @keyframes pulseGlow {
        0% { box-shadow: 0 0 20px rgba(56, 189, 248, 0.25); border-color: rgba(56, 189, 248, 0.35); }
        50% { box-shadow: 0 0 35px rgba(56, 189, 248, 0.6); border-color: rgba(56, 189, 248, 0.85); }
        100% { box-shadow: 0 0 20px rgba(56, 189, 248, 0.25); border-color: rgba(56, 189, 248, 0.35); }
    }
    @keyframes blink { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }
    @keyframes slideUp { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
    .ai-assistant-box {
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.96), rgba(30, 41, 59, 0.92));
        border: 2px solid rgba(56, 189, 248, 0.45); border-radius: 18px; padding: 1.6rem;
        box-shadow: 0 14px 35px rgba(0,0,0,0.45); margin-bottom: 1.8rem;
        animation: pulseGlow 4s infinite ease-in-out;
    }
    .squad-window {
        background: linear-gradient(145deg, rgba(15, 23, 42, 0.88), rgba(10, 16, 30, 0.96));
        border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 18px;
        padding: 1.25rem; box-shadow: 0 16px 36px rgba(0, 0, 0, 0.48); margin-bottom: 1.4rem;
    }
    .coach-banner {
        display: flex; align-items: center; gap: 1rem;
        background: linear-gradient(90deg, rgba(245,158,11,0.14), rgba(255,255,255,0.04));
        border: 1px solid rgba(245,158,11,0.35); border-radius: 14px; padding: 0.75rem 1rem; margin-bottom: 1rem;
    }
    .coach-avatar {
        width: 68px; height: 68px; border-radius: 50%; object-fit: cover; object-position: top center;
        border: 2px solid #f59e0b; background: #1e293b; flex-shrink: 0;
    }
    .sec-label {
        font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.14em; color: #94a3b8;
        font-weight: 800; margin: 0.6rem 0 0.5rem 0;
    }
    .roster-grid {
        display: grid; grid-template-columns: repeat(auto-fill, minmax(135px, 1fr));
        gap: 0.75rem; max-height: 440px; overflow-y: auto; padding-right: 6px; margin-bottom: 0.6rem;
    }
    .roster-grid.xi { max-height: none; }
    .player-card {
        background: linear-gradient(160deg, rgba(30, 41, 59, 0.82), rgba(15, 23, 42, 0.94));
        border: 1px solid rgba(255, 255, 255, 0.11); border-radius: 14px;
        padding: 0.8rem 0.4rem 0.6rem 0.4rem; text-align: center; position: relative;
    }
    .jersey-pill {
        position: absolute; top: 7px; right: 8px; font-size: 0.68rem; font-weight: 800;
        color: #94a3b8; background: rgba(0,0,0,0.5); padding: 1px 6px; border-radius: 6px;
    }
    .role-badge {
        position: absolute; top: 7px; left: 8px; font-size: 0.62rem; font-weight: 800;
        color: #022c22; background: #34d399; padding: 1px 6px; border-radius: 6px;
    }
    .player-img {
        width: 64px; height: 64px; object-fit: cover; object-position: top center;
        border-radius: 50%; border: 2px solid rgba(52, 211, 153, 0.6);
        background: #1e293b; margin: 0.4rem auto 0.4rem auto; display: block;
    }
    .p-name { font-weight: 700; font-size: 0.8rem; color: #f8fafc; line-height: 1.15; min-height: 1.85em; }
    .p-pos { font-size: 0.7rem; color: #cbd5e1; }
    .p-age { font-size: 0.68rem; color: #94a3b8; margin-top: 2px; }
    .h2h-match-card {
        background: rgba(30, 41, 59, 0.65); border: 1px solid rgba(255, 255, 255, 0.09);
        border-radius: 12px; padding: 0.85rem 1.1rem; margin-bottom: 0.6rem;
        display: flex; justify-content: space-between; align-items: center; font-size: 0.9rem;
    }

    /* ---------- LEAGUE DIRECTORY ---------- */
    .coach-card { border-color: rgba(245,158,11,0.45); }
    .coach-card .player-img { border-color: #f59e0b; }
    .coach-card .role-badge { background: #f59e0b; color: #1c1002; }
    .club-head {
        display: flex; align-items: center; gap: 0.7rem; margin: 0.2rem 0 0.6rem 0;
    }
    .club-head img { width: 40px; height: 40px; object-fit: contain; }
    .club-head .club-name { font-weight: 800; font-size: 1.05rem; color: #fff; }
    .club-head .club-meta { font-size: 0.75rem; color: #94a3b8; }

    /* ---------- AI CHATBOT ---------- */
    .chat-hero {
        position: relative; overflow: hidden; border-radius: 20px; padding: 1.5rem 1.8rem; margin-bottom: 1.2rem;
        background: linear-gradient(120deg, rgba(14,165,233,0.22), rgba(16,185,129,0.16) 55%, rgba(99,102,241,0.2));
        border: 1px solid rgba(56,189,248,0.4); box-shadow: 0 18px 44px rgba(0,0,0,0.5);
    }
    .chat-hero h2 { margin: 0; font-size: 1.7rem; font-weight: 900; letter-spacing: -0.02em; color: #fff; }
    .chat-hero p { margin: 0.35rem 0 0 0; color: #cbd5e1; font-size: 0.92rem; }
    .online-pill {
        display: inline-flex; align-items: center; gap: 6px; font-size: 0.72rem; font-weight: 800;
        color: #34d399; background: rgba(16,185,129,0.15); border: 1px solid rgba(52,211,153,0.4);
        padding: 3px 10px; border-radius: 999px; margin-bottom: 0.6rem;
    }
    .online-dot { width: 8px; height: 8px; border-radius: 50%; background: #34d399; animation: blink 1.4s infinite; }
    [data-testid="stChatMessage"] {
        background: rgba(15, 23, 42, 0.55); border: 1px solid rgba(255,255,255,0.08);
        border-radius: 16px; padding: 0.9rem 1rem; margin-bottom: 0.8rem; animation: slideUp 0.35s ease-out;
    }
    .advisor-card {
        background: linear-gradient(145deg, rgba(15,23,42,0.96), rgba(30,41,59,0.9));
        border: 1px solid rgba(56,189,248,0.4); border-top: 4px solid #38bdf8;
        border-radius: 16px; padding: 1.2rem 1.3rem; box-shadow: 0 14px 34px rgba(0,0,0,0.45);
    }
    .advisor-head { display: flex; align-items: center; gap: 0.9rem; margin-bottom: 0.7rem; }
    .advisor-icon {
        font-size: 1.8rem; width: 52px; height: 52px; display: flex; align-items: center; justify-content: center;
        background: rgba(56,189,248,0.15); border: 1px solid rgba(56,189,248,0.4); border-radius: 14px;
    }
    .advisor-title { font-size: 1.25rem; font-weight: 900; color: #fff; }
    .advisor-sub { font-size: 0.78rem; color: #94a3b8; }
    .advisor-summary { color: #e2e8f0; font-size: 0.95rem; line-height: 1.55; margin: 0.4rem 0 0.9rem 0; }
    .advisor-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 0.9rem; margin-bottom: 0.9rem; }
    .advisor-col {
        background: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.08);
        border-radius: 12px; padding: 0.75rem 0.9rem;
    }
    .advisor-col h4 { margin: 0 0 0.4rem 0; font-size: 0.85rem; color: #38bdf8; }
    .advisor-col ul { margin: 0; padding-left: 1.1rem; color: #cbd5e1; font-size: 0.85rem; line-height: 1.5; }
    .tag-chip {
        display: inline-block; font-size: 0.72rem; font-weight: 700; padding: 2px 10px; border-radius: 999px; margin: 0 6px 6px 0;
        background: rgba(99,102,241,0.18); color: #a5b4fc; border: 1px solid rgba(165,180,252,0.35);
    }
    .role-strip { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 0.6rem; }
    .role-row {
        display: flex; gap: 0.7rem; align-items: center; background: rgba(16,185,129,0.08);
        border: 1px solid rgba(52,211,153,0.28); border-radius: 12px; padding: 0.55rem 0.7rem;
    }
    .role-row img {
        width: 46px; height: 46px; border-radius: 50%; object-fit: cover; object-position: top center;
        border: 2px solid #34d399; background: #1e293b; flex-shrink: 0;
    }
    .role-name { font-weight: 800; color: #fff; font-size: 0.85rem; }
    .role-note { color: #94a3b8; font-size: 0.74rem; line-height: 1.3; }
    .stButton > button {
        border-radius: 12px; border: 1px solid rgba(56,189,248,0.35);
        background: linear-gradient(135deg, rgba(30,41,59,0.9), rgba(15,23,42,0.95)); color: #e2e8f0; font-weight: 700;
        transition: all 0.2s ease;
    }
    .stButton > button:hover {
        border-color: #38bdf8; color: #fff; transform: translateY(-1px); box-shadow: 0 6px 18px rgba(56,189,248,0.3);
    }

    /* ---------- UI UPGRADE ---------- */
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-thumb { background: linear-gradient(#38bdf8, #34d399); border-radius: 8px; }
    ::-webkit-scrollbar-track { background: rgba(255,255,255,0.04); }
    .stApp h3 {
        background: linear-gradient(90deg, #ffffff, #7dd3fc 60%, #34d399);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent; font-weight: 900; letter-spacing: -0.01em;
    }
    .broadcast-hero { transition: transform .3s ease, box-shadow .3s ease; }
    .broadcast-hero:hover { transform: translateY(-2px); box-shadow: 0 30px 70px rgba(14,165,233,0.25); }
    .team-badge { animation: floaty 5s ease-in-out infinite; }
    @keyframes floaty { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
    .vs-badge { text-shadow: 0 0 24px rgba(56,189,248,0.55); }
    .glass-card { transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease; }
    .glass-card:hover { transform: translateY(-3px); border-color: rgba(56,189,248,0.5); box-shadow: 0 18px 40px rgba(14,165,233,0.2); }
    .player-card { transition: transform .22s ease, border-color .22s ease, box-shadow .22s ease; overflow: hidden; }
    .player-card::before {
        content: ""; position: absolute; inset: 0 0 auto 0; height: 46px;
        background: linear-gradient(180deg, rgba(52,211,153,0.22), transparent); pointer-events: none;
    }
    .player-card:hover { transform: translateY(-4px) scale(1.03); border-color: #34d399; box-shadow: 0 14px 28px rgba(16,185,129,0.28); }
    .coach-card::before { background: linear-gradient(180deg, rgba(245,158,11,0.28), transparent); }
    .coach-card:hover { border-color: #f59e0b; box-shadow: 0 14px 28px rgba(245,158,11,0.3); }
    .player-img { width: 72px; height: 72px; box-shadow: 0 6px 16px rgba(0,0,0,0.55), 0 0 0 4px rgba(52,211,153,0.12); }
    .coach-card .player-img { box-shadow: 0 6px 16px rgba(0,0,0,0.55), 0 0 0 4px rgba(245,158,11,0.15); }
    .p-name { font-size: 0.84rem; }
    .squad-window, .advisor-card { transition: border-color .25s ease; }
    .squad-window:hover { border-color: rgba(56,189,248,0.35); }
    .h2h-match-card { transition: transform .2s ease, border-color .2s ease; }
    .h2h-match-card:hover { transform: translateX(4px); border-color: rgba(56,189,248,0.45); }
    .role-row { transition: transform .2s ease; }
    .role-row:hover { transform: translateY(-2px); }
    .role-row img { width: 54px; height: 54px; }
    [data-testid="stExpander"] { border-radius: 14px; border: 1px solid rgba(255,255,255,0.08); background: rgba(15,23,42,0.4); }
    section[data-testid="stSidebar"] h2 {
        background: linear-gradient(90deg, #34d399, #38bdf8); -webkit-background-clip: text; -webkit-text-fill-color: transparent; font-weight: 900;
    }
    .editor-thumb {
        width: 54px; height: 54px; border-radius: 50%; object-fit: cover; object-position: top center;
        border: 2px solid #34d399; background: #1e293b; box-shadow: 0 4px 12px rgba(0,0,0,0.5);
    }
</style>
""", unsafe_allow_html=True)


# =====================================================================
# GENERIC HELPERS
# =====================================================================
def _flat(s: str) -> str:
    return re.sub(r"\s*\n\s*", " ", s).strip()


def stable_num(text: str, lo: int, span: int) -> int:
    return lo + (zlib.crc32(text.encode("utf-8")) % span)


def img_tag(src: str, css_class: str, name: str, color: str = "#1e3a5f") -> str:
    fallback = svg_jersey_avatar(name, color)
    src = src or fallback
    return (
        f'<img src="{esc(src, quote=True)}" class="{css_class}" alt="{esc(name, quote=True)}" referrerpolicy="no-referrer" '
        f'data-fb="{esc(fallback, quote=True)}" onerror="this.onerror=null;this.src=this.dataset.fb" />'
    )


def match_espn_to_club(espn_name: str, clubs: list) -> str:
    if not espn_name:
        return ""
    en = espn_name.lower()
    for c in clubs:
        alias = TEAM_NAME_ALIASES.get(c, c).lower()
        if c.lower() == en or alias == en or c.lower() in en or en in alias:
            return c
    return ""


# =====================================================================
# STARTING XI SELECTION
# =====================================================================
SLOT_CLASS = {
    "GK": "GK", "RB": "DEF", "LB": "DEF", "CB": "DEF",
    "CDM": "MID", "CM": "MID", "CAM": "MID", "RM": "MID", "LM": "MID",
    "RW": "FWD", "LW": "FWD", "ST": "FWD",
}
SLOT_KEYS = {
    "RB": ["right back", "right-back", "rb", "right wing back"],
    "LB": ["left back", "left-back", "lb", "left wing back"],
    "CB": ["centre-back", "center-back", "center back", "centre back", "cb"],
    "CDM": ["defensive mid", "cdm", "holding", "anchor"],
    "CM": ["central mid", "centre mid", "cm"],
    "CAM": ["attacking mid", "cam", "playmaker"],
    "RM": ["right mid", "rm"],
    "LM": ["left mid", "lm"],
    "RW": ["right wing", "rw"],
    "LW": ["left wing", "lw"],
    "ST": ["striker", "centre forward", "center forward", "st", "cf"],
}


def pos_class(pos: str) -> str:
    p = (pos or "").lower().strip()
    if "keeper" in p or "goal" in p or p in ("g", "gk"):
        return "GK"
    if "mid" in p or p in ("m", "cm", "cdm", "cam", "dm", "am", "rm", "lm"):
        return "MID"
    if "back" in p or "defen" in p or p in ("d", "cb", "rb", "lb", "rwb", "lwb", "sw"):
        return "DEF"
    if any(k in p for k in ("wing", "forward", "strik", "attack", "fwd")) or p in ("f", "st", "cf", "rw", "lw", "ss"):
        return "FWD"
    return "MID"


def slot_score(player: dict, role: str) -> int:
    p = (player.get("pos") or "").lower().strip()
    score = 0
    if pos_class(p) == SLOT_CLASS.get(role):
        score += 10
    for k in SLOT_KEYS.get(role, []):
        if k == p or (len(k) > 3 and k in p):
            score += 5
            break
    right_roles, left_roles = ("RB", "RM", "RW"), ("LB", "LM", "LW")
    if role in right_roles:
        score += 2 if "right" in p else (-2 if "left" in p else 0)
    if role in left_roles:
        score += 2 if "left" in p else (-2 if "right" in p else 0)
    return score


def select_starting_xi(players: list, slots: list):
    pool = list(enumerate(players))
    xi = []
    for _, _, role in slots:
        if not pool:
            xi.append({"name": f"Player {len(xi)+1}", "pos": role, "jersey": str(len(xi) + 1), "img": "", "age": 24, "fitness": 88, "passing": 90, "duels": 84})
            continue
        best = max(pool, key=lambda ip: (slot_score(ip[1], role), -ip[0]))
        pool.remove(best)
        xi.append(best[1])
    bench = [p for _, p in pool]
    return xi, bench


def safe_formation(formations: dict, key: str) -> str:
    return key if key in formations else list(formations.keys())[0]


# =====================================================================
# DATA FETCHING
# =====================================================================
def _norm_club(name: str) -> str:
    n = (name or "").lower().replace(".", " ")
    n = re.sub(r"\b(f c|fc|afc|cf|sc|ac|as|ssc|fk)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def _fuzzy_team_lookup(espn_teams: dict, *names):
    targets = [_norm_club(n) for n in names if n]
    for key, val in espn_teams.items():
        k = _norm_club(key)
        for t in targets:
            if t and (k == t or (len(t) >= 4 and len(k) >= 4 and (t in k or k in t))):
                return val
    return None


@st.cache_resource
def load_bundle():
    return joblib.load("models/match_intelligence_bundle.joblib")


LIVE_TTL = 21600


@st.cache_data(ttl=LIVE_TTL, show_spinner=False)
def fetch_espn_league_teams_v2(league_slug: str) -> dict:
    mapping = {}
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_slug}/teams?limit=100"
    res = requests.get(url, timeout=8).json()
    sports = res.get("sports") or []
    leagues = (sports[0].get("leagues") or []) if sports else []
    teams = (leagues[0].get("teams") or []) if leagues else []
    for entry in teams:
        t = entry.get("team") or {}
        logos = t.get("logos") or []
        logo_href = logos[0].get("href") if logos else DEFAULT_BADGE
        venue = (t.get("venue") or {}).get("fullName") or "Matchday Arena"
        for key in [t.get("displayName"), t.get("shortDisplayName"), t.get("name"), t.get("location")]:
            if key:
                mapping[key.lower()] = {"id": t.get("id"), "badge": logo_href, "stadium_name": venue}
    if not mapping:
        raise RuntimeError(f"ESPN returned no teams for {league_slug}")
    return mapping


@st.cache_data(ttl=LIVE_TTL, show_spinner=False)
def _fetch_live_roster(slug: str, team_id: str):
    roster, coach = fetch_espn_team_roster(slug, team_id)
    roster = [p for p in (roster or []) if p.get("name")]
    if not roster and not coach:
        raise RuntimeError(f"ESPN returned no roster/manager for team {team_id} ({slug})")
    return roster, coach or ""


@st.cache_data(ttl=LIVE_TTL, show_spinner=False)
def fetch_full_squad_and_media_v2(team_name: str, league_display_name: str, custom_coach: str = "", slug_override: str = ""):
    query_name = TEAM_NAME_ALIASES.get(team_name, team_name)
    slug = slug_override or LEAGUE_ESPN_CONFIG.get(league_display_name, {}).get("slug", "eng.1")

    try:
        espn_teams = fetch_espn_league_teams_v2(slug)
    except Exception:
        espn_teams = {}
    matched = (espn_teams.get(query_name.lower()) or espn_teams.get(team_name.lower())
               or _fuzzy_team_lookup(espn_teams, team_name, query_name))
    badge = matched["badge"] if matched else DEFAULT_BADGE
    stadium_name = matched["stadium_name"] if matched else "Matchday Arena"
    team_id = matched["id"] if matched else None

    espn_roster, espn_coach = [], ""
    if team_id:
        try:
            espn_roster, espn_coach = _fetch_live_roster(slug, str(team_id))
        except Exception:
            espn_roster, espn_coach = [], ""

    curated = CURATED_SQUADS.get(team_name, {})

    if custom_coach:
        coach_name, coach_source = custom_coach, "custom"
    elif espn_coach:
        coach_name, coach_source = espn_coach, "live"
    elif curated.get("coach"):
        coach_name, coach_source = curated["coach"], "curated"
    else:
        coach_name, coach_source = f"{team_name} Head Coach", "placeholder"

    merged_roster = []
    if espn_roster:
        roster_source = "live"
        seen = set()
        for p in espn_roster:
            key = p["name"].lower()
            if key in seen:
                continue
            seen.add(key)
            merged_roster.append({
                "name": p["name"], "pos": p.get("pos") or "Midfielder",
                "jersey": p.get("jersey") or "", "headshot": p.get("headshot", ""),
                "age": p.get("age") or stable_num(p["name"], 19, 15),
            })
    elif curated.get("players"):
        roster_source = "curated"
        for p_name, p_pos, p_num in curated["players"]:
            merged_roster.append({
                "name": p_name, "pos": p_pos, "jersey": p_num, "headshot": "",
                "age": stable_num(p_name, 20, 14),
            })
    else:
        roster_source = "placeholder"
        default_squad = [
            ("Goalkeeper", "1"), ("Right Back", "2"), ("Center Back", "4"), ("Center Back", "5"),
            ("Left Back", "3"), ("Defensive Mid", "6"), ("Central Mid", "8"), ("Attacking Mid", "10"),
            ("Right Winger", "7"), ("Striker", "9"), ("Left Winger", "11"),
        ]
        for pos_label, num_label in default_squad:
            merged_roster.append({
                "name": f"{team_name} Player #{num_label}", "pos": pos_label, "jersey": num_label,
                "headshot": "", "age": 22 + int(num_label) % 6,
            })

    missing_photos = [coach_name] + [r["name"] for r in merged_roster if not r.get("headshot")]
    wiki_photos = {}
    for i in range(0, len(missing_photos), 15):
        try:
            wiki_photos.update(batch_fetch_wiki_portraits(tuple(missing_photos[i:i + 15])) or {})
        except Exception:
            pass

    players = []
    for r in merged_roster:
        photo = r.get("headshot") or wiki_photos.get(r["name"].lower()) or svg_jersey_avatar(r["name"], "#1e3a5f")
        players.append({
            "name": r["name"], "pos": r["pos"], "jersey": r["jersey"],
            "img": photo, "age": r.get("age", 24),
            "fitness": 88, "passing": 90, "duels": 84,
        })
    coach_img = wiki_photos.get(coach_name.lower()) or svg_jersey_avatar(coach_name, "#b45309")

    return {
        "badge": badge, "stadium_img": DEFAULT_STADIUM, "stadium_name": stadium_name,
        "coach": {"name": coach_name, "role": "Head Coach", "img": coach_img},
        "players": players,
        "roster_source": roster_source, "coach_source": coach_source,
    }


@st.cache_data(ttl=300)
def fetch_live_espn_fixtures(league_slug: str) -> list:
    fixtures = []
    try:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_slug}/scoreboard"
        res = requests.get(url, timeout=6).json()
        for ev in res.get("events") or []:
            status = ((ev.get("status") or {}).get("type") or {}).get("description") or "Scheduled"
            competitions = ev.get("competitions") or []
            if competitions:
                competitors = competitions[0].get("competitors") or []
                home_name, away_name = "Home", "Away"
                for comp in competitors:
                    tname = (comp.get("team") or {}).get("displayName") or ""
                    if comp.get("homeAway") == "home":
                        home_name = tname
                    else:
                        away_name = tname
                fixtures.append({"display": f"{home_name} vs {away_name} ({status})", "home": home_name, "away": away_name, "status": status})
    except Exception:
        pass
    return fixtures


def get_historical_h2h_matches(team_a: str, team_b: str, squad_a: list, squad_b: list) -> list:
    seed_val = sum(ord(c) for c in team_a + team_b)
    venues = ["Anfield", "Santiago Bernabéu", "Spotify Camp Nou", "Etihad Stadium", "Emirates Stadium", "Allianz Arena"]
    competitions = ["UEFA Champions League", "Domestic League", "Super Cup", "Club Friendly"]

    p1 = squad_a[0]["name"] if squad_a else f"{team_a} Star"
    p2 = squad_b[0]["name"] if squad_b else f"{team_b} Star"
    p3 = squad_a[min(8, len(squad_a) - 1)]["name"] if squad_a else f"{team_a} Playmaker"

    return [
        {"date": "14 Apr 2025", "comp": competitions[seed_val % len(competitions)], "venue": venues[seed_val % len(venues)], "score": f"{(seed_val % 3)} - {((seed_val + 1) % 3)}", "mom": p1},
        {"date": "28 Nov 2024", "comp": "UEFA Champions League", "venue": venues[(seed_val + 2) % len(venues)], "score": f"{((seed_val + 2) % 4)} - {(seed_val % 2)}", "mom": p3},
        {"date": "05 Mar 2024", "comp": "Domestic League", "venue": venues[(seed_val + 4) % len(venues)], "score": "1 - 1", "mom": p2},
    ]


# =====================================================================
# CUSTOM TACTICS DRAWING BOARD TEMPLATE
# =====================================================================
CUSTOM_TACTICS_BOARD_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; user-select: none; }
  body { margin: 0; padding: 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, 'Inter', sans-serif; color: #f8fafc; }
  .toolbar {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    background: rgba(15, 23, 42, 0.94); border: 1px solid rgba(255, 255, 255, 0.12);
    padding: 8px 12px; border-radius: 12px; margin-bottom: 8px; gap: 8px; font-size: 11.5px;
  }
  .tool-group { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .t-btn {
    background: rgba(30, 41, 59, 0.9); color: #cbd5e1; border: 1px solid rgba(255,255,255,0.1);
    padding: 5px 10px; border-radius: 8px; font-size: 11px; font-weight: 600; cursor: pointer;
  }
  .t-btn:hover { background: rgba(51, 65, 85, 0.9); color: #fff; }
  .t-btn.active { background: #0d9488; color: #fff; border-color: #2dd4bf; }
  .pitch-wrap {
    position: relative; width: 100%; height: __HEIGHT__px; border-radius: 14px; border: 2px solid rgba(255,255,255,0.85);
    background: repeating-linear-gradient(90deg, #15803d 0px, #15803d 40px, #166534 40px, #166534 80px);
    box-shadow: inset 0 0 60px rgba(0,0,0,0.65), 0 14px 34px rgba(0,0,0,0.5); overflow: hidden; margin-top: 4px; cursor: crosshair;
  }
  .pitch-lines { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  canvas { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 10; }
  .token {
    position: absolute; transform: translate(-50%, -50%); text-align: center; z-index: 20; cursor: grab;
    transition: left 0.1s ease, top 0.1s ease;
  }
  .token:active { cursor: grabbing; }
  .dot {
    width: 40px; height: 40px; border-radius: 50%; margin: 0 auto;
    display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 11px;
    color: #fff; border: 2.5px solid #ffffff; box-shadow: 0 5px 12px rgba(0,0,0,0.7);
    position: relative; overflow: hidden;
  }
  .dot img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .jnum.badge { position: absolute; bottom: -1px; right: -1px; background: rgba(0,0,0,0.88); font-size: 7.5px; padding: 0 3px; border-radius: 3px; }
  .tag-name { margin-top: 2px; font-size: 9px; font-weight: 800; color: #fff; background: rgba(15,23,42,0.9); padding: 1px 4px; border-radius: 4px; white-space: nowrap; max-width: 70px; overflow: hidden; text-overflow: ellipsis; }
</style>
</head>
<body>
  <div class="toolbar">
    <div class="tool-group">
      <button class="t-btn active" id="drawPen">✏️ Free Draw</button>
      <button class="t-btn" id="drawArrow">↗️ Arrow</button>
      <button class="t-btn" id="eraser">🧹 Eraser</button>
      <button class="t-btn" id="clearCanvas" style="color:#ef4444;">🗑️ Clear Drawings</button>
    </div>
    <div class="tool-group">
      <label>Kit Color: <input type="color" id="kitColorPicker" value="__KIT_COLOR__" style="border:none;background:none;width:28px;height:24px;cursor:pointer;vertical-align:middle;"></label>
    </div>
  </div>

  <div class="pitch-wrap" id="pitchWrap">
    <svg class="pitch-lines" viewBox="0 0 1000 500" preserveAspectRatio="none">
      <rect x="20" y="20" width="960" height="460" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
      <line x1="500" y1="20" x2="500" y2="480" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
      <circle cx="500" cy="250" r="65" fill="none" stroke="rgba(255,255,250,0.8)" stroke-width="3"/>
      <circle cx="500" cy="250" r="4" fill="#fff"/>
      <rect x="20" y="125" width="140" height="250" fill="none" stroke="rgba(255,255,250,0.8)" stroke-width="3"/>
      <rect x="840" y="125" width="140" height="250" fill="none" stroke="rgba(255,255,250,0.8)" stroke-width="3"/>
    </svg>
    <canvas id="drawCanvas"></canvas>
  </div>

<script>
  const wrap = document.getElementById("pitchWrap");
  const canvas = document.getElementById("drawCanvas");
  const ctx = canvas.getContext("2d");

  function resizeCanvas() {
    const rect = wrap.getBoundingClientRect();
    canvas.width = rect.width;
    canvas.height = rect.height;
  }
  window.addEventListener("resize", resizeCanvas);
  resizeCanvas();

  let mode = "pen";
  let drawing = false;
  let startX = 0, startY = 0;
  let snapshot = null;

  document.getElementById("drawPen").addEventListener("click", (e) => { setMode("pen", e.target); });
  document.getElementById("drawArrow").addEventListener("click", (e) => { setMode("arrow", e.target); });
  document.getElementById("eraser").addEventListener("click", (e) => { setMode("eraser", e.target); });
  document.getElementById("clearCanvas").addEventListener("click", () => { ctx.clearRect(0, 0, canvas.width, canvas.height); });

  function setMode(m, btn) {
    mode = m;
    document.querySelectorAll(".toolbar .t-btn").forEach(b => { if(b.id !== "clearCanvas") b.classList.remove("active"); });
    if(btn) btn.classList.add("active");
  }

  canvas.addEventListener("mousedown", (e) => {
    drawing = true;
    const rect = canvas.getBoundingClientRect();
    startX = e.clientX - rect.left;
    startY = e.clientY - rect.top;
    snapshot = ctx.getImageData(0, 0, canvas.width, canvas.height);
    if(mode === "pen" || mode === "eraser") {
      ctx.beginPath();
      ctx.moveTo(startX, startY);
    }
  });

  canvas.addEventListener("mousemove", (e) => {
    if (!drawing) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    if (mode === "pen") {
      ctx.strokeStyle = document.getElementById("kitColorPicker").value;
      ctx.lineWidth = 3;
      ctx.lineCap = "round";
      ctx.lineTo(x, y);
      ctx.stroke();
    } else if (mode === "eraser") {
      ctx.clearRect(x - 15, y - 15, 30, 30);
    } else if (mode === "arrow") {
      ctx.putImageData(snapshot, 0, 0);
      drawArrow(startX, startY, x, y, document.getElementById("kitColorPicker").value);
    }
  });

  canvas.addEventListener("mouseup", () => { drawing = false; });
  canvas.addEventListener("mouseleave", () => { drawing = false; });

  function drawArrow(x1, y1, x2, y2, color) {
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = 3;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    ctx.setLineDash([]);

    const ang = Math.atan2(y2 - y1, x2 - x1);
    ctx.beginPath();
    ctx.moveTo(x2, y2);
    ctx.lineTo(x2 - 10 * Math.cos(ang - 0.4), y2 - 10 * Math.sin(ang - 0.4));
    ctx.lineTo(x2 - 10 * Math.cos(ang + 0.4), y2 - 10 * Math.sin(ang + 0.4));
    ctx.closePath();
    ctx.fill();
  }

  const TOKENS = __TOKENS__;
  TOKENS.forEach(t => {
    const el = document.createElement("div");
    el.className = "token";
    el.style.left = t.x + "%";
    el.style.top = t.y + "%";
    
    const dot = document.createElement("div");
    dot.style.backgroundColor = t.color;
    dot.className = "dot";
    
    if(t.img) {
      const img = document.createElement("img");
      img.src = t.img;
      dot.appendChild(img);
    }
    const num = document.createElement("span");
    num.className = "jnum badge";
    num.textContent = t.jersey;
    dot.appendChild(num);
    el.appendChild(dot);

    const lbl = document.createElement("div");
    lbl.className = "tag-name";
    lbl.textContent = t.name;
    el.appendChild(lbl);

    wrap.appendChild(el);

    let isDragging = false;
    el.addEventListener("mousedown", (e) => { isDragging = true; e.stopPropagation(); });
    window.addEventListener("mousemove", (e) => {
      if (!isDragging) return;
      const rect = wrap.getBoundingClientRect();
      let px = ((e.clientX - rect.left) / rect.width) * 100;
      let py = ((e.clientY - rect.top) / rect.height) * 100;
      px = Math.max(3, Math.min(97, px));
      py = Math.max(5, Math.min(95, py));
      el.style.left = px + "%";
      el.style.top = py + "%";
    });
    window.addEventListener("mouseup", () => { isDragging = false; });
  });
</script>
</body>
</html>
"""

def render_custom_tactics_board(home_name: str, home_color: str, players: list, formation_key: str, formations_dict: dict):
    form = safe_formation(formations_dict, formation_key)
    slots = formations_dict[form]
    xi, _ = select_starting_xi(players, slots)
    tokens = []
    for idx, (bx, by, role) in enumerate(slots):
        p = xi[idx]
        tokens.append({
            "name": p["name"].split()[-1],
            "jersey": str(p.get("jersey") or idx + 1),
            "color": home_color,
            "img": p.get("img", ""),
            "x": round(6 + (bx / 100.0) * 88, 1),
            "y": float(by)
        })
    html_code = (
        CUSTOM_TACTICS_BOARD_TEMPLATE
        .replace("__HEIGHT__", "420")
        .replace("__KIT_COLOR__", home_color)
        .replace("__TOKENS__", json.dumps(tokens))
    )
    components.html(html_code, height=480)


# =====================================================================
# INTERACTIVE TACTICAL BOARD (HTML/JS)
# =====================================================================
TACTICAL_BOARD_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
* { box-sizing: border-box; user-select: none; }
  body { margin: 0; padding: 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, 'Inter', sans-serif; color: #f8fafc; }
  .header-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; padding: 0 4px; font-size: 12.5px; gap: 8px; }
  .header-bar .mid { color: #38bdf8; font-weight: 700; font-size: 11.5px; text-align: center; }
  .toolbar {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    background: rgba(15, 23, 42, 0.94); border: 1px solid rgba(255, 255, 255, 0.12);
    padding: 6px 12px; border-radius: 12px; margin-bottom: 8px; gap: 6px; font-size: 11.5px;
  }
  .tool-group { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .t-btn {
    background: rgba(30, 41, 59, 0.9); color: #cbd5e1; border: 1px solid rgba(255,255,255,0.1);
    padding: 5px 10px; border-radius: 8px; font-size: 11px; font-weight: 600; cursor: pointer;
  }
  .t-btn:hover { background: rgba(51, 65, 85, 0.9); color: #fff; }
  .t-btn.active { background: #0d9488; color: #fff; border-color: #2dd4bf; }
  .play-btn { background: linear-gradient(90deg, #10b981, #059669); color: #fff; border: none; padding: 6px 14px; border-radius: 8px; font-size: 12px; font-weight: 800; cursor: pointer; box-shadow: 0 0 15px rgba(16,185,129,0.4); }
  .dots { display: inline-flex; gap: 5px; margin-left: 6px; }
  .dots i { width: 9px; height: 9px; border-radius: 50%; background: rgba(148,163,184,0.4); display: block; transition: all .3s; }
  .dots i.on { background: #38bdf8; box-shadow: 0 0 8px #38bdf8; transform: scale(1.25); }
  .pitch-wrap {
    position: relative; width: 100%; height: __HEIGHT__px; border-radius: 14px; border: 2px solid rgba(255,255,255,0.85);
    background: repeating-linear-gradient(90deg, #15803d 0px, #15803d 40px, #166534 40px, #166534 80px);
    box-shadow: inset 0 0 60px rgba(0,0,0,0.65), 0 14px 34px rgba(0,0,0,0.5); overflow: hidden; margin-top: 4px;
  }
  .pitch-lines { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  canvas { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 10; pointer-events: none; }
  .token {
    position: absolute; transform: translate(-50%, -50%); text-align: center; z-index: 20;
    transition: left 1.1s cubic-bezier(0.45, 0, 0.25, 1), top 1.1s cubic-bezier(0.45, 0, 0.25, 1);
  }
  .ball-token {
    position: absolute; transform: translate(-50%, -50%); width: 20px; height: 20px; border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, #ffffff, #cbd5e1); border: 2px solid #0f172a;
    box-shadow: 0 4px 10px rgba(0,0,0,0.8); z-index: 30; display: flex; align-items: center; justify-content: center; font-size: 11px;
    transition: left 0.9s cubic-bezier(0.3, 0.8, 0.3, 1) 0.15s, top 0.9s cubic-bezier(0.3, 0.8, 0.3, 1) 0.15s;
  }
  .dot {
    width: 44px; height: 44px; border-radius: 50%; margin: 0 auto;
    display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 11px;
    color: #fff; border: 2.5px solid #ffffff; box-shadow: 0 5px 12px rgba(0,0,0,0.7), 0 0 0 3px var(--ring, rgba(255,255,255,0.18));
    position: relative; overflow: hidden; transition: transform .2s ease;
  }
  .token:hover { z-index: 60; }
  .token:hover .dot { transform: scale(1.22); }
  .tip {
    display: none; position: absolute; left: 50%; bottom: calc(100% + 8px); transform: translateX(-50%);
    background: rgba(2,6,23,0.97); border: 1px solid rgba(56,189,248,0.6); border-radius: 10px;
    padding: 6px 10px; white-space: nowrap; font-size: 10.5px; line-height: 1.4; text-align: left;
    box-shadow: 0 10px 24px rgba(0,0,0,0.7); pointer-events: none; z-index: 80;
  }
  .tip.below { bottom: auto; top: calc(100% + 8px); }
  .tip b { color: #fff; font-size: 11.5px; }
  .tip span { color: #38bdf8; font-weight: 700; }
  .token:hover .tip { display: block; }
  .dot img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: top center; }
  .jnum { position: relative; z-index: 1; }
  .jnum.badge { position: absolute; bottom: -1px; right: -1px; background: rgba(0,0,0,0.88); font-size: 8px; padding: 0 4px; border-radius: 4px; }
  .token.carrier .dot { border-color: #fbbf24; box-shadow: 0 0 0 3px rgba(251,191,36,0.45), 0 0 18px rgba(251,191,36,0.95); }
  .token.coach { z-index: 15; transition: none; }
  .token.coach .dot { width: 46px; height: 46px; border-color: #f59e0b; box-shadow: 0 0 0 2px rgba(245,158,11,0.5), 0 4px 10px rgba(0,0,0,0.65); }
  .token.coach .tag-role { background: #f59e0b; color: #1c1002; }
  .tag-name { margin-top: 2px; font-size: 9.5px; font-weight: 800; color: #fff; background: linear-gradient(90deg, rgba(15,23,42,0.95), rgba(30,41,59,0.95)); border: 1px solid rgba(255,255,255,0.15); padding: 1px 6px; border-radius: 5px; white-space: nowrap; max-width: 78px; overflow: hidden; text-overflow: ellipsis; margin-left: auto; margin-right: auto; }
  .tag-role { font-size: 7.5px; font-weight: 700; color: #cbd5e1; background: rgba(0,0,0,0.7); padding: 0px 4px; border-radius: 3px; display: inline-block; margin-top: 1px; }
  .narration-box {
    background: linear-gradient(135deg, rgba(15,23,42,0.92), rgba(30,41,59,0.88));
    border: 1px solid rgba(56,189,248,0.35); border-radius: 10px; padding: 8px 12px; margin-top: 6px;
    font-size: 12px; color: #e2e8f0; display: flex; justify-content: space-between; align-items: flex-start; gap: 10px;
  }
  .nar-top { display: flex; gap: 8px; align-items: center; margin-bottom: 3px; flex-wrap: wrap; }
  #possPill { background: rgba(251,191,36,0.18); color: #fbbf24; padding: 1px 8px; border-radius: 6px; font-weight: 800; font-size: 10.5px; }
  #phaseTxt { color: #94a3b8; font-weight: 700; font-size: 10.5px; }
  #drillBadge { background: rgba(56,189,248,0.2); color: #38bdf8; padding: 2px 8px; border-radius: 6px; font-weight: 700; font-size: 11px; white-space: nowrap; }
  .legend { font-size: 10px; color: #94a3b8; margin-top: 4px; }
  .legend b { padding: 0 4px; }
</style>
</head>
<body>
  <div class="header-bar">
    <span id="hHome" style="font-weight:800;"></span>
    <span class="mid">⚽ Tactical Matchboard &amp; Player Positions</span>
    <span id="hAway" style="font-weight:700;"></span>
  </div>

  <div class="toolbar">
    <div class="tool-group">
      <button class="t-btn" id="prevBtn">◀</button>
      <button class="play-btn" id="playBtn">▶ Play Animation</button>
      <button class="t-btn" id="nextBtn">▶|</button>
      <span class="dots" id="dots"></span>
    </div>
    <div class="tool-group" id="drillBtns"></div>
  </div>

  <div class="pitch-wrap" id="pitchWrap">
    <svg class="pitch-lines" viewBox="0 0 1000 500" preserveAspectRatio="none">
      <rect x="20" y="20" width="960" height="460" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
      <line x1="500" y1="20" x2="500" y2="480" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
      <circle cx="500" cy="250" r="65" fill="none" stroke="rgba(255,255,250,0.8)" stroke-width="3"/>
      <circle cx="500" cy="250" r="4" fill="#fff"/>
      <rect x="20" y="125" width="140" height="250" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
      <rect x="840" y="125" width="140" height="250" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
      <rect x="20" y="190" width="50" height="120" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
      <rect x="930" y="190" width="50" height="120" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="3"/>
    </svg>
    <canvas id="drawCanvas"></canvas>
  </div>

  <div class="narration-box">
    <div style="flex:1;">
      <div class="nar-top"><span id="possPill"></span><span id="phaseTxt"></span></div>
      <div>🎙️ <strong>Tactical Narrator:</strong> <span id="narrationText"></span></div>
      <div class="legend"><b style="color:#38bdf8;">╌▶</b>pass &nbsp;<b style="color:#ef4444;">╌▶</b>shot &nbsp;<b style="color:#34d399;">╌▶</b>attacking run &nbsp;<b style="color:#fb923c;">╌▶</b>defensive movement &nbsp;<b style="color:#fbbf24;">●</b>ball carrier</div>
    </div>
    <div id="drillBadge"></div>
  </div>

<script>
  const TOKENS = __TOKENS__;
  const SINGLE = __SINGLE__;
  const INITIAL_DRILL = __DRILL__;
  const AUTOPLAY = __AUTOPLAY__;
  const HOME = __HOME__;
  const AWAY = __AWAY__;
  const COACHES = __COACHES__;

  const ROLE_W = {GK:0.05, CB:0.45, RB:0.55, LB:0.55, CDM:0.7, CM:0.8, CAM:0.9, RM:0.9, LM:0.9, RW:1, LW:1, ST:1, SUB:0.6};
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const dirOf = team => team === "HOME" ? 1 : -1;
  const nameOf = {HOME: HOME.name, AWAY: AWAY.name};

  const DRILLS = {
    build: {label: "⚡ Build-up Press", frames: [
      {poss:"HOME", carrier:"GK", shift:0, defShift:4, press:0,
       runs:[{roles:["CB"],dx:2,in:-6},{roles:["RB","LB"],dx:8,in:-4}],
       text:"{carrier} starts the build-up; {atk}'s centre-backs split and the full-backs push wide to create a back-line platform."},
      {poss:"HOME", carrier:"CDM|CM:0", shift:14, defShift:6, press:1,
       runs:[{roles:["RW","LW","RM","LM"],dx:8,in:6},{roles:["ST"],dx:6},{roles:["CAM"],dx:6}],
       text:"{carrier} receives between the lines and breaks {def}'s first line with a vertical pass while the wingers move inside to offer angles."},
      {poss:"HOME", carrier:"RW|RM|CM:1", shift:26, defShift:0, press:2,
       runs:[{roles:["ST"],dx:14},{roles:["LW","LM"],dx:14,in:16},{roles:["CM","CAM"],dx:10}],
       text:"{carrier} gets on the ball in space; the striker attacks the near post and the far-side winger arrives late at the back post."},
      {poss:"HOME", carrier:"ST", shift:30, defShift:-4, press:1, goal:true,
       runs:[{roles:["ST"],dx:18},{roles:["LW","LM","RW","RM"],dx:6,in:10}],
       text:"{carrier} finishes the move for {atk} with a first-time shot on goal!"}
    ]},
    breakblock: {label: "🧱 Break Low Block", frames: [
      {poss:"HOME", carrier:"CB:0", shift:18, defShift:-8, press:0,
       runs:[{roles:["RB","LB"],dx:12,in:-8},{roles:["CDM"],dx:2}],
       text:"{atk} take a high, patient base. {carrier} circulates the ball while {def} drop into a compact block with narrow spaces."},
      {poss:"HOME", carrier:"CDM|CM:0", shift:26, defShift:-10, press:1,
       runs:[{roles:["RB","LB"],dx:18,in:-10},{roles:["ST"],dx:6}],
       text:"Full-backs hold the width so the block must stretch. {carrier} switches play quickly to drag {def} side to side."},
      {poss:"HOME", carrier:"CM:1|CAM", shift:32, defShift:-12, press:1,
       runs:[{roles:["RW","LW","RM","LM"],dx:14,in:14},{roles:["ST"],dx:12},{roles:["CM","CAM"],dx:10}],
       text:"Wingers tuck into the half-spaces. {carrier} finds the third-man runner between {def}'s lines."},
      {poss:"HOME", carrier:"LW|LM|ST", shift:34, defShift:-12, press:2, goal:true,
       runs:[{roles:["LW","LM"],dx:20,in:-10},{roles:["ST"],dx:20},{roles:["RW","RM"],dx:16,in:14}],
       text:"A cutback to the penalty spot: {carrier} arrives unmarked and shoots for {atk}!"}
    ]},
    counter: {label: "🚀 Counter Attack", frames: [
      {poss:"AWAY", carrier:"CM:0", shift:18, defShift:-4, press:1,
       text:"{def} sit compact and invite pressure while {atk} commit players forward, setting the trap."},
      {poss:"HOME", carrier:"CDM|CM:0", shift:8, defShift:14, press:0,
       runs:[{roles:["RW","LW","RM","LM"],dx:18,in:-4},{roles:["ST"],dx:16}],
       text:"{carrier} wins the ball and releases it immediately; wingers sprint into the space behind {def}'s advanced full-backs."},
      {poss:"HOME", carrier:"RW|RM|ST", shift:24, defShift:4, press:2,
       runs:[{roles:["ST"],dx:22},{roles:["LW","LM"],dx:20,in:14},{roles:["CM","CAM"],dx:14}],
       text:"{carrier} drives at the retreating back line with runners on both sides: a numerical overload in transition."},
      {poss:"HOME", carrier:"ST", shift:30, defShift:-2, press:1, goal:true,
       runs:[{roles:["ST"],dx:24}],
       text:"{carrier} gets one-on-one and finishes the counter for {atk}!"}
    ]},
    block: {label: "🛡️ Low Block", frames: [
      {poss:"AWAY", carrier:"CB:0", shift:14, defShift:-6, press:0,
       text:"{def} drop into a low block: two compact banks with short distances, while {atk} circulate possession."},
      {poss:"AWAY", carrier:"CM:0", shift:26, defShift:-8, press:1,
       text:"The block shifts laterally as a unit; the nearest player closes {carrier} down and the rest cover passing lanes."},
      {poss:"AWAY", carrier:"RW|RM", shift:34, defShift:-10, press:2,
       runs:[{roles:["ST"],dx:12}],
       text:"{carrier} runs into a crowded area: {def} double up on the wide threat and keep the centre closed."},
      {poss:"HOME", carrier:"CB:0", shift:2, defShift:18, press:0,
       text:"{carrier} wins the first contact and clears; {atk} stay organised, ready to spring forward on the break."}
    ]},
    gegen: {label: "🔥 Gegenpress Trap", frames: [
      {poss:"HOME", carrier:"CM:0", shift:20, defShift:4, press:0,
       text:"{atk} camp in {def}'s half with a high line and midfielders close together, ready to counter-press if the ball is lost."},
      {poss:"AWAY", carrier:"CM:0", shift:2, defShift:22, press:3,
       text:"The ball is lost! {def} swarm {carrier} within three seconds: the nearest three close him down and cut the short outlets."},
      {poss:"HOME", carrier:"CM:1|CAM", shift:28, defShift:6, press:0,
       runs:[{roles:["ST","RW","LW"],dx:10}],
       text:"{carrier} wins the ball back high up the pitch and the forwards are already running at goal."},
      {poss:"HOME", carrier:"ST", shift:32, defShift:-2, press:0, goal:true,
       runs:[{roles:["ST"],dx:18}],
       text:"Turnover converted: {carrier} shoots straight away before {def} can reorganise!"}
    ]},
    flank: {label: "⚡ Flank Overload", frames: [
      {poss:"HOME", carrier:"CM:1|CM", shift:12, defShift:2, press:1,
       runs:[{roles:["LW","LM"],dx:8},{roles:["LB"],dx:12}],
       text:"{atk} shift the ball to the left to overload the flank; {carrier} draws the first press."},
      {poss:"HOME", carrier:"LW|LM", shift:22, defShift:0, press:2,
       runs:[{roles:["LB"],dx:20},{roles:["CM"],dx:14},{roles:["ST"],dx:10}],
       text:"{carrier} combines with the overlapping full-back in quick triangles, pulling {def} out of shape."},
      {poss:"HOME", carrier:"LB", shift:26, defShift:-2, press:2,
       runs:[{roles:["LB"],dx:28},{roles:["ST"],dx:16},{roles:["RW","RM"],dx:18,in:12},{roles:["CM"],dx:14}],
       text:"{carrier} reaches the byline while the striker and far-side winger attack the box."},
      {poss:"HOME", carrier:"ST|CAM", shift:30, defShift:-4, press:1, goal:true,
       runs:[{roles:["ST"],dx:20},{roles:["CAM"],dx:16}],
       text:"A lethal cutback finds {carrier} on the penalty spot, and {atk} score!"}
    ]},
    restdef: {label: "🛡️ Rest Defense", frames: [
      {poss:"HOME", carrier:"CM:0", shift:20, defShift:4, press:0,
       runs:[{roles:["CB"],dx:-6},{roles:["CDM"],dx:-4}],
       text:"{atk} attack, but the centre-backs and holding midfielder stay deep: three players always behind the ball."},
      {poss:"AWAY", carrier:"CM:0", shift:8, defShift:14, press:2,
       runs:[{team:"DEF", roles:["CB","CDM"],dx:-10}],
       text:"Turnover! {atk} break at speed, but {def}'s rest-defense shape meets them with a tactical delay from {carrier}'s direct opponent."},
      {poss:"HOME", carrier:"CB:0", shift:8, defShift:0, press:0,
       text:"The break is slowed, {carrier} wins the ball and {atk} reset their shape."}
    ]}
  };

  const wrap = document.getElementById("pitchWrap");
  const canvas = document.getElementById("drawCanvas");
  const ctx = canvas.getContext("2d");

  document.getElementById("hHome").textContent = "🏠 " + HOME.name + " (" + HOME.form + ")";
  document.getElementById("hHome").style.color = HOME.color;
  document.getElementById("hAway").textContent = SINGLE ? "" : "✈️ " + AWAY.name + " (" + AWAY.form + ")";
  document.getElementById("hAway").style.color = AWAY.color;

  const state = TOKENS.map(t => Object.assign({}, t, {cx:t.bx, cy:t.by, px:t.bx, py:t.by, tx:t.bx, ty:t.by}));
  const els = {};
  state.forEach(t => {
    const el = document.createElement("div");
    el.className = "token";
    const dot = document.createElement("div");
    dot.className = "dot";
    dot.style.background = t.color;
    const num = document.createElement("span");
    num.className = "jnum";
    num.textContent = t.jersey;
    if (t.img) {
      const im = document.createElement("img");
      im.alt = t.name;
      im.referrerPolicy = "no-referrer";
      let triedFb = false;
      im.onerror = () => {
        if (!triedFb && t.fb) { triedFb = true; im.src = t.fb; }
        else { im.remove(); num.className = "jnum"; }
      };
      im.src = t.img;
      dot.appendChild(im);
      num.className = "jnum badge";
    }
    dot.appendChild(num);
    const nm = document.createElement("div"); nm.className = "tag-name"; nm.textContent = t.name;
    const rl = document.createElement("div"); rl.className = "tag-role"; rl.textContent = t.role;
    el.appendChild(dot); el.appendChild(nm); el.appendChild(rl);
    dot.style.setProperty("--ring", t.color + "66");
    const tip = document.createElement("div");
    tip.className = "tip" + (t.by < 35 ? " below" : "");
    tip.innerHTML = "<b></b><br><span></span>";
    tip.querySelector("b").textContent = t.full_name;
    tip.querySelector("span").textContent = "#" + t.jersey + " • " + t.role + (t.age ? " • Age " + t.age : "");
    el.appendChild(tip);
    wrap.appendChild(el);
    els[t.id] = el;
  });
  const ballEl = document.createElement("div");
  ballEl.className = "ball-token";
  ballEl.textContent = "⚽";
  wrap.appendChild(ballEl);

  function addCoach(side, c, color, x, y) {
    if (!c) return;
    const el = document.createElement("div");
    el.className = "token coach";
    el.style.left = x + "%"; el.style.top = y + "%";
    const dot = document.createElement("div");
    dot.className = "dot"; dot.style.background = color;
    const im = document.createElement("img");
    im.alt = c.name; im.referrerPolicy = "no-referrer";
    let triedFb = false;
    im.onerror = () => { if (!triedFb && c.fb) { triedFb = true; im.src = c.fb; } else { im.remove(); } };
    im.src = c.img;
    dot.appendChild(im);
    const nm = document.createElement("div"); nm.className = "tag-name"; nm.textContent = c.name;
    const rl = document.createElement("div"); rl.className = "tag-role"; rl.textContent = "🧑‍🏫 COACH";
    el.appendChild(dot); el.appendChild(nm); el.appendChild(rl);
    el.title = c.name + " (Head Coach — " + (side === "HOME" ? HOME.name : AWAY.name) + ")";
    wrap.appendChild(el);
  }
  addCoach("HOME", COACHES.HOME, "#b45309", 44, 88);
  if (!SINGLE) addCoach("AWAY", COACHES.AWAY, "#b45309", 56, 12);

  let drillKey = DRILLS[INITIAL_DRILL] ? INITIAL_DRILL : "build";
  let fi = 0, playing = false, timer = null;
  let ball = {x:50, y:50}, prevBall = {x:50, y:50};
  let viz = {passes:[], runs:[]};
  let carrierId = null;

  function placeAll() {
    state.forEach(t => { const el = els[t.id]; el.style.left = t.cx + "%"; el.style.top = t.cy + "%"; });
    ballEl.style.left = ball.x + "%"; ballEl.style.top = ball.y + "%";
  }

  function pick(team, spec) {
    const parts = spec.split(":");
    const idx = parts.length > 1 ? parseInt(parts[1], 10) : 0;
    const roles = parts[0].split("|");
    let fallback = null;
    for (const r of roles) {
      const list = state.filter(t => t.team === team && t.role === r);
      if (list.length > idx) return list[idx];
      if (!fallback && list.length) fallback = list[0];
    }
    return fallback;
  }

  function fmt(text, poss, carrier) {
    const other = poss === "HOME" ? "AWAY" : "HOME";
    return text.replace(/\\{atk\\}/g, nameOf[poss]).replace(/\\{def\\}/g, nameOf[other])
               .replace(/\\{carrier\\}/g, carrier ? carrier.name : "the player on the ball");
  }

  function applyFrame(i) {
    const D = DRILLS[drillKey];
    const fr = D.frames[i];
    const poss = fr.poss, other = poss === "HOME" ? "AWAY" : "HOME";
    const k = SINGLE ? 0.55 : 1;
    state.forEach(t => { t.px = t.cx; t.py = t.cy; });

    state.forEach(t => {
      const w = ROLE_W[t.role] !== undefined ? ROLE_W[t.role] : 0.7;
      const sh = (t.team === poss ? (fr.shift || 0) : (fr.defShift || 0)) * w * k;
      t.tx = t.bx + dirOf(t.team) * sh;
      t.ty = t.by;
    });

    (fr.runs || []).forEach(r => {
      const team = r.team === "DEF" ? other : poss;
      state.forEach(t => {
        if (t.team === team && r.roles.indexOf(t.role) >= 0) {
          t.tx += dirOf(t.team) * (r.dx || 0) * k;
          t.ty += Math.sign(50 - t.ty) * (r.in || 0);
        }
      });
    });

    const car = pick(poss, fr.carrier);
    prevBall = {x: ball.x, y: ball.y};
    if (car) { ball.x = car.tx + (poss === "HOME" ? 1.8 : -1.8); ball.y = car.ty; }
    const carPos = car ? {x: car.tx, y: car.ty} : {x: ball.x, y: ball.y};
    if (fr.goal) {
      ball.x = poss === "HOME" ? 96.5 : 3.5;
      ball.y = 50 + (carPos.y - 50) * 0.25;
    }

    state.forEach(t => {
      if (car && t.id === car.id) return;
      const lat = t.role === "GK" ? 0.08 : (t.team === poss ? 0.12 : 0.3);
      t.ty += (ball.y - t.ty) * lat;
    });

    const press = fr.press || 0;
    if (press > 0) {
      state.filter(t => t.team === other && t.role !== "GK")
        .map(t => ({t:t, d:Math.hypot(t.tx - carPos.x, t.ty - carPos.y)}))
        .sort((a, b) => a.d - b.d).slice(0, press)
        .forEach(o => { o.t.tx += (carPos.x - o.t.tx) * 0.8; o.t.ty += (carPos.y - o.t.ty) * 0.8; });
    }

    state.forEach(t => {
      if (t.role === "GK") {
        t.tx = t.team === "HOME" ? clamp(t.tx, 4, 16) : clamp(t.tx, 84, 96);
      } else {
        t.tx = clamp(t.tx, 5, 95);
      }
      t.ty = clamp(t.ty, 7, 93);
      t.cx = t.tx; t.cy = t.ty;
    });

    viz = {passes:[], runs:[]};
    if (fr.goal) {
      if (Math.hypot(prevBall.x - carPos.x, prevBall.y - carPos.y) > 2)
        viz.passes.push({a:prevBall, b:carPos, c:"#38bdf8"});
      viz.passes.push({a:carPos, b:{x:ball.x, y:ball.y}, c:"#ef4444"});
    } else if (Math.hypot(prevBall.x - ball.x, prevBall.y - ball.y) > 2) {
      viz.passes.push({a:prevBall, b:{x:ball.x, y:ball.y}, c:"#38bdf8"});
    }
    state.forEach(t => {
      if (car && t.id === car.id) return;
      if (Math.hypot(t.cx - t.px, t.cy - t.py) > 3)
        viz.runs.push({a:{x:t.px, y:t.py}, b:{x:t.cx, y:t.cy}, c: t.team === poss ? "rgba(52,211,153,0.9)" : "rgba(251,146,60,0.9)"});
    });

    if (carrierId && els[carrierId]) els[carrierId].classList.remove("carrier");
    carrierId = car ? car.id : null;
    if (car) els[car.id].classList.add("carrier");

    placeAll();
    draw();
    document.getElementById("narrationText").textContent = fmt(fr.text, poss, car);
    document.getElementById("possPill").textContent = "⚽ " + nameOf[poss] + " in possession";
    document.getElementById("phaseTxt").textContent = "Phase " + (i + 1) + " / " + D.frames.length;
    document.getElementById("drillBadge").textContent = "Drill: " + D.label;
    renderDots();
  }

  function arrow(a, b, color, width, dash) {
    const x1 = a.x / 100 * canvas.width, y1 = a.y / 100 * canvas.height;
    const x2 = b.x / 100 * canvas.width, y2 = b.y / 100 * canvas.height;
    ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = width;
    ctx.setLineDash(dash);
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    ctx.setLineDash([]);
    const ang = Math.atan2(y2 - y1, x2 - x1);
    ctx.beginPath();
    ctx.moveTo(x2, y2);
    ctx.lineTo(x2 - 9 * Math.cos(ang - 0.4), y2 - 9 * Math.sin(ang - 0.4));
    ctx.lineTo(x2 - 9 * Math.cos(ang + 0.4), y2 - 9 * Math.sin(ang + 0.4));
    ctx.closePath(); ctx.fill();
  }

  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    viz.runs.forEach(r => arrow(r.a, r.b, r.c, 1.8, [4, 4]));
    viz.passes.forEach(p => arrow(p.a, p.b, p.c, 2.8, [8, 5]));
  }

  function resizeCanvas() {
    canvas.width = wrap.clientWidth; canvas.height = wrap.clientHeight; draw();
  }
  if (window.ResizeObserver) new ResizeObserver(resizeCanvas).observe(wrap);
  window.addEventListener("resize", resizeCanvas);

  function renderDots() {
    const n = DRILLS[drillKey].frames.length;
    const box = document.getElementById("dots");
    box.innerHTML = "";
    for (let i = 0; i < n; i++) { const d = document.createElement("i"); if (i === fi) d.className = "on"; box.appendChild(d); }
  }

  function setDrill(key) {
    drillKey = key; fi = 0;
    state.forEach(t => { t.cx = t.bx; t.cy = t.by; });
    ball = {x:50, y:50};
    document.querySelectorAll("#drillBtns .t-btn").forEach(b => b.classList.toggle("active", b.dataset.drill === key));
    placeAll();
    setTimeout(() => applyFrame(0), 150);
  }

  function step(delta) {
    const n = DRILLS[drillKey].frames.length;
    fi = (fi + delta + n) % n;
    applyFrame(fi);
  }

  function togglePlay() {
    const btn = document.getElementById("playBtn");
    if (playing) { playing = false; clearInterval(timer); btn.textContent = "▶ Play Animation"; return; }
    playing = true; btn.textContent = "⏸ Pause";
    timer = setInterval(() => step(1), 3400);
  }

  Object.keys(DRILLS).forEach(key => {
    const b = document.createElement("button");
    b.className = "t-btn"; b.dataset.drill = key; b.textContent = DRILLS[key].label;
    b.addEventListener("click", () => setDrill(key));
    document.getElementById("drillBtns").appendChild(b);
  });
  document.getElementById("prevBtn").addEventListener("click", () => step(-1));
  document.getElementById("nextBtn").addEventListener("click", () => step(1));
  document.getElementById("playBtn").addEventListener("click", togglePlay);

  placeAll();
  resizeCanvas();
  setDrill(drillKey);
  if (AUTOPLAY) setTimeout(togglePlay, 600);
</script>
</body>
</html>
"""


def render_interactive_tactical_director(
    home_name: str, home_form: str, home_color: str, home_players: list,
    away_name: str, away_form: str, away_color: str, away_players: list,
    formations_dict: dict, single_team_mode: bool = False, opp_label: str = "",
    ai_animation_mode: bool = False, compact_mode: bool = False,
    initial_drill: str = "build", autoplay: bool = False,
    home_coach: dict = None, away_coach: dict = None,
):
    try:
        home_coach = home_coach or get_team_media(home_name)["coach"]
        if not single_team_mode:
            away_coach = away_coach or get_team_media(away_name)["coach"]
    except Exception:
        pass

    def _coach_payload(c):
        c = c or {}
        nm = c.get("name") or "Head Coach"
        fb = svg_jersey_avatar(nm, "#b45309")
        return {"name": nm, "img": c.get("img") or fb, "fb": fb}

    home_form = safe_formation(formations_dict, home_form)
    away_form = safe_formation(formations_dict, away_form)
    tokens = []

    h_slots = formations_dict[home_form]
    home_xi, _ = select_starting_xi(home_players, h_slots)
    for idx, (base_x, base_y, role) in enumerate(h_slots):
        p = home_xi[idx]
        if single_team_mode:
            x_pct = 6.0 if role == "GK" else round(6 + (base_x / 100.0) * 88, 1)
        else:
            x_pct = 7.0 if role == "GK" else round(8 + (base_x / 100.0) * 38, 1)
        y_pct = 50.0 if role == "GK" else float(base_y)
        tokens.append({
            "id": f"home_{idx}", "team": "HOME", "name": p["name"].split()[-1], "full_name": p["name"],
            "role": role, "jersey": str(p.get("jersey") or idx + 1), "color": home_color,
            "img": p.get("img") or svg_jersey_avatar(p["name"], home_color), "fb": svg_jersey_avatar(p["name"], home_color), "age": p.get("age", ""), "bx": x_pct, "by": y_pct,
        })

    if not single_team_mode:
        a_slots = formations_dict[away_form]
        away_xi, _ = select_starting_xi(away_players, a_slots)
        for idx, (base_x, base_y, role) in enumerate(a_slots):
            p = away_xi[idx]
            x_pct = 93.0 if role == "GK" else round(92 - (base_x / 100.0) * 38, 1)
            y_pct = 50.0 if role == "GK" else float(100 - base_y)
            tokens.append({
                "id": f"away_{idx}", "team": "AWAY", "name": p["name"].split()[-1], "full_name": p["name"],
                "role": role, "jersey": str(p.get("jersey") or idx + 1), "color": away_color,
                "img": p.get("img") or svg_jersey_avatar(p["name"], away_color), "fb": svg_jersey_avatar(p["name"], away_color), "age": p.get("age", ""), "bx": x_pct, "by": y_pct,
            })

    height_val = 320 if compact_mode else 460
    safe_json = lambda obj: json.dumps(obj).replace("</", "<\\/")
    board_html = (
        TACTICAL_BOARD_TEMPLATE
        .replace("__HEIGHT__", str(height_val))
        .replace("__TOKENS__", safe_json(tokens))
        .replace("__SINGLE__", "true" if single_team_mode else "false")
        .replace("__DRILL__", safe_json(initial_drill))
        .replace("__AUTOPLAY__", "true" if autoplay else "false")
        .replace("__HOME__", safe_json({"name": home_name, "form": home_form, "color": home_color}))
        .replace("__AWAY__", safe_json({"name": away_name, "form": away_form, "color": away_color}))
        .replace("__COACHES__", safe_json({"HOME": _coach_payload(home_coach), "AWAY": None if single_team_mode else _coach_payload(away_coach)}))
    )
    components.html(board_html, height=height_val + 215)


# =====================================================================
# SQUAD / COACH HTML
# =====================================================================
def _player_card(p: dict, role: str = "") -> str:
    badge = f'<span class="role-badge">{esc(role)}</span>' if role else ""
    return (
        f'<div class="player-card">{badge}<span class="jersey-pill">#{esc(str(p.get("jersey", "")))}</span>'
        f'{img_tag(p.get("img", ""), "player-img", p["name"])}'
        f'<div class="p-name">{esc(p["name"])}</div><div class="p-pos">{esc(str(p.get("pos", "")))}</div>'
        f'<div class="p-age">Age {esc(str(p.get("age", "")))} • Fit {p.get("fitness", 88)}%</div></div>'
    )


def _coach_card(club: str, coach: dict, badge_url: str = "") -> str:
    badge = f'<img src="{esc(badge_url, quote=True)}" style="width:18px;height:18px;object-fit:contain;vertical-align:middle;margin-right:4px;" />' if badge_url else ""
    return _flat(f"""
    <div class="player-card coach-card"><span class="role-badge">COACH</span>
      {img_tag(coach.get("img", ""), "player-img", coach["name"], "#b45309")}
      <div class="p-name">{esc(coach["name"])}</div>
      <div class="p-pos">{badge}{esc(club)}</div>
      <div class="p-age">Head Coach</div></div>
    """)


def squad_window_html(team: str, media: dict, color: str, formation_key: str, formations: dict, n: int = 11) -> str:
    fk = safe_formation(formations, formation_key)
    slots = formations[fk][:n]
    xi, bench = select_starting_xi(media["players"], slots)
    xi_cards = "".join(_player_card(p, slots[i][2]) for i, p in enumerate(xi))
    bench_cards = "".join(_player_card(p) for p in bench)
    coach = media["coach"]
    bench_block = (
        f'<div class="sec-label">🪑 Substitutes &amp; Reserves ({len(bench)})</div><div class="roster-grid">{bench_cards}</div>'
        if bench else ""
    )
    return _flat(f"""
    <div class="squad-window">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.75rem;">
        <strong style="color:{esc(color)};">{esc(team)} — Manager &amp; Squad</strong>
        <span style="font-size:0.75rem;color:#94a3b8;">{len(media['players'])} Players • {esc(fk)}</span>
      </div>
      <div class="coach-banner">
        {img_tag(coach['img'], 'coach-avatar', coach['name'], '#b45309')}
        <div>
          <div style="font-size:0.7rem;text-transform:uppercase;color:#f59e0b;font-weight:800;">Head Coach</div>
          <div style="font-weight:800;font-size:1.05rem;color:#fff;">{esc(coach['name'])}</div>
        </div>
      </div>
      <div class="sec-label">📋 Starting XI ({esc(fk)})</div>
      <div class="roster-grid xi">{xi_cards}</div>
      {bench_block}
    </div>
    """)


def h2h_cards_html(matches: list, compact: bool = False) -> str:
    out = []
    for m in matches:
        if compact:
            out.append(_flat(f"""<div class="h2h-match-card"><div><strong>{esc(m['comp'])}</strong> ({esc(m['date'])})</div>
              <div>Score: <span style="color:#34d399;font-weight:700;">{esc(m['score'])}</span></div>
              <div>⭐ MOTM: <strong>{esc(m['mom'])}</strong></div></div>"""))
        else:
            out.append(_flat(f"""<div class="h2h-match-card"><div><strong>{esc(m['comp'])}</strong> • {esc(m['date'])} @ {esc(m['venue'])}</div>
              <div><span style="background:rgba(56,189,248,0.2);color:#38bdf8;padding:2px 8px;border-radius:6px;font-weight:800;">{esc(m['score'])}</span></div>
              <div style="color:#94a3b8;font-size:0.82rem;">⭐ MOTM: <strong>{esc(m['mom'])}</strong></div></div>"""))
    return "".join(out)


def render_inline_squad_editor(
    home_team: str, away_team: str,
    home_media: dict, away_media: dict,
    home_color: str, away_color: str,
    home_form: str, away_form: str,
    formations_map: dict, max_p: int = 11,
    key_prefix: str = "cb"
):
    with st.expander("✏️ Customize Starting 11 & Player Feature Sliders", expanded=True):
        edit_side = st.radio("Select Team Roster to Customize", [home_team, away_team], horizontal=True, key=f"{key_prefix}_edit_side")
        target_media = home_media if edit_side == home_team else away_media
        target_color = home_color if edit_side == home_team else away_color
        target_form = home_form if edit_side == home_team else away_form
        slots = formations_map[safe_formation(formations_map, target_form)][:max_p]
        xi_list, bench_list = select_starting_xi(target_media["players"], slots)

        updated_list = []
        for idx in range(max_p):
            curr_p = xi_list[idx]
            st.markdown(f"**Slot {idx+1}: {slots[idx][2]}**")
            c0, c1, c2, c3, c4 = st.columns([1, 3, 2, 1, 1])
            with c0:
                st.markdown(img_tag(curr_p.get("img", ""), "editor-thumb", curr_p["name"], target_color), unsafe_allow_html=True)
            with c1:
                p_n = st.text_input("Player Name", value=curr_p["name"], key=f"{key_prefix}_n_{edit_side}_{idx}")
            with c2:
                p_p = st.text_input("Role / Position", value=curr_p["pos"], key=f"{key_prefix}_p_{edit_side}_{idx}")
            with c3:
                p_j = st.text_input("Jersey #", value=str(curr_p["jersey"]), key=f"{key_prefix}_j_{edit_side}_{idx}")
            with c4:
                p_age = st.number_input("Age", min_value=15, max_value=45, value=int(curr_p.get("age", 24)), key=f"{key_prefix}_age_{edit_side}_{idx}")

            p_up = st.file_uploader("📷 Player photo (optional)", type=["png", "jpg", "jpeg"], key=f"{key_prefix}_img_{edit_side}_{idx}")

            s1, s2, s3 = st.columns(3)
            with s1:
                p_fit = st.slider("⚡ Fitness (%)", 0, 100, int(curr_p.get("fitness", 88)), key=f"{key_prefix}_fit_{edit_side}_{idx}")
            with s2:
                p_pas = st.slider("🎯 Passing (%)", 0, 100, int(curr_p.get("passing", 90)), key=f"{key_prefix}_pas_{edit_side}_{idx}")
            with s3:
                p_due = st.slider("🛡️ Duels (%)", 0, 100, int(curr_p.get("duels", 84)), key=f"{key_prefix}_due_{edit_side}_{idx}")

            st.markdown("<hr style='margin:0.4rem 0;border-color:rgba(255,255,255,0.08);' />", unsafe_allow_html=True)

            if p_up:
                p_img = uploaded_file_to_data_uri(p_up)
            else:
                p_img = curr_p["img"] if p_n == curr_p["name"] else svg_jersey_avatar(p_n, target_color)
            updated_list.append({
                **curr_p,
                "name": p_n, "pos": p_p, "jersey": p_j, "age": p_age, "img": p_img,
                "fitness": p_fit, "passing": p_pas, "duels": p_due
            })

        if st.button("💾 Apply Custom Starting 11 & Player Ratings", use_container_width=True, key=f"{key_prefix}_save_btn"):
            st.session_state.custom_rosters[edit_side] = updated_list + bench_list
            st.success(f"Saved custom Starting 11 & player ratings for {edit_side}!")
            st.rerun()


# =====================================================================
# LOAD MODEL BUNDLE & SESSION STATE
# =====================================================================
bundle = load_bundle()
model = bundle["model"]
feature_cols = bundle["feature_cols"]
league_profiles = bundle["league_profiles"]
available_leagues = bundle["leagues"]

DIRECTORY_VIEW = "🌍 League Players & Coaches Directory"

UCL_CLUBS = {
    "Real Madrid": "esp.1", "Paris Saint-Germain F.C.": "fra.1", "FC Bayern Munich": "ger.1",
    "FC Barcelona": "esp.1", "Arsenal": "eng.1", "Manchester City F.C.": "eng.1",
    "Inter Milan": "ita.1", "Liverpool F.C.": "eng.1", "Chelsea": "eng.1",
    "Tottenham Hotspur": "eng.1", "Newcastle United": "eng.1", "Aston Villa": "eng.1",
    "Atlético Madrid": "esp.1", "Borussia Dortmund": "ger.1", "Bayer Leverkusen": "ger.1",
    "AC Milan": "ita.1", "Juventus": "ita.1", "Napoli": "ita.1", "Atalanta": "ita.1",
    "Marseille": "fra.1", "Monaco": "fra.1", "Benfica": "por.1", "Sporting CP": "por.1",
    "Ajax": "ned.1", "PSV Eindhoven": "ned.1",
}
CLUB_SLUGS = {**UCL_CLUBS, "Bengaluru FC": "ind.1", "Kerala Blasters": "ind.1"}

NAV_OPTIONS = [
    "🏠 Home Studio",
    DIRECTORY_VIEW,
    "🤖 AI Tactical Chatbot & Advisor",
    "⚽ Playing 11 & Player Bio Hub",
    "🎬 Animation & Custom Tactics",
]

if "current_view" not in st.session_state:
    st.session_state.current_view = "🏠 Home Studio"
if "custom_rosters" not in st.session_state:
    st.session_state.custom_rosters = {}
if "custom_coaches" not in st.session_state:
    st.session_state.custom_coaches = {}
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {"role": "assistant", "content": "Hello! I'm your PitchPulse AI Tactical Advisor. Switch between Professional Mode and Custom Mode above, customize your Starting 11 with player sliders, then ask me anything — every answer comes with a live tactical animation on the pitch."}
    ]


def find_team_league(t_name: str) -> str:
    for lg, profs in league_profiles.items():
        if t_name in profs:
            return lg
    return "Premier League (England)"


def all_clubs_list() -> list:
    return sorted(
        list({club for profs in league_profiles.values() for club in profs.keys()})
        + ["Bengaluru FC", "Kerala Blasters", "Inter Milan", "Paris Saint-Germain F.C."]
    )


def get_team_media(team: str, league: str = None, coach: str = "", slug: str = "") -> dict:
    custom_coach = coach or st.session_state.custom_coaches.get(team, {}).get("name", "")
    if not slug and team not in {c for profs in league_profiles.values() for c in profs}:
        slug = CLUB_SLUGS.get(team, "")
    media = dict(fetch_full_squad_and_media_v2(team, league or find_team_league(team), custom_coach=custom_coach, slug_override=slug))
    if team in st.session_state.custom_rosters:
        media["players"] = st.session_state.custom_rosters[team]
    if team in st.session_state.custom_coaches:
        cc = st.session_state.custom_coaches[team]
        media["coach"] = {"name": cc.get("name") or media["coach"]["name"], "role": "Head Coach", "img": cc.get("img") or media["coach"]["img"]}
    return media


# =====================================================================
# LEAGUE DIRECTORY HELPERS
# =====================================================================
def load_league_directory(league: str, clubs: list) -> dict:
    directory = {}
    prog = st.progress(0.0, text="Loading squads…")
    for i, club in enumerate(clubs):
        prog.progress(i / max(len(clubs), 1), text=f"Loading {club} ({i + 1}/{len(clubs)})…")
        try:
            directory[club] = get_team_media(club, league=league)
        except Exception:
            directory[club] = None
    prog.empty()
    return directory


def directory_dataframe(league: str, directory: dict) -> pd.DataFrame:
    rows = []
    for club, media in directory.items():
        if not media:
            continue
        c = media["coach"]
        c_img = c.get("img", "")
        rows.append({
            "League": league, "Club": club, "Type": "Coach", "Name": c["name"],
            "Position": "Head Coach", "Jersey": "", "Age": "",
            "Image URL": "" if str(c_img).startswith("data:") else c_img,
        })
        for p in media["players"]:
            p_img = p.get("img", "")
            rows.append({
                "League": league, "Club": club, "Type": "Player", "Name": p["name"],
                "Position": p.get("pos", ""), "Jersey": p.get("jersey", ""), "Age": p.get("age", ""),
                "Image URL": "" if str(p_img).startswith("data:") else p_img,
            })
    return pd.DataFrame(rows)


# =====================================================================
# AI TACTICAL KNOWLEDGE BASE
# =====================================================================
TACTIC_KB = {
    "breakblock": {
        "icon": "🧱", "title": "Breaking Down a Low Block",
        "keywords": ["break a low block", "break down", "low block", "park the bus", "deep block", "compact defence", "compact defense",
                     "unlock", "crack", "stubborn defence", "stubborn defense", "parked bus"],
        "summary": "Against a deep, compact block you need width, patience and quick switches. Stretch the block horizontally, then attack the half-spaces and arrive late into the box for cutbacks.",
        "principles": ["Rotate to an asymmetric 3-2-5 in possession — full-backs high and wide.",
                       "Switch play fast to drag the block side to side and open gaps.",
                       "Occupy the half-spaces with inverted wingers; use third-man combinations.",
                       "Keep two players on the edge of the box for second balls and rebounds."],
        "watch": ["Over-crossing into a packed box — prefer cutbacks and low crosses.",
                  "Losing the ball centrally with no rest defense against the break.",
                  "Predictable slow circulation — vary tempo with sudden one-twos."],
        "roles": [(("CDM", "CM"), "Sets the tempo and switches play quickly"),
                  (("RB", "LB"), "Holds the touchline to stretch the block"),
                  (("RW", "LW", "RM", "LM"), "Receives in the half-space and combines inside"),
                  (("ST",), "Pins the centre-backs and attacks the cutback"),],
        "tag": "Patient possession • Half-spaces • Cutbacks",
    },
    "block": {
        "icon": "🛡️", "title": "Defending With a Low Block",
        "keywords": ["defend a low block", "defend with a low block", "defend deep", "low block defen", "protect lead", "sit deep",
                     "defensive block", "hold the lead", "defend low", "how to defend"],
        "summary": "A good low block is narrow, compact and disciplined: two banks of four with minimal distances, forcing the opponent wide and winning the first contact in the box.",
        "principles": ["Keep the distance between lines under ~10 metres.",
                       "Shift as a unit towards the ball side; far-side players tuck in.",
                       "Double up on the winger; protect the penalty spot at all costs.",
                       "Clear to safe zones and keep one outlet forward for the break."],
        "watch": ["Dropping so deep that long shots go unchallenged.",
                  "Gaps between full-back and centre-back when the block shifts.",
                  "Tired legs late in the match — plan substitutions."],
        "roles": [(("CB",), "Wins the first header and organises the line"),
                  (("CDM", "CM"), "Screens the zone in front of the back four"),
                  (("RB", "LB"), "Doubles up on the winger and tracks overlaps"),
                  (("ST",), "Stays high as the outlet for the counter")],
        "tag": "Compact • Narrow • Disciplined",
    },
    "counter": {
        "icon": "🚀", "title": "Lightning Counter-Attack",
        "keywords": ["counter attack", "counter-attack", "counterattack", "counter", "fast break", "transition", "break quickly",
                     "direct play", "quick break"],
        "summary": "Win the ball, play forward in the first two seconds and send runners behind the full-backs. Numbers and speed in the first 8 seconds decide the move.",
        "principles": ["Sit compact and invite pressure to leave space behind the opponent's line.",
                       "First pass forward — to the free runner, not backwards.",
                       "Wingers sprint wide, the striker attacks the channel, a midfielder trails for the cutback.",
                       "Finish within 10 seconds; if it stalls, reset the shape."],
        "watch": ["Running out of numbers — never counter with fewer than 3 players.",
                  "Slow first touch killing the transition.",
                  "Fouled-off tactical stops by the opponent — keep the ball moving."],
        "roles": [(("CDM", "CM"), "Wins the ball and releases the first pass"),
                  (("RW", "RM", "LW", "LM"), "Sprints into the space behind the full-backs"),
                  (("ST",), "Attacks the channel and finishes"),
                  (("CAM", "CM"), "Trails the play for the cutback")],
        "tag": "Speed • Directness • Overloads",
    },
    "gegen": {
        "icon": "🔥", "title": "Gegenpress Trap",
        "keywords": ["gegenpress", "gegenpressing", "counter-press", "counterpress", "counter press", "press", "pressing",
                     "high press", "win the ball back", "win it back", "trap"],
        "summary": "Trigger the press the instant the ball is lost: the nearest three players swarm the carrier, cut the short outlets and force a rushed pass for a turnover high up the pitch.",
        "principles": ["Press within 3 seconds of losing the ball.",
                       "Nearest 2–3 players close the carrier; the rest cut passing lanes.",
                       "Keep distances short between lines so every pass is contested.",
                       "If the press is broken, drop immediately to a compact mid-block."],
        "watch": ["A line that is too high without pressure on the ball — long balls get in behind.",
                  "Fitness: gegenpress costs enormous energy; rotate the front line.",
                  "Fouling in dangerous areas when arriving late."],
        "roles": [(("CM", "CAM"), "Leads the swarm around the ball carrier"),
                  (("ST",), "Cuts the passing lane to the centre-backs"),
                  (("CDM",), "Stays close behind to win the second ball"),
                  (("CB",), "Holds a high line and sweeps long balls")],
        "tag": "Intensity • Triggers • Compactness",
    },
    "build": {
        "icon": "⚡", "title": "Building Up Against a High Press",
        "keywords": ["build up", "build-up", "buildup", "play out from the back", "play out", "beat the press", "against a high press",
                     "against the press", "playing out", "progress the ball", "possession"],
        "summary": "Create a numerical advantage in the first line, pull the press out with short passes, then break it with a vertical pass to a free man between the lines.",
        "principles": ["Goalkeeper becomes the extra man; centre-backs split wide.",
                       "Pivot drops between the centre-backs to form a back three.",
                       "Wingers pin the full-backs; the free midfielder receives between the lines.",
                       "Use bounce passes to a target man and attack the space behind the press."],
        "watch": ["Forcing short passes under pressure with no angle.",
                  "Pivot being man-marked — rotate to free him.",
                  "Losing the ball in your own third with no rest defense."],
        "roles": [(("GK",), "The extra man in the first line"),
                  (("CB",), "Splits wide to open the passing angle"),
                  (("CDM", "CM"), "Breaks the first line between the lines"),
                  (("RW", "LW", "RM", "LM"), "Pins the full-back and offers an out-ball")],
        "tag": "Overload • Pivot • Vertical pass",
    },
    "flank": {
        "icon": "🎯", "title": "Flank Overload",
        "keywords": ["flank", "wide overload", "overload", "overlap", "wing play", "wingers", "cross", "crossing", "width",
                     "wide areas", "cutback"],
        "summary": "Load one side with winger, full-back and a midfielder, draw the defence across, then hit the byline for a low cutback or a switch to the free far-side winger.",
        "principles": ["Three players on one flank: winger, overlapping full-back and an interior.",
                       "Use quick triangles to pull the full-back and winger out of shape.",
                       "Striker attacks the near post; far-side winger arrives at the back post.",
                       "Always keep a switch available if the overload is stopped."],
        "watch": ["Leaving the far side empty and exposed to a counter.",
                  "Crossing early to a well-marked box.",
                  "Full-back overlapping with no cover behind."],
        "roles": [(("LW", "LM"), "Receives on the touchline and drags the full-back"),
                  (("LB",), "Overlaps for the byline cutback"),
                  (("ST",), "Attacks the near post"),
                  (("RW", "RM"), "Arrives late at the back post")],
        "tag": "Triangles • Overlaps • Cutbacks",
    },
    "restdef": {
        "icon": "🛡️", "title": "Rest Defense Against Counters",
        "keywords": ["against counter", "defend counter", "defend against counter", "rest defence", "rest defense", "stop counter",
                     "transition defence", "transition defense", "counter attacks"],
        "summary": "While attacking, keep at least three players behind the ball (two centre-backs and a holding midfielder) so any turnover meets an organised shape and a tactical delay.",
        "principles": ["Hold a 3+2 shape behind the ball at all times.",
                       "Nearest player delays the carrier; never dive in.",
                       "Position the holding midfielder in the central lane to block the first forward pass.",
                       "Use tactical fouls early in the transition, in non-dangerous areas."],
        "watch": ["Full-backs both attacking at the same time.",
                  "Centre-backs stepping up too high on a loss.",
                  "Losing the ball centrally rather than wide."],
        "roles": [(("CB",), "Holds the line and sweeps behind"),
                  (("CDM",), "Anchors the central zone and delays"),
                  (("CM",), "Recovers quickly and covers the half-space"),
                  (("GK",), "Starts high to sweep through-balls")],
        "tag": "3+2 shape • Delay • Tactical fouls",
    },
}

CHIPS = [
    ("🧱 Break a low block", "How do we break down a low block?"),
    ("🔥 Gegenpress trap", "How do we set a gegenpress trap?"),
    ("🚀 Counter-attack", "How do we counter attack quickly?"),
    ("⚡ Build-up vs press", "How should we build up against a high press?"),
    ("🎯 Flank overload", "How do we overload the flank?"),
    ("🛡️ Rest defense", "How do we defend against counter attacks with rest defence?"),
    ("🛡️ Defend low block", "How do we defend with a low block?"),
]


def match_tactic(query: str):
    q = query.lower()
    best_key, best_score = None, 0
    for key, kb in TACTIC_KB.items():
        score = sum(len(kw.split()) for kw in kb["keywords"] if kw in q)
        if score > best_score:
            best_key, best_score = key, score
    return (best_key, True) if best_key else ("build", False)


def detect_formation(query: str):
    m = re.search(r"\b(\d-\d-\d(?:-\d)?)\b", query)
    if not m:
        return None
    for key in FORMATIONS_11S:
        if key.startswith(m.group(1)):
            return key
    return None


def render_advisor_answer(payload: dict, autoplay: bool, as_expander: bool = False):
    kb = TACTIC_KB[payload["tactic"]]
    home, away = payload["home"], payload["away"]
    hform, aform = payload["hform"], payload["aform"]
    hcoach = payload.get("hcoach", "")
    acoach = payload.get("acoach", "")
    home_color = payload.get("hcolor", "#10b981")
    away_color = payload.get("acolor", "#0284c7")

    home_media = get_team_media(home, coach=hcoach)
    away_media = get_team_media(away, coach=acoach)

    slots = FORMATIONS_11S[hform]
    xi, _ = select_starting_xi(home_media["players"], slots)
    pairs = [(slots[i][2], xi[i]) for i in range(len(slots))]

    avg_fit = round(sum(p.get("fitness", 88) for p in xi) / max(len(xi), 1), 1)
    avg_pas = round(sum(p.get("passing", 90) for p in xi) / max(len(xi), 1), 1)
    avg_due = round(sum(p.get("duels", 84) for p in xi) / max(len(xi), 1), 1)

    role_rows = []
    used = set()
    for roles, note in kb["roles"]:
        for i, (r, p) in enumerate(pairs):
            if r in roles and i not in used:
                used.add(i)
                stats_str = f"Fit {p.get('fitness', 88)}% • Pas {p.get('passing', 90)}% • Duel {p.get('duels', 84)}%"
                role_rows.append(_flat(f"""<div class="role-row">{img_tag(p['img'], '', p['name'])}
                    <div><div class="role-name">{esc(p['name'])} <span style="color:#34d399;">· {esc(r)}</span></div>
                    <div class="role-note">{esc(note)}</div>
                    <div style="font-size:0.68rem;color:#38bdf8;font-weight:700;margin-top:2px;">{stats_str}</div></div></div>"""))
                break

    coach = home_media["coach"]
    notice = "" if payload.get("matched", True) else (
        '<div style="color:#fbbf24;font-size:0.8rem;margin-bottom:0.6rem;">💡 I couldn\'t match your question to a specific tactic, '
        'so here is a general build-up plan. Try asking about a low block, gegenpress, counter-attacks, flank overloads or rest defense.</div>'
    )
    card = _flat(f"""
    <div class="advisor-card">
      <div class="advisor-head">
        <div class="advisor-icon">{kb['icon']}</div>
        <div style="flex:1;"><div class="advisor-title">{esc(kb['title'])}</div>
          <div class="advisor-sub">{esc(home)} ({esc(hform)}) vs {esc(away)} ({esc(aform)})</div></div>
        <div style="display:flex;align-items:center;gap:0.5rem;">
          {img_tag(coach['img'], 'coach-avatar', coach['name'], '#b45309').replace('class="coach-avatar"', 'class="coach-avatar" style="width:46px;height:46px;"')}
          <div><div style="font-size:0.62rem;color:#f59e0b;font-weight:800;text-transform:uppercase;">Coach briefing</div>
          <div style="font-size:0.82rem;color:#fff;font-weight:800;">{esc(coach['name'])}</div></div>
        </div>
      </div>
      {notice}
      <span class="tag-chip">{esc(kb['tag'])}</span>
      <span class="tag-chip" style="background:rgba(16,185,129,0.18);color:#34d399;border-color:rgba(52,211,153,0.4);">Squad Avg: ⚡ {avg_fit}% Fit • 🎯 {avg_pas}% Pass • 🛡️ {avg_due}% Duels</span>
      <p class="advisor-summary">{esc(kb['summary'])}</p>
      <div class="advisor-cols">
        <div class="advisor-col"><h4>🎯 Key Principles</h4><ul>{''.join(f'<li>{esc(x)}</li>' for x in kb['principles'])}</ul></div>
        <div class="advisor-col"><h4>⚠️ Watch Out For</h4><ul>{''.join(f'<li>{esc(x)}</li>' for x in kb['watch'])}</ul></div>
      </div>
      <div class="sec-label">⭐ Key Players In This Plan ({esc(home)})</div>
      <div class="role-strip">{''.join(role_rows)}</div>
    </div>
    """)
    st.markdown(card, unsafe_allow_html=True)

    def _board():
        render_interactive_tactical_director(
            home, hform, home_color, home_media["players"],
            away, aform, away_color, away_media["players"],
            FORMATIONS_11S, single_team_mode=False, opp_label=away,
            compact_mode=False, initial_drill=payload["tactic"], autoplay=autoplay,
            home_coach=home_media["coach"], away_coach=away_media["coach"],
        )

    if as_expander:
        with st.expander("🎬 Replay tactical animation", expanded=False):
            _board()
    else:
        st.markdown("**🎬 Live tactical animation** — use ◀ ▶ to step through phases, or switch drills.")
        _board()


# =====================================================================
# SIDEBAR / NAVIGATION
# =====================================================================
st.sidebar.markdown("## ⚽ PitchPulse Studio")
nav_choice = st.sidebar.selectbox(
    "Navigation Menu",
    NAV_OPTIONS,
    index=NAV_OPTIONS.index(st.session_state.current_view),
    key="nav_radio",
)
if nav_choice != st.session_state.current_view:
    st.session_state.current_view = nav_choice
    st.rerun()

mode = st.sidebar.selectbox("Competition / Mode", available_leagues + ["🏆 UEFA Champions League (UCL Hub)", "🛠️ Custom Team Builder (Tactical Pitch)"])

synced_home, synced_away = "", ""
if mode not in ["🛠️ Custom Team Builder (Tactical Pitch)", "🏆 UEFA Champions League (UCL Hub)"]:
    league_slug_key = LEAGUE_ESPN_CONFIG.get(mode, {}).get("slug", "eng.1")
    live_fixtures = fetch_live_espn_fixtures(league_slug_key)
    if live_fixtures:
        with st.sidebar.expander("🌐 Live ESPN Match Sync", expanded=False):
            fix_labels = ["Manual Selection"] + [f["display"] for f in live_fixtures]
            selected_fix = st.selectbox("Select Active Fixture", fix_labels)
            if selected_fix != "Manual Selection":
                matched_fix = next((f for f in live_fixtures if f["display"] == selected_fix), None)
                if matched_fix:
                    clubs_in_mode = sorted(league_profiles[mode].keys())
                    synced_home = match_espn_to_club(matched_fix["home"], clubs_in_mode)
                    synced_away = match_espn_to_club(matched_fix["away"], clubs_in_mode)

# --- VIEW: LEAGUE PLAYERS & COACHES DIRECTORY ---
if st.session_state.current_view == DIRECTORY_VIEW:
    st.markdown(_flat("""
    <div class="chat-hero">
      <div class="online-pill"><span class="online-dot"></span> LIVE ESPN + WIKIPEDIA DATA</div>
      <h2>🌍 League Players &amp; Coaches Directory</h2>
      <p>Browse the photo, name, position, jersey number and age of every player and the head coach of every club in a league.</p>
    </div>
    """), unsafe_allow_html=True)

    dir_league_default = available_leagues.index(mode) if mode in available_leagues else 0
    dir_league = st.selectbox("🏆 Select League", available_leagues, index=dir_league_default, key="dir_league")
    dir_clubs = sorted(league_profiles[dir_league].keys())

    dcol1, dcol2 = st.columns([3, 2])
    with dcol1:
        load_all = st.checkbox(f"Load ALL {len(dir_clubs)} clubs in {dir_league} (first load can take a minute; cached for 24h afterwards)", value=False, key="dir_load_all")
        if load_all:
            chosen_clubs = dir_clubs
        else:
            chosen_clubs = st.multiselect("Or pick specific clubs", dir_clubs, default=dir_clubs[:1], key="dir_club_pick")
    with dcol2:
        search_q = st.text_input("🔎 Search player / coach name", "", key="dir_search").strip().lower()
        pos_filter = st.selectbox("Filter by position group", ["All", "Goalkeepers", "Defenders", "Midfielders", "Forwards"], key="dir_pos")

    if not chosen_clubs:
        st.info("Select at least one club, or tick 'Load ALL' to see every squad.")
    else:
        directory = load_league_directory(dir_league, chosen_clubs)

        n_players = sum(len(m["players"]) for m in directory.values() if m)
        n_coaches = sum(1 for m in directory.values() if m)
        m1, m2, m3 = st.columns(3)
        m1.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;">🏟️ Clubs</div><div style="font-size:2rem;font-weight:800;color:#34d399;">{len(directory)}</div></div>', unsafe_allow_html=True)
        m2.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;">🧑‍🏫 Coaches</div><div style="font-size:2rem;font-weight:800;color:#f59e0b;">{n_coaches}</div></div>', unsafe_allow_html=True)
        m3.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;">⚽ Players</div><div style="font-size:2rem;font-weight:800;color:#38bdf8;">{n_players}</div></div>', unsafe_allow_html=True)

        st.markdown("### 🧑‍🏫 Head Coaches")
        coach_cards = []
        for club, media in directory.items():
            if not media:
                continue
            if search_q and search_q not in media["coach"]["name"].lower() and search_q not in club.lower():
                continue
            coach_cards.append(_coach_card(club, media["coach"], media.get("badge", "")))
        if coach_cards:
            st.markdown(f'<div class="roster-grid xi">{"".join(coach_cards)}</div>', unsafe_allow_html=True)
        else:
            st.caption("No coaches match your search.")

        st.markdown("### ⚽ Players by Club")
        for club, media in directory.items():
            if not media:
                st.warning(f"Could not load {club}.")
                continue
            players = media["players"]
            if pos_filter != "All":
                want = {"Goalkeepers": "GK", "Defenders": "DEF", "Midfielders": "MID", "Forwards": "FWD"}[pos_filter]
                players = [p for p in players if pos_class(p.get("pos", "")) == want]
            if search_q:
                players = [p for p in players if search_q in p["name"].lower()]
            if (search_q or pos_filter != "All") and not players:
                continue

            with st.expander(f"{club} — {len(players)} players • Coach: {media['coach']['name']}", expanded=(len(directory) == 1)):
                st.markdown(_flat(f"""
                <div class="club-head">
                  <img src="{esc(media.get('badge', DEFAULT_BADGE), quote=True)}" />
                  <div><div class="club-name">{esc(club)}</div>
                  <div class="club-meta">🏟️ {esc(media.get('stadium_name', ''))} • {esc(dir_league)}</div></div>
                </div>
                """), unsafe_allow_html=True)
                st.markdown(f'<div class="roster-grid xi">{_coach_card(club, media["coach"])}{"".join(_player_card(p) for p in players)}</div>', unsafe_allow_html=True)

        df_dir = directory_dataframe(dir_league, directory)
        with st.expander("📋 Table view & CSV export (names, positions, image URLs)", expanded=False):
            st.dataframe(df_dir, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇️ Download CSV",
                df_dir.to_csv(index=False).encode("utf-8"),
                file_name=f"{re.sub(r'[^A-Za-z0-9]+', '_', dir_league).strip('_').lower()}_players_coaches.csv",
                mime="text/csv",
                use_container_width=True,
            )

    if st.button("⬅️ Return to Home Studio", key="dir_home_btn"):
        st.session_state.current_view = "🏠 Home Studio"
        st.rerun()

# --- VIEW 1: AI TACTICAL CHATBOT & ADVISOR ---
elif st.session_state.current_view == "🤖 AI Tactical Chatbot & Advisor":
    st.markdown(_flat("""
    <div class="chat-hero">
      <div class="online-pill"><span class="online-dot"></span> AI ADVISOR ONLINE</div>
      <h2>🤖 AI Tactical Chatbot &amp; Match Advisor</h2>
      <p>Choose Professional Mode or Custom Mode to design your own Starting 11 with per-player feature sliders, then animate your tactics live on the pitch.</p>
    </div>
    """), unsafe_allow_html=True)

    ai_mode_type = st.radio(
        "🧠 AI Assistant Mode",
        ["🏛️ Professional Mode", "✍️ Custom Mode"],
        horizontal=True,
        key="ai_mode_type_radio"
    )

    clubs_all = all_clubs_list()
    cc1, cc2 = st.columns(2)

    if ai_mode_type == "🏛️ Professional Mode":
        with cc1:
            st.markdown("#### 🏛️ Professional Home Squad")
            chat_home = st.selectbox("Select Home Club", clubs_all, index=clubs_all.index("Arsenal") if "Arsenal" in clubs_all else 0, key="ai_pro_home")
            chat_hcoach = ""
            chat_hcolor = "#10b981"
            chat_hform = st.selectbox("Home Formation", list(FORMATIONS_11S.keys()), key="ai_pro_hform")
        with cc2:
            st.markdown("#### 🏛️ Professional Away Squad")
            away_opts = [c for c in clubs_all if c != chat_home]
            chat_away = st.selectbox("Select Away Club", away_opts, index=away_opts.index("Real Madrid") if "Real Madrid" in away_opts else 0, key="ai_pro_away")
            chat_acoach = ""
            chat_acolor = "#0284c7"
            chat_aform = st.selectbox("Away Formation", list(FORMATIONS_11S.keys()), index=1, key="ai_pro_aform")
    else:
        with cc1:
            st.markdown("#### ✍️ Custom Home Squad")
            chat_home = st.text_input("Custom Home Team Name", "My Custom FC", key="ai_custom_home_name")
            chat_hcoach = st.text_input("Home Manager / Coach", f"{chat_home} Head Coach", key="ai_custom_home_coach")
            chat_hcolor = st.color_picker("Home Kit Color", "#10b981", key="ai_custom_home_color")
            chat_hform = st.selectbox("Home Formation", list(FORMATIONS_11S.keys()), key="ai_custom_home_form")
        with cc2:
            st.markdown("#### ✍️ Custom Away Squad")
            chat_away = st.text_input("Custom Away Team Name", "Rivals United", key="ai_custom_away_name")
            chat_acoach = st.text_input("Away Manager / Coach", f"{chat_away} Head Coach", key="ai_custom_away_coach")
            chat_acolor = st.color_picker("Away Kit Color", "#0284c7", key="ai_custom_away_color")
            chat_aform = st.selectbox("Away Formation", list(FORMATIONS_11S.keys()), index=1, key="ai_custom_away_form")

    chat_home_media = get_team_media(chat_home, coach=chat_hcoach)
    chat_away_media = get_team_media(chat_away, coach=chat_acoach)

    if ai_mode_type == "✍️ Custom Mode":
        render_inline_squad_editor(
            chat_home, chat_away,
            chat_home_media, chat_away_media,
            chat_hcolor, chat_acolor,
            chat_hform, chat_aform,
            FORMATIONS_11S, max_p=11, key_prefix="ai_custom_mode"
        )
        st.markdown("### 📋 Custom Tactics & Freehand Drawing Board")
        st.markdown("Plan your custom set-pieces, drag players around the pitch, and draw arrows or tactical instructions.")
        render_custom_tactics_board(chat_home, chat_hcolor, chat_home_media["players"], chat_hform, FORMATIONS_11S)

    st.markdown('<div class="sec-label">⚡ Quick tactical questions</div>', unsafe_allow_html=True)
    query = st.chat_input("Ask the AI Tactical Advisor (e.g. 'How do we break a low block in a 4-2-3-1?')")
    chip_cols = st.columns(4)
    for i, (label, q) in enumerate(CHIPS):
        with chip_cols[i % 4]:
            if st.button(label, key=f"chip_{i}", use_container_width=True):
                query = q

    if query:
        tactic_key, matched = match_tactic(query)
        st.session_state.chat_history.append({"role": "user", "content": query})
        st.session_state.chat_history.append({
            "role": "assistant", "content": TACTIC_KB[tactic_key]["summary"],
            "payload": {
                "tactic": tactic_key, "matched": matched,
                "home": chat_home, "away": chat_away,
                "hcoach": chat_hcoach, "acoach": chat_acoach,
                "hcolor": chat_hcolor, "acolor": chat_acolor,
                "hform": detect_formation(query) or chat_hform, "aform": chat_aform,
            },
        })

    hist = st.session_state.chat_history
    last_payload_idx = max((i for i, m in enumerate(hist) if m.get("payload")), default=-1)
    for i, m in enumerate(hist):
        if m["role"] == "user":
            with st.chat_message("user", avatar="🧑‍💼"):
                st.markdown(m["content"])
        else:
            with st.chat_message("assistant", avatar="🤖"):
                if m.get("payload"):
                    render_advisor_answer(m["payload"], autoplay=(i == last_payload_idx), as_expander=(i != last_payload_idx))
                else:
                    st.markdown(m["content"])

    col_clear, col_home = st.columns([1, 1])
    with col_clear:
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state.chat_history = [
                {"role": "assistant", "content": "Chat cleared. Ask me another tactical question — I'll animate the answer on the pitch."}
            ]
            st.rerun()
    with col_home:
        if st.button("⬅️ Return to Home Studio", use_container_width=True):
            st.session_state.current_view = "🏠 Home Studio"
            st.rerun()

# --- VIEW 2: PLAYING 11 & PLAYER BIO HUB ---
elif st.session_state.current_view == "⚽ Playing 11 & Player Bio Hub":
    st.markdown("### ⚽ Playing 11 & Player Bio Hub")
    st.markdown("Inspect and edit player profiles, ages, photos, performance ratings and the head coach.")

    all_clubs = all_clubs_list()
    selected_team = st.selectbox("Select Team Roster", all_clubs, index=all_clubs.index("Arsenal") if "Arsenal" in all_clubs else 0)

    base_media = get_team_media(selected_team)
    if selected_team not in st.session_state.custom_rosters:
        st.session_state.custom_rosters[selected_team] = base_media["players"]

    with st.expander("🧑‍🏫 Head Coach — name & photo", expanded=False):
        coach = base_media["coach"]
        ck1, ck2 = st.columns([1, 3])
        with ck1:
            st.markdown(_flat(f'<div class="glass-card">{img_tag(coach["img"], "coach-avatar", coach["name"], "#b45309")}</div>'), unsafe_allow_html=True)
        with ck2:
            new_coach_name = st.text_input("Coach Name", value=coach["name"], key=f"coach_name_{selected_team}")
            coach_photo = st.file_uploader("Upload Coach Photo (PNG/JPG)", type=["png", "jpg", "jpeg"], key=f"coach_img_{selected_team}")
            if st.button("💾 Save Coach", key=f"coach_save_{selected_team}"):
                st.session_state.custom_coaches[selected_team] = {
                    "name": new_coach_name,
                    "img": uploaded_file_to_data_uri(coach_photo) if coach_photo else coach["img"],
                }
                st.success(f"Saved coach {new_coach_name} for {selected_team}!")
                st.rerun()

    roster = st.session_state.custom_rosters[selected_team]
    player_labels = [f"#{p['jersey']} — {p['name']} ({p['pos']})" for p in roster]
    selected_idx = st.selectbox("Select Player to Edit", range(len(roster)), format_func=lambda i: player_labels[i])
    player = roster[selected_idx]

    col_bio1, col_bio2 = st.columns([1, 2])

    with col_bio2:
        st.markdown("#### ✏️ Edit Profile & Tactical Ratings")
        c_row1_1, c_row1_2, c_row1_3 = st.columns([2, 1, 1])
        with c_row1_1:
            new_name = st.text_input("Player Name", value=player["name"], key=f"name_{selected_team}_{selected_idx}")
        with c_row1_2:
            new_jersey = st.text_input("Jersey #", value=str(player["jersey"]), key=f"num_{selected_team}_{selected_idx}")
        with c_row1_3:
            new_age = st.number_input("Age", min_value=15, max_value=45, value=int(player.get("age", 24)), key=f"age_{selected_team}_{selected_idx}")

        positions = ["Goalkeeper", "Right Back", "Center Back", "Left Back", "Defensive Mid", "Central Mid", "Attacking Mid", "Right Winger", "Left Winger", "Striker"]
        pos_idx = positions.index(player["pos"]) if player["pos"] in positions else 0
        new_pos = st.selectbox("Position", positions, index=pos_idx, key=f"pos_{selected_team}_{selected_idx}")

        uploaded_photo = st.file_uploader("Upload Player Photo (PNG/JPG)", type=["png", "jpg", "jpeg"], key=f"img_{selected_team}_{selected_idx}")
        new_img = uploaded_file_to_data_uri(uploaded_photo) if uploaded_photo else player["img"]

        st.markdown("##### 📊 Tactical Performance Sliders")
        new_fitness = st.slider("Match Fitness & Stamina (%)", 0, 100, int(player.get("fitness", 88)), key=f"fit_{selected_team}_{selected_idx}")
        new_passing = st.slider("Passing Accuracy (%)", 0, 100, int(player.get("passing", 90)), key=f"pas_{selected_team}_{selected_idx}")
        new_duels = st.slider("Duels Won Rate (%)", 0, 100, int(player.get("duels", 84)), key=f"due_{selected_team}_{selected_idx}")

        updated_player = {
            "name": new_name, "jersey": new_jersey, "pos": new_pos,
            "age": new_age, "img": new_img,
            "fitness": new_fitness, "passing": new_passing, "duels": new_duels,
        }
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if st.button("💾 Save Player Changes", use_container_width=True):
                roster[selected_idx] = updated_player
                st.session_state.custom_rosters[selected_team] = roster
                st.success(f"Saved {new_name} (#{new_jersey}) to {selected_team}!")
                st.rerun()
        with col_btn2:
            if st.button("🏠 Save & Return to Home Studio", use_container_width=True):
                roster[selected_idx] = updated_player
                st.session_state.custom_rosters[selected_team] = roster
                st.session_state.current_view = "🏠 Home Studio"
                st.rerun()

    with col_bio1:
        st.markdown(_flat(f"""
        <div class="glass-card" style="text-align:center;">
            <img src="{esc(new_img, quote=True)}" style="width:110px;height:110px;border-radius:50%;object-fit:cover;object-position:top center;border:3px solid #34d399;margin-bottom:0.75rem;" />
            <h3 style="margin:0;color:#fff;">{esc(new_name)}</h3>
            <p style="color:#38bdf8;font-weight:700;margin:0.2rem 0;">#{esc(new_jersey)} • {esc(new_pos)}</p>
            <p style="color:#94a3b8;font-size:0.85rem;margin:0.2rem 0;">Age: {new_age}</p>
            <hr style="border-color:rgba(255,255,255,0.1);margin:0.75rem 0;" />
            <div style="font-size:0.8rem;color:#cbd5e1;text-align:left;">
                <div>⚡ Fitness: <strong>{new_fitness}%</strong></div>
                <div>🎯 Passing: <strong>{new_passing}%</strong></div>
                <div>🛡️ Duels Won: <strong>{new_duels}%</strong></div>
            </div>
        </div>
        """), unsafe_allow_html=True)

    st.markdown("### 👥 Full Squad & Coach")
    st.markdown(squad_window_html(selected_team, get_team_media(selected_team), "#34d399", "4-3-3 Attack", FORMATIONS_11S), unsafe_allow_html=True)

# --- VIEW 3: ANIMATION & CUSTOM TACTICS ---
elif st.session_state.current_view == "🎬 Animation & Custom Tactics":
    st.markdown("### 🎬 Autonomous AI Tactical Animation Director")
    st.markdown("Watch role-accurate player movement: the ball always sits with a carrier, teammates make runs, and the nearest defenders press. Pick a drill on the board or step through phases.")

    home_team = st.text_input("Home Team Name", "Arsenal")
    away_team = st.text_input("Away Team Name", "Real Madrid")
    fcol1, fcol2 = st.columns(2)
    with fcol1:
        anim_hform = st.selectbox("Home Formation", list(FORMATIONS_11S.keys()), key="anim_hform")
    with fcol2:
        anim_aform = st.selectbox("Away Formation", list(FORMATIONS_11S.keys()), index=1, key="anim_aform")

    home_media = get_team_media(home_team)
    away_media = get_team_media(away_team)

    render_interactive_tactical_director(
        home_team, anim_hform, "#10b981", home_media["players"],
        away_team, anim_aform, "#0284c7", away_media["players"],
        FORMATIONS_11S, single_team_mode=False, opp_label=away_team, autoplay=True,
    )

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(squad_window_html(home_team, home_media, "#34d399", anim_hform, FORMATIONS_11S), unsafe_allow_html=True)
    with col_b:
        st.markdown(squad_window_html(away_team, away_media, "#38bdf8", anim_aform, FORMATIONS_11S), unsafe_allow_html=True)

    if st.button("⬅️ Return to Home Studio"):
        st.session_state.current_view = "🏠 Home Studio"
        st.rerun()

# --- VIEW 0: HOME STUDIO ---
else:
    if mode == "🏆 UEFA Champions League (UCL Hub)":
        st.markdown("### 🏆 UEFA Champions League Hub — 2026/27 Season")
        ucl_teams = list(UCL_CLUBS.keys())
        col_ucl1, col_ucl2 = st.columns(2)
        with col_ucl1:
            ucl_home = st.selectbox("Select UCL Home Club", ucl_teams, index=0)
        with col_ucl2:
            ucl_away = st.selectbox("Select UCL Away Club", ucl_teams, index=1)
        if ucl_home == ucl_away:
            st.warning("Home and away club are the same — pick two different clubs.")

        home_media = get_team_media(ucl_home)
        away_media = get_team_media(ucl_away)

        st.markdown(_flat(f"""
        <div class="broadcast-hero" style="background-image: url('{DEFAULT_STADIUM}');">
            <div class="broadcast-overlay">
                <div class="team-box"><img src="{esc(home_media['badge'], quote=True)}" class="team-badge" /><div class="team-title">{esc(ucl_home)}</div><div class="elo-pill">UCL Elite Tier</div></div>
                <div class="vs-center"><img src="https://ssl.gstatic.com/onebox/media/sports/logos/optimized/mcpMspef1hwHwi9qrfp4YQ_500x500.png" class="league-logo-hero" /><div class="league-tag">UEFA Champions League</div><div class="vs-badge">VS</div><div class="league-tag">🏟️ European Showdown</div></div>
                <div class="team-box"><img src="{esc(away_media['badge'], quote=True)}" class="team-badge" /><div class="team-title">{esc(ucl_away)}</div><div class="elo-pill">UCL Elite Tier</div></div>
            </div>
        </div>
        """), unsafe_allow_html=True)

        st.markdown("### 📜 Head-to-Head Previous Match History & Scorelines")
        st.markdown(h2h_cards_html(get_historical_h2h_matches(ucl_home, ucl_away, home_media["players"], away_media["players"])), unsafe_allow_html=True)

        st.markdown("### 🏟️ UCL Tactical Formation Director")
        render_interactive_tactical_director(
            ucl_home, "4-3-3 Attack", "#10b981", home_media["players"],
            ucl_away, "4-2-3-1", "#0284c7", away_media["players"],
            FORMATIONS_11S, single_team_mode=False, opp_label=ucl_away,
            home_coach=home_media["coach"], away_coach=away_media["coach"],
        )

        st.markdown("### ⚽ UCL Squads & Staff")
        col_ucl_sq1, col_ucl_sq2 = st.columns(2)
        with col_ucl_sq1:
            st.markdown(squad_window_html(ucl_home, home_media, "#34d399", "4-3-3 Attack", FORMATIONS_11S), unsafe_allow_html=True)
        with col_ucl_sq2:
            st.markdown(squad_window_html(ucl_away, away_media, "#38bdf8", "4-2-3-1", FORMATIONS_11S), unsafe_allow_html=True)

    elif mode == "🛠️ Custom Team Builder (Tactical Pitch)":
        st.markdown("### 🏟️ Custom Team & Tactical Studio")
        col_fmt, col_lay = st.columns(2)
        with col_fmt:
            match_fmt = st.radio("⚽ Match Format", ["11-a-Side (11s)", "7-a-Side (7s)"], horizontal=True)
        with col_lay:
            board_layout = st.radio("📐 Pitch Board Layout", ["Dual-Team Tactical Studio (Default)", "Individual Team Lineup (Full Pitch)"], horizontal=True, index=0)

        formations_map = FORMATIONS_11S if "11s" in match_fmt else FORMATIONS_7S
        single_mode = "Individual Team" in board_layout
        max_p = 11 if "11s" in match_fmt else 7

        all_available_clubs = all_clubs_list()

        col_sq_plan, col_opp_plan = st.columns(2)
        with col_sq_plan:
            st.markdown("#### 📋 Squad Planner")
            home_build_mode = st.radio(
                "1. Home Team Option",
                ["🏛️ Default Team", "✍️ Make Your Own Team"],
                horizontal=True,
                key="cb_home_build_mode",
            )
            if home_build_mode == "🏛️ Default Team":
                home_team = st.selectbox("Select Default Home Team", all_available_clubs, index=all_available_clubs.index("Arsenal") if "Arsenal" in all_available_clubs else 0, key="cb_home_default")
                home_coach = ""
            else:
                home_team = st.text_input("Enter Custom Home Team Name", "My Custom FC", key="cb_home_custom_name")
                home_coach = st.text_input("Head Coach / Manager", f"{home_team} Head Coach", key="cb_home_custom_coach")

            home_form = st.selectbox(f"Starting Formation ({match_fmt})", list(formations_map.keys()))
            home_color = st.color_picker("Kit Color", "#10b981")

        with col_opp_plan:
            st.markdown("#### 🆚 Opposition Setup")
            away_build_mode = st.radio(
                "1. Opposition Team Option",
                ["🏛️ Default Team", "✍️ Make Your Own Team"],
                horizontal=True,
                key="cb_away_build_mode",
            )
            if away_build_mode == "🏛️ Default Team":
                away_team = st.selectbox("Select Default Opposition Team", all_available_clubs, index=all_available_clubs.index("Real Madrid") if "Real Madrid" in all_available_clubs else 1, key="cb_away_default")
                away_coach = ""
            else:
                away_team = st.text_input("Enter Custom Opposition Name", "Rivals United", key="cb_away_custom_name")
                away_coach = st.text_input("Opposition Head Coach / Manager", f"{away_team} Head Coach", key="cb_away_custom_coach")

            away_form = st.selectbox(f"Opposition Formation ({match_fmt})", list(formations_map.keys()), key="away_form_sel")
            away_color = st.color_picker("Opposition Kit Color", "#fbbf24")

        home_media = get_team_media(home_team, coach=home_coach)
        away_media = get_team_media(away_team, coach=away_coach)

        if home_build_mode == "✍️ Make Your Own Team" or away_build_mode == "✍️ Make Your Own Team":
            render_inline_squad_editor(
                home_team, away_team,
                home_media, away_media,
                home_color, away_color,
                home_form, away_form,
                formations_map, max_p=max_p, key_prefix="cb"
            )

        st.markdown("### 📋 Custom Tactics & Freehand Drawing Board")
        st.markdown("Plan your custom set-pieces, drag players around the pitch, and draw arrows or tactical instructions.")
        render_custom_tactics_board(home_team, home_color, home_media["players"], home_form, formations_map)

        st.markdown("### 📜 H2H Past Match History & Scorelines")
        st.markdown(h2h_cards_html(get_historical_h2h_matches(home_team, away_team, home_media["players"], away_media["players"]), compact=True), unsafe_allow_html=True)

        render_interactive_tactical_director(
            home_team, home_form, home_color, home_media["players"],
            away_team, away_form, away_color, away_media["players"],
            formations_map, single_team_mode=single_mode, opp_label=away_team, autoplay=True,
            home_coach=home_media["coach"], away_coach=away_media["coach"],
        )

        st.markdown("### ⚽ Managers & Full Squad Rosters")
        col_sq1, col_sq2 = st.columns(2)
        with col_sq1:
            st.markdown(squad_window_html(home_team, home_media, "#34d399", home_form, formations_map, n=max_p), unsafe_allow_html=True)
        with col_sq2:
            st.markdown(squad_window_html(away_team, away_media, "#38bdf8", away_form, formations_map, n=max_p), unsafe_allow_html=True)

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

        st.sidebar.markdown("---")
        st.sidebar.markdown("### ⏱️ Pre-Match Recovery")
        home_rest = st.sidebar.slider(f"{home_team} Rest Days", 2, 10, 6)
        away_rest = st.sidebar.slider(f"{away_team} Rest Days", 2, 10, 5)

        home_prof = profiles[home_team]
        away_prof = profiles[away_team]
        home_media = get_team_media(home_team, league=mode)
        away_media = get_team_media(away_team, league=mode)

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
            f'<div class="team-box"><img src="{home_media["badge"]}" class="team-badge" /><div class="team-title">{esc(home_team)}</div><div class="elo-pill">ELO {home_prof["elo"]:.0f} • xG {sim["lambda_home"]:.2f}</div></div>'
            f'<div class="vs-center"><img src="{league_logo}" class="league-logo-hero" /><div class="league-tag">{esc(league_label)}</div><div class="vs-badge">VS</div><div class="league-tag">🏟️ {esc(home_media["stadium_name"])}</div></div>'
            f'<div class="team-box"><img src="{away_media["badge"]}" class="team-badge" /><div class="team-title">{esc(away_team)}</div><div class="elo-pill">ELO {away_prof["elo"]:.0f} • xG {sim["lambda_away"]:.2f}</div></div>'
            f'</div></div>'
        )
        st.markdown(hero_html, unsafe_allow_html=True)

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;">🏠 {esc(home_team)} Win</div><div style="font-size:2.3rem;font-weight:800;color:#34d399;">{p_home*100:.1f}%</div></div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;">🤝 Draw Probability</div><div style="font-size:2.3rem;font-weight:800;color:#e2e8f0;">{p_draw*100:.1f}%</div></div>', unsafe_allow_html=True)
        with c3:
            st.markdown(f'<div class="glass-card"><div style="color:#94a3b8;font-size:0.85rem;">✈️ {esc(away_team)} Win</div><div style="font-size:2.3rem;font-weight:800;color:#38bdf8;">{p_away*100:.1f}%</div></div>', unsafe_allow_html=True)

        st.markdown(_flat(f"""
        <div class="ai-assistant-box" style="margin-top:1.2rem;">
            <h3 style="margin-top:0;color:#38bdf8;font-size:1.15rem;">🤖 AI Tactical Assistant & Broadcast Narrator</h3>
            <div style="background:rgba(255,255,255,0.03);border-left:3px solid #38bdf8;padding:0.85rem 1rem;border-radius:0 8px 8px 0;margin-top:0.6rem;">
                <strong>📋 Pre-Match Intelligence Briefing & Tactical Analysis</strong><br>
                <p style="margin:0.4rem 0 0 0;color:#cbd5e1;font-size:0.92rem;line-height:1.5;">
                Monte Carlo simulations ({sim["lambda_home"]:.2f} vs {sim["lambda_away"]:.2f} xG) project a {p_home*100:.1f}% win edge for {esc(home_team)}. Use the sidebar to switch to AI Tactical Chatbot, Player Bio Hub or the League Players & Coaches Directory!
                </p>
            </div>
        </div>
        """), unsafe_allow_html=True)

        st.markdown("### 📜 Head-to-Head Previous Match History & Scorelines")
        st.markdown(h2h_cards_html(get_historical_h2h_matches(home_team, away_team, home_media["players"], away_media["players"])), unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("### 🏟️ Interactive Tactical Director & Animation Board")
        render_interactive_tactical_director(
            home_team, "4-3-3 Attack", "#10b981", home_media["players"],
            away_team, "4-3-3 Attack", "#0284c7", away_media["players"],
            FORMATIONS_11S, single_team_mode=False, opp_label=away_team,
        )

        st.markdown("### ⚽ Managers & Full Squad Rosters")
        col_sq1, col_sq2 = st.columns(2)
        with col_sq1:
            st.markdown(squad_window_html(home_team, home_media, "#34d399", "4-3-3 Attack", FORMATIONS_11S), unsafe_allow_html=True)
        with col_sq2:
            st.markdown(squad_window_html(away_team, away_media, "#38bdf8", "4-3-3 Attack", FORMATIONS_11S), unsafe_allow_html=True)

        st.markdown("### 📊 Advanced Match Intelligence & Graphical Analytics")
        col_charts1, col_charts2 = st.columns(2)

        with col_charts1:
            st.markdown("#### 🕸️ Tactical Profile Radar (Last 5 Games)")
            categories = ['Goals Scored', 'Shots on Target', 'Shot Conversion', 'Elo Strength', 'Points/Game']
            fig_radar = go.Figure()
            fig_radar.add_trace(go.Scatterpolar(r=[home_prof["goals_for_roll5"], home_prof["sot_roll5"], home_prof["conversion_roll5"] * 100, home_prof["elo"] / 200, home_prof["pts_roll5"]], theta=categories, fill='toself', name=home_team, line_color='#10b981'))
            fig_radar.add_trace(go.Scatterpolar(r=[away_prof["goals_for_roll5"], away_prof["sot_roll5"], away_prof["conversion_roll5"] * 100, away_prof["elo"] / 200, away_prof["pts_roll5"]], theta=categories, fill='toself', name=away_team, line_color='#0284c7'))
            fig_radar.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 10])), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#f1f5f9', margin=dict(t=30, b=30, l=30, r=30), height=300)
            st.plotly_chart(fig_radar, use_container_width=True)

        with col_charts2:
            st.markdown("#### 📈 Cumulative Expected Goals (xG) Momentum Simulation")
            minutes = list(range(0, 91, 15))
            np.random.seed(sum(ord(c) for c in home_team))
            xg_home_line = np.cumsum(np.random.exponential(sim["lambda_home"] / 6, size=len(minutes)))
            np.random.seed(sum(ord(c) for c in away_team))
            xg_away_line = np.cumsum(np.random.exponential(sim["lambda_away"] / 6, size=len(minutes)))

            fig_xg = go.Figure()
            fig_xg.add_trace(go.Scatter(x=minutes, y=xg_home_line, mode='lines+markers', name=home_team, line=dict(color='#10b981', width=3)))
            fig_xg.add_trace(go.Scatter(x=minutes, y=xg_away_line, mode='lines+markers', name=away_team, line=dict(color='#38bdf8', width=3)))
            fig_xg.update_layout(xaxis_title="Match Minute", yaxis_title="Accumulated xG", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#f1f5f9', margin=dict(t=20, b=20, l=20, r=20), height=300)
            st.plotly_chart(fig_xg, use_container_width=True)