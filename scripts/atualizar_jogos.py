import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
now_brt = datetime.now(BRT)
updated_label = now_brt.strftime("%d/%m/%Y %H:%M • Brasília")

DAYS_AHEAD = 14  # hoje até +13 dias

# Dicas de canais/bandeiras quando a liga/copa for reconhecida pelo nome ou slug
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

# Match por PALAVRA INTEIRA (evita falsos positivos como "Inter" em "Internacional")
TOP_TEAMS = [
    # Brasil (principais)
    "flamengo",
    "palmeiras",
    "botafogo",
    "fluminense",
    "vasco da gama",
    "vasco",
    "são paulo",
    "sao paulo",
    "corinthians",
    "santos",
    "atlético mineiro",
    "atletico mineiro",
    "cruzeiro",
    "grêmio",
    "gremio",
    "internacional",
    "athletico-pr",
    "athletico paranaense",
    "bahia",
    "fortaleza",

    # Europa (principais)
    "arsenal",
    "chelsea",
    "liverpool",
    "manchester city",
    "manchester united",
    "tottenham hotspur",
    "real madrid",
    "barcelona",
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

    # Arábia Saudita (principais / grandes estrelas)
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
]

# Exclui jogos femininos, base e reservas
EXCLUDE_KEYWORDS = [
    "(f)", "women", "feminino", "fem.", "u17", "u19", "u20", "u21", "u23",
    "sub-17", "sub-20", "sub-23", "reserves", "ii", "b team", "youth",
]

# Times que costumam ter homônimos em outros países (ex.: Barcelona de Guayaquil, Arsenal de Sarandí)
HOMONYM_EXCLUDE = [
    "barcelona sc",
    "barcelona guayaquil",
    "arsenal de sarandí",
    "arsenal sarandi",
    "inter miami",
    "inter turku",
    "inter de limeira",
    "milan futuro",
    "juventus next gen",
    "real madrid castilla",
    "barcelona atlètic",
    "barcelona b",
    "benfica b",
    "porto b",
    "sporting b",
    "psg academy",
    "santos laguna",
    "sporting kansas",
    "sporting gijón",
    "sporting gijon",
    "atletico san luis",
    "atlético san luis",
    "botafogo-sp",
    "botafogo-pb",
    "fluminense-pi",
    "santos-ap",
]

TEAM_PATTERNS = [re.compile(r"\b" + re.escape(t) + r"\b", re.IGNORECASE) for t in TOP_TEAMS]

JOGOS_PATH = Path("jogos.json")


def parse_espn_date(date_iso: str) -> datetime | None:
    if not date_iso:
        return None
    try:
        normalized = date_iso.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized).astimezone(BRT)
    except ValueError:
        return None


def load_current_json() -> dict:
    if not JOGOS_PATH.exists():
        return {"pinned_matches": [], "matches": []}
    try:
        data = json.loads(JOGOS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"pinned_matches": [], "matches": []}


def fetch_all_soccer_events(date_espn: str) -> list[dict] | None:
    url = (
        f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"
        f"?dates={date_espn}"
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            events = payload.get("events", [])
            return events if isinstance(events, list) else []
    except Exception as exc:
        print(f"[WARN] Falha ao buscar all ({date_espn}): {exc}")
        return None


def is_excluded_team(name: str) -> bool:
    low = name.lower().strip()
    for h in HOMONYM_EXCLUDE:
        if h in low:
            return True
    for kw in EXCLUDE_KEYWORDS:
        if kw in low:
            return True
    return False


def is_tracked_team(name: str) -> bool:
    if is_excluded_team(name):
        return False
    return any(p.search(name) for p in TEAM_PATTERNS)


def extract_broadcasts_from_comp(comp: dict) -> list[str]:
    found = []
    # 1. broadcasts direto na competition
    for b in (comp.get("broadcasts") or []):
        if isinstance(b, dict):
            for n in (b.get("names") or []):
                if n and str(n).strip():
                    found.append(str(n).strip())
            if b.get("shortName") and str(b["shortName"]).strip():
                found.append(str(b["shortName"]).strip())
    # 2. geoBroadcasts
    for gb in (comp.get("geoBroadcasts") or []):
        if isinstance(gb, dict):
            media = gb.get("media") or {}
            short_n = (media.get("shortName") or "").strip()
            if short_n:
                found.append(short_n)
    # Remove duplicados preservando ordem
    dedup = []
    seen = set()
    for item in found:
        low = item.lower()
        if low not in seen:
            seen.add(low)
            dedup.append(item)
    return dedup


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

    if not raw_name:
        short_name = str(event.get("shortName") or "")
        if " - " in short_name:
            raw_name = short_name.split(" - ")[0].strip()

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


def build_matches(raw_events: list[dict], previous_map: dict) -> list[dict]:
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

        home_obj = next(
            (c for c in competitors if c.get("homeAway") == "home"),
            competitors[0],
        )
        away_obj = next(
            (c for c in competitors if c.get("homeAway") == "away"),
            competitors[1],
        )

        home_team = home_obj.get("team") or {}
        away_team = away_obj.get("team") or {}

        home_name = (home_team.get("displayName") or home_team.get("name") or "").strip()
        away_name = (away_team.get("displayName") or away_team.get("name") or "").strip()
        if not home_name or not away_name:
            continue

        # Ignora jogos femininos/base/reservas pelo nome do evento ou dos times
        event_name = str(event.get("name") or "").lower()
        if any(k in event_name for k in ("women", "feminino", "u17", "u19", "u20", "u21", "u23")):
            continue

        # FILTRO PRINCIPAL: apenas times acompanhados (palavra inteira + sem homônimos)
        if not (is_tracked_team(home_name) or is_tracked_team(away_name)):
            continue

        home_logo = (home_team.get("logo") or "").strip()
        away_logo = (away_team.get("logo") or "").strip()

        dt = parse_espn_date(str(event.get("date") or ""))
        iso_date = dt.strftime("%Y-%m-%d") if dt else now_brt.strftime("%Y-%m-%d")
        date_str = dt.strftime("%d/%m") if dt else now_brt.strftime("%d/%m")
        time_str = dt.strftime("%H:%M") if dt else "--:--"

        key = f"{home_name.lower()}|{away_name.lower()}|{date_str}"
        if key in seen_keys:
            continue
        seen_keys.add(key)

        league_name, flag, default_channels = resolve_league_info(event, comp)
        api_broadcasts = extract_broadcasts_from_comp(comp)

        prev = previous_map.get(key) or {}
        prev_channels = prev.get("channels")
        if isinstance(prev_channels, list) and prev_channels and prev_channels != ["Canal a confirmar"]:
            channels = prev_channels
        elif api_broadcasts:
            channels = api_broadcasts
        else:
            channels = default_channels

        entry = {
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
            "channels": channels,
        }

        if isinstance(prev.get("note"), str) and prev["note"].strip():
            entry["note"] = prev["note"].strip()

        if prev.get("date") == date_str:
            for field in ("youtubeLiveUrl", "youtubeChannelUrl", "youtubeBroadcaster"):
                if prev.get(field):
                    entry[field] = prev[field]

        matches_out.append(entry)

    matches_out.sort(key=lambda m: (m.get("iso_date", ""), m.get("time", "")))
    return matches_out


def main() -> None:
    current = load_current_json()
    previous_map = {}

    for m in current.get("matches", []):
        if not isinstance(m, dict):
            continue
        key = (
            f"{str(m.get('home', '')).strip().lower()}|"
            f"{str(m.get('away', '')).strip().lower()}|"
            f"{str(m.get('date', '')).strip()}"
        )
        previous_map[key] = m

    dates_to_fetch = [
        (now_brt + timedelta(days=offset)).strftime("%Y%m%d")
        for offset in range(0, DAYS_AHEAD)
    ]

    raw_events: list[dict] = []
    failed = False

    for date_espn in dates_to_fetch:
        events = fetch_all_soccer_events(date_espn)
        if events is None:
            failed = True
            continue
        print(f"[INFO] {date_espn}: {len(events)} jogos globais encontrados.")
        raw_events.extend(events)

    matches_out = build_matches(raw_events, previous_map)

    if not matches_out:
        if current.get("matches"):
            print("[INFO] Nenhum jogo dos times acompanhados encontrado na janela; mantendo matches anteriores.")
            matches_out = current["matches"]
        elif failed:
            print("[INFO] Falha na consulta à ESPN; mantendo jogos.json atual.")
            return

    output = {
        "updated_at": updated_label,
        "pinned_matches": current.get("pinned_matches", []),
        "matches": matches_out,
    }

    JOGOS_PATH.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] jogos.json atualizado com {len(matches_out)} jogos (filtro estrito por times + canais).")


if __name__ == "__main__":
    main()
