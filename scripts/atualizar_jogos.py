import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
now_brt = datetime.now(BRT)
updated_label = now_brt.strftime("%d/%m/%Y %H:%M • Brasília")

DAYS_AHEAD = 14
JOGOS_PATH = Path("jogos.json")

# Canais brasileiros padrão por competição/slug
LEAGUE_META = {
    "ita.1": ("Serie A Italiana", "🇮🇹", ["Disney+ Premium"]),
    "esp.1": ("LaLiga", "🇪🇸", ["CazéTV"]),
    "eng.1": ("Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", ["ESPN", "Disney+ Premium"]),
    "ger.1": ("Bundesliga", "🇩🇪", ["SportyNet (TV)", "OneFootball"]),
    "fra.1": ("Ligue 1", "🇫🇷", ["CazéTV"]),
    "ksa.1": ("Saudi Pro League", "🇸🇦", ["BandSports", "Canal GOAT"]),
    "ksa.super_cup": ("Supercopa da Arábia Saudita", "🇸🇦", ["BandSports", "Canal GOAT"]),
    "ksa.kings_cup": ("Copa do Rei da Arábia Saudita", "🇸🇦", ["BandSports", "Canal GOAT"]),
    "bra.1": ("Brasileirão Série A", "🇧🇷", ["Premiere", "SporTV"]),
    "bra.copa_do_brasil": ("Copa do Brasil", "🇧🇷", ["SporTV", "Premiere", "Amazon Prime Video"]),
    "conmebol.libertadores": ("Libertadores", "🌎", ["ESPN", "Disney+ Premium", "Globo", "Paramount+"]),
    "conmebol.sudamericana": ("Sul-Americana", "🌎", ["ESPN", "Disney+ Premium", "SBT", "Paramount+"]),
    "uefa.champions": ("Champions League", "🇪🇺", ["TNT", "Max"]),
    "uefa.europa": ("Europa League", "🇪🇺", ["CazéTV", "Band"]),
    "eng.fa": ("FA Cup", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", ["ESPN", "Disney+ Premium"]),
    "eng.league_cup": ("Carabao Cup", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", ["ESPN", "Disney+ Premium"]),
    "esp.copa_del_rey": ("Copa do Rei", "🇪🇸", ["ESPN", "Disney+ Premium"]),
    "esp.super_cup": ("Supercopa da Espanha", "🇪🇸", ["ESPN", "Disney+ Premium"]),
    "ita.coppa_italia": ("Copa da Itália", "🇮🇹", ["CazéTV"]),
    "ita.super_cup": ("Supercopa da Itália", "🇮🇹", ["CazéTV"]),
    "ger.dfb_pokal": ("Copa da Alemanha", "🇩🇪", ["ESPN", "Disney+ Premium"]),
    "fra.coupe_de_france": ("Copa da França", "🇫🇷", ["CazéTV"]),
}

# Exatamente os times do TOP_TEAMS da v7 (comparação exata em minúsculas)
ALLOWED_TEAMS = {
    # Brasil
    "flamengo",
    "cr flamengo",
    "palmeiras",
    "se palmeiras",
    "botafogo",
    "botafogo fr",
    "fluminense",
    "fluminense fc",
    "vasco da gama",
    "vasco",
    "são paulo",
    "sao paulo",
    "são paulo fc",
    "corinthians",
    "sc corinthians paulista",
    "santos",
    "santos fc",
    "atlético mineiro",
    "atletico mineiro",
    "clube atlético mineiro",
    "cruzeiro",
    "cruzeiro ec",
    "grêmio",
    "gremio",
    "internacional",
    "sc internacional",
    "athletico-pr",
    "athletico paranaense",
    "bahia",
    "ec bahia",
    "fortaleza",
    "fortaleza ec",

    # Europa
    "arsenal",
    "chelsea",
    "liverpool",
    "manchester city",
    "manchester united",
    "tottenham hotspur",
    "real madrid",
    "barcelona",
    "fc barcelona",
    "atlético madrid",
    "atletico madrid",
    "inter milan",
    "internazionale",
    "ac milan",
    "juventus",
    "napoli",
    "as roma",
    "bayern munich",
    "borussia dortmund",
    "bayer leverkusen",
    "paris saint-germain",
    "psg",
    "benfica",
    "fc porto",
    "sporting cp",

    # Arábia Saudita
    "al hilal",
    "al-hilal",
    "al nassr",
    "al-nassr",
    "al ittihad",
    "al-ittihad",
    "al ahli",
    "al-ahli",
    "al qadsiah",
    "al-qadsiah",
    "al ettifaq",
    "al-ettifaq",
}

EXCLUDE_KEYWORDS = [
    "(f)", "women", "feminino", "fem.", "u17", "u19", "u20", "u21", "u23",
    "sub-17", "sub-20", "sub-23", "reserves", "ii", "b team", "youth",
    "maringá", "maringa",
]

BR_ALLOWED_CHANNELS = {
    "espn", "disney+ premium", "sportv", "premiere", "globo", "cazétv",
    "canal goat", "bandsports", "band", "tnt", "max", "amazon prime video",
    "paramount+", "sbt", "onefootball", "sportynet (tv)", "canal a confirmar",
}


def parse_espn_date(date_iso: str) -> datetime | None:
    if not date_iso:
        return None
    try:
        return datetime.fromisoformat(date_iso.replace("Z", "+00:00")).astimezone(BRT)
    except ValueError:
        return None


def load_current_json() -> dict:
    if not JOGOS_PATH.exists():
        return {"pinned_matches": [], "matches": []}
    try:
        data = json.loads(JOGOS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"pinned_matches": [], "matches": []}
    except Exception:
        return {"pinned_matches": [], "matches": []}


def fetch_all_soccer_events(date_espn: str) -> list[dict] | None:
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={date_espn}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            events = payload.get("events", [])
            return events if isinstance(events, list) else []
    except Exception as exc:
        print(f"[WARN] Falha ao buscar all ({date_espn}): {exc}")
        return None


def is_excluded(text: str) -> bool:
    low = (text or "").strip().lower()
    return any(kw in low for kw in EXCLUDE_KEYWORDS)


def is_tracked_team(name: str) -> bool:
    low = (name or "").strip().lower()
    if is_excluded(low):
        return False
    return low in ALLOWED_TEAMS


def resolve_league_info(event: dict, comp: dict) -> tuple[str, str, list[str]]:
    slug = ""
    raw_name = ""

    season = event.get("season") or {}
    if isinstance(season, dict) and season.get("slug"):
        slug = str(season["slug"]).lower()

    leagues = event.get("leagues") or []
    if leagues and isinstance(leagues[0], dict):
        slug = slug or str(leagues[0].get("slug") or "").lower()
        raw_name = str(leagues[0].get("name") or leagues[0].get("abbreviation") or "").strip()

    if not raw_name and isinstance(comp.get("league"), dict):
        raw_name = str(comp["league"].get("name") or "").strip()
        slug = slug or str(comp["league"].get("slug") or "").lower()

    if slug in LEAGUE_META:
        return LEAGUE_META[slug]

    low = raw_name.lower()
    if "saudi" in low or "arab" in low:
        return (raw_name or "Futebol Saudita", "🇸🇦", ["BandSports", "Canal GOAT"])
    if "champions league" in low:
        return (raw_name, "🇪🇺", ["TNT", "Max"])
    if "libertadores" in low:
        return (raw_name, "🌎", ["ESPN", "Disney+ Premium", "Globo", "Paramount+"])
    if "copa do brasil" in low or "brasileir" in low:
        return (raw_name, "🇧🇷", ["SporTV", "Premiere"])
    if "premier league" in low or "fa cup" in low or "carabao" in low or "english" in low:
        return (raw_name, "🏴󠁧󠁢󠁥󠁮󠁧󠁿", ["ESPN", "Disney+ Premium"])
    if "laliga" in low or "copa del rey" in low or "spanish" in low:
        return (raw_name, "🇪🇸", ["ESPN", "Disney+ Premium"])
    if "serie a" in low or "coppa italia" in low or "italian" in low:
        return (raw_name, "🇮🇹", ["Disney+ Premium"])
    if "bundesliga" in low or "dfb" in low or "german" in low:
        return (raw_name, "🇩🇪", ["SportyNet (TV)", "OneFootball"])
    if "ligue 1" in low or "coupe de france" in low or "french" in low:
        return (raw_name, "🇫🇷", ["CazéTV"])

    return (raw_name or "Copa / Torneio", "⚽", ["Canal a confirmar"])


def sanitize_channels(channels, fallback: list[str]) -> list[str]:
    if not isinstance(channels, list):
        return fallback
    clean = [c.strip() for c in channels if isinstance(c, str) and c.strip().lower() in BR_ALLOWED_CHANNELS]
    return clean or fallback


def main() -> None:
    current = load_current_json()
    previous_map = {
        f"{str(m.get('home','')).strip().lower()}|{str(m.get('away','')).strip().lower()}|{str(m.get('date','')).strip()}": m
        for m in current.get("matches", [])
        if isinstance(m, dict)
    }

    raw_events: list[dict] = []
    failed = False
    for offset in range(DAYS_AHEAD):
        date_espn = (now_brt + timedelta(days=offset)).strftime("%Y%m%d")
        events = fetch_all_soccer_events(date_espn)
        if events is None:
            failed = True
            continue
        raw_events.extend(events)

    matches_out = []
    seen_keys = set()

    for event in raw_events:
        comps = event.get("competitions") or []
        if not comps:
            continue
        comp = comps[0]
        competitors = comp.get("competitors") or []
        if len(competitors) < 2:
            continue

        home_obj = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
        away_obj = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
        home_team = home_obj.get("team") or {}
        away_team = away_obj.get("team") or {}

        home_name = (home_team.get("displayName") or home_team.get("name") or "").strip()
        away_name = (away_team.get("displayName") or away_team.get("name") or "").strip()
        event_name = str(event.get("name") or "")

        if not home_name or not away_name:
            continue
        if is_excluded(event_name) or is_excluded(home_name) or is_excluded(away_name):
            continue
        if not (is_tracked_team(home_name) or is_tracked_team(away_name)):
            continue

        dt = parse_espn_date(str(event.get("date") or ""))
        iso_date = dt.strftime("%Y-%m-%d") if dt else now_brt.strftime("%Y-%m-%d")
        date_str = dt.strftime("%d/%m") if dt else now_brt.strftime("%d/%m")
        time_str = dt.strftime("%H:%M") if dt else "--:--"

        key = f"{home_name.lower()}|{away_name.lower()}|{date_str}"
        if key in seen_keys:
            continue
        seen_keys.add(key)

        league_name, flag, br_channels = resolve_league_info(event, comp)
        prev = previous_map.get(key) or {}
        home_logo = (home_team.get("logo") or "").strip()
        away_logo = (away_team.get("logo") or "").strip()

        matches_out.append({
            "league": league_name,
            "flag": flag,
            "iso_date": iso_date,
            "date": date_str,
            "time": time_str,
            "home": home_name,
            "away": away_name,
            "home_logo": home_logo,
            "away_logo": away_logo,
            "homeLogo": home_logo,
            "awayLogo": away_logo,
            "channels": sanitize_channels(prev.get("channels"), br_channels),
        })

    matches_out.sort(key=lambda m: (m["iso_date"], m["time"]))

    if not matches_out and failed and current.get("matches"):
        matches_out = [
            {**m, "channels": sanitize_channels(m.get("channels"), ["Canal a confirmar"])}
            for m in current["matches"]
            if (is_tracked_team(str(m.get("home", ""))) or is_tracked_team(str(m.get("away", ""))))
        ]

    output = {
        "updated_at": updated_label,
        "pinned_matches": current.get("pinned_matches", []),
        "matches": matches_out,
    }
    JOGOS_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] {len(matches_out)} jogos salvos (filtro exato por times + canais BR).")


if __name__ == "__main__":
    main()
