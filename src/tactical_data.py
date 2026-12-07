import base64
import requests
import urllib.parse

DEFAULT_BADGE = "https://a.espncdn.com/i/teamlogos/soccer/500/default-team-logo-1.svg"
DEFAULT_LEAGUE_LOGO = "https://a.espncdn.com/i/leaguelogos/soccer/500/default.svg"
DEFAULT_STADIUM = "https://images.unsplash.com/photo-1508098682722-e99c43a406b2?q=80&w=1600&auto=format&fit=crop"

TEAM_NAME_ALIASES = {
    "Bengaluru FC": "Bengaluru FC",
    "Kerala Blasters": "Kerala Blasters",
    "Real Madrid": "Real Madrid",
    "Barcelona": "Barcelona",
    "Arsenal": "Arsenal",
    "Manchester City": "Manchester City",
    "Bournemouth": "AFC Bournemouth",
    "Augsburg": "FC Augsburg",
    "Bielefeld": "Arminia Bielefeld"
}

LEAGUE_ESPN_CONFIG = {
    "Premier League (England)": {"slug": "eng.1", "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png"},
    "La Liga (Spain)": {"slug": "esp.1", "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/15.png"},
    "Serie A (Italy)": {"slug": "ita.1", "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/12.png"},
    "Bundesliga (Germany)": {"slug": "ger.1", "logo": "https://a.espncdn.com/i/leaguelogos/soccer/500/10.png"},
}

CURATED_SQUADS = {
    "Arsenal": {
        "coach": "Mikel Arteta",
        "players": [
            ("David Raya", "Goalkeeper", "22"),
            ("William Saliba", "Center Back", "2"),
            ("Gabriel Magalhães", "Center Back", "6"),
            ("Ben White", "Right Back", "4"),
            ("Oleksandr Zinchenko", "Left Back", "35"),
            ("Declan Rice", "Midfielder", "41"),
            ("Martin Ødegaard", "Attacking Mid", "8"),
            ("Kai Havertz", "Midfielder", "29"),
            ("Bukayo Saka", "Right Winger", "7"),
            ("Gabriel Martinelli", "Left Winger", "11"),
            ("Gabriel Jesus", "Striker", "9")
        ]
    },
    "Bournemouth": {
        "coach": "Andoni Iraola",
        "players": [
            ("Neto", "Goalkeeper", "1"),
            ("Ilya Zabarnyi", "Center Back", "27"),
            ("Marcos Senesi", "Center Back", "5"),
            ("Adam Smith", "Right Back", "15"),
            ("Milos Kerkez", "Left Back", "3"),
            ("Ryan Christie", "Central Mid", "10"),
            ("Tyler Adams", "Defensive Mid", "12"),
            ("Justin Kluivert", "Attacking Mid", "19"),
            ("Antoine Semenyo", "Right Winger", "24"),
            ("Luis Sinisterra", "Left Winger", "17"),
            ("Dominic Solanke", "Striker", "9")
        ]
    },
    "Barcelona": {
        "coach": "Hansi Flick",
        "players": [
            ("Marc-André ter Stegen", "Goalkeeper", "1"),
            ("Jules Koundé", "Right Back", "23"),
            ("Pau Cubarsí", "Center Back", "2"),
            ("Íñigo Martínez", "Center Back", "5"),
            ("Alejandro Balde", "Left Back", "3"),
            ("Frenkie de Jong", "Defensive Mid", "21"),
            ("Pedri", "Central Mid", "8"),
            ("Dani Olmo", "Attacking Mid", "20"),
            ("Lamine Yamal", "Right Winger", "19"),
            ("Robert Lewandowski", "Striker", "9"),
            ("Raphinha", "Left Winger", "11")
        ]
    },
    "Real Madrid": {
        "coach": "Carlo Ancelotti",
        "players": [
            ("Thibaut Courtois", "Goalkeeper", "1"),
            ("Dani Carvajal", "Right Back", "2"),
            ("Éder Militão", "Center Back", "3"),
            ("Antonio Rüdiger", "Center Back", "22"),
            ("Ferland Mendy", "Left Back", "23"),
            ("Aurélien Tchouaméni", "Defensive Mid", "14"),
            ("Federico Valverde", "Central Mid", "8"),
            ("Jude Bellingham", "Attacking Mid", "5"),
            ("Rodrygo", "Right Winger", "11"),
            ("Kylian Mbappé", "Striker", "9"),
            ("Vinícius Júnior", "Left Winger", "7")
        ]
    }
}

FORMATIONS_11S = {
    "4-3-3 Attack": [
        (50, 93, "GK"),
        (82, 75, "RB"), (62, 78, "CB"), (38, 78, "CB"), (18, 75, "LB"),
        (50, 58, "CDM"), (68, 46, "CM"), (32, 46, "CM"),
        (85, 26, "RW"), (50, 18, "ST"), (15, 26, "LW")
    ],
    "4-4-2 Flat": [
        (50, 93, "GK"),
        (82, 75, "RB"), (62, 78, "CB"), (38, 78, "CB"), (18, 75, "LB"),
        (85, 48, "RM"), (60, 52, "CM"), (40, 52, "CM"), (15, 48, "LM"),
        (60, 22, "ST"), (40, 22, "ST")
    ],
    "3-5-2 Wingbacks": [
        (50, 93, "GK"),
        (75, 74, "CB"), (50, 78, "CB"), (25, 74, "CB"),
        (90, 50, "RWB"), (65, 52, "CM"), (50, 44, "CAM"), (35, 52, "CM"), (10, 50, "LWB"),
        (60, 22, "ST"), (40, 22, "ST")
    ]
}

FORMATIONS_7S = {
    "2-3-1 Formation": [
        (50, 93, "GK"),
        (70, 70, "CB"), (30, 70, "CB"),
        (85, 45, "RM"), (50, 40, "CM"), (15, 45, "LM"),
        (50, 20, "ST")
    ],
    "3-2-1 Formation": [
        (50, 93, "GK"),
        (80, 75, "CB"), (50, 78, "CB"), (20, 75, "CB"),
        (65, 45, "CM"), (35, 45, "CM"),
        (50, 22, "ST")
    ]
}

def svg_jersey_avatar(name: str, bg_color: str = "#1e3a5f") -> str:
    clean_words = [part for part in name.replace("#", "").split() if part and part.lower() not in ("head", "coach", "star")]
    initials = "".join([w[0] for w in clean_words])[:2].upper() or "PL"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">
      <circle cx="60" cy="60" r="58" fill="{bg_color}" stroke="#38bdf8" stroke-width="3"/>
      <text x="60" y="70" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="38" font-weight="800" fill="#ffffff" text-anchor="middle">{initials}</text>
    </svg>"""
    b64 = base64.b64encode(svg.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64}"

def fetch_espn_team_roster(league_slug: str, team_id: str) -> tuple[list, str]:
    roster = []
    coach_name = ""
    if not team_id:
        return roster, coach_name
    try:
        # Query the main team endpoint with enable=roster,coach to get both players and current manager
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_slug}/teams/{team_id}?enable=roster,coach"
        res = requests.get(url, timeout=5).json()
        team_data = res.get("team") or res
        
        # Robust extraction across possible manager/coach data layouts in ESPN API
        coaches = team_data.get("coach") or team_data.get("coaches") or team_data.get("manager") or []
        if coaches:
            if isinstance(coaches, list) and len(coaches) > 0:
                first_c = coaches[0]
                if isinstance(first_c, dict):
                    coach_name = first_c.get("displayName") or first_c.get("name") or f"{first_c.get('firstName', '')} {first_c.get('lastName', '')}".strip()
            elif isinstance(coaches, dict):
                coach_name = coaches.get("displayName") or coaches.get("name") or f"{coaches.get('firstName', '')} {coaches.get('lastName', '')}".strip()

        athletes = team_data.get("athletes") or []
        for entry in athletes:
            items = entry.get("items") if isinstance(entry, dict) and "items" in entry else [entry]
            for item in items:
                if not isinstance(item, dict):
                    continue
                p_name = item.get("displayName") or item.get("fullName")
                p_pos = (item.get("position") or {}).get("displayName") or (item.get("position") or {}).get("name") or "Midfielder"
                p_num = str(item.get("jersey") or "")
                p_headshot = (item.get("headshot") or {}).get("href") or ""
                if p_name:
                    roster.append({
                        "name": p_name,
                        "pos": p_pos,
                        "jersey": p_num if p_num else str(len(roster) + 1),
                        "headshot": p_headshot
                    })
    except Exception:
        pass
    return roster, coach_name

def batch_fetch_wiki_portraits(names: tuple) -> dict:
    results = {}
    session = requests.Session()
    session.headers.update({"User-Agent": "PitchPulseStudio/3.0 (Contact: admin@pitchpulse.app)"})
    
    for name in names:
        if not name or "Head Coach" in name or "#" in name:
            continue
        try:
            query = name.strip()
            url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(query)}"
            res = session.get(url, timeout=2.0)
            if res.status_code == 200:
                data = res.json()
                if "thumbnail" in data and "source" in data["thumbnail"]:
                    results[name.lower()] = data["thumbnail"]["source"]
                    continue
            
            search_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query + ' football player')}&format=json"
            s_res = session.get(search_url, timeout=2.0)
            if s_res.status_code == 200:
                s_data = s_res.json()
                items = s_data.get("query", {}).get("search", [])
                if items:
                    title = items[0]["title"]
                    sum_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}"
                    sum_res = session.get(sum_url, timeout=2.0)
                    if sum_res.status_code == 200:
                        sum_data = sum_res.json()
                        if "thumbnail" in sum_data and "source" in sum_data["thumbnail"]:
                            results[name.lower()] = sum_data["thumbnail"]["source"]
        except Exception:
            pass
    return results

def uploaded_file_to_data_uri(uploaded_file) -> str:
    bytes_data = uploaded_file.getvalue()
    b64_str = base64.b64encode(bytes_data).decode("utf-8")
    mime = uploaded_file.type or "image/png"
    return f"data:{mime};base64,{b64_str}"