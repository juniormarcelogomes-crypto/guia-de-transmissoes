import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
now_brt = datetime.now(BRT)
updated_label = now_brt.strftime("%d/%m/%Y %H:%M • Brasília")

DAYS_AHEAD = 14  # hoje até +13 dias
FILTER_BY_TOP_TEAMS = True

LEAGUES = {
    "ita.1": ("Serie A Italiana", "🇮🇹"),
    "esp.1": ("LaLiga", "🇪🇸"),
    "eng.1": ("Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "ger.1": ("Bundesliga", "🇩🇪"),
    "fra.1": ("Ligue 1", "🇫🇷"),
    "ksa.1": ("Saudi Pro League", "🇸🇦"),
    "bra.1": ("Brasileirão Série A", "🇧🇷"),
    "bra.copa_do_brasil": ("Copa do Brasil", "🇧🇷"),
    "conmebol.libertadores": ("Libertadores", "🌎"),
    "uefa.champions": ("Champions League", "🇪🇺"),
}

CHANNEL_HINTS = {
    "Serie A Italiana": ["Disney+ Premium"],
    "LaLiga": ["CazéTV"],
    "Premier League": ["ESPN", "Disney+ Premium"],
    "Bundesliga": ["SportyNet (TV)", "OneFootball"],
    "Ligue 1": ["CazéTV"],
    "Saudi Pro League": ["BandSports", "Canal GOAT"],
    "Brasileirão Série A": ["Premiere", "SporTV"],
    "Copa do Brasil": ["SporTV", "Premiere", "Amazon Prime Video"],
    "Libertadores": ["ESPN", "Disney+ Premium", "Globo", "Paramount+"],
    "Champions League": ["TNT", "Max"],
}

TOP_TEAMS = {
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
    "milan",
    "juventus",
    "napoli",
    "as roma",
    "roma",
    "bayern munich",
    "borussia dortmund",
    "bayer leverkusen",
    "paris saint-germain",
    "psg",
    "benfica",
    "porto",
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
}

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


def fetch_league_events(slug: str, date_espn: str) -> list[dict] | None:
    url = (
        f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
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
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            events = payload.get("events", [])
            return events if isinstance(events, list) else []
    except Exception as exc:
        print(f"[WARN] Falha ao buscar {slug} ({date_espn}): {exc}")
        return None


def is_tracked_team(name: str) -> bool:
    low = name.lower()
    return any(t in low for t in TOP_TEAMS)


def build_matches(raw_events: list[tuple[str, str, str, dict]], previous_map: dict, apply_filter: bool) -> list[dict]:
    matches_out = []
    seen_keys = set()

    for slug, league_name, flag, event in raw_events:
        comps = event.get("competitions") or []
        if not comps:
            continue
        competitors = comps[0].get("competitors") or []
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

        if apply_filter and not (is_tracked_team(home_name) or is_tracked_team(away_name)):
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

        prev = previous_map.get(key) or {}
        prev_channels = prev.get("channels")
        if isinstance(prev_channels, list) and prev_channels:
            channels = prev_channels
        else:
            channels = CHANNEL_HINTS.get(league_name, [])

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

    raw_events: list[tuple[str, str, str, dict]] = []
    failed = False

    for slug, (league_name, flag) in LEAGUES.items():
        league_count = 0
        for date_espn in dates_to_fetch:
            events = fetch_league_events(slug, date_espn)
            if events is None:
                failed = True
                continue
            league_count += len(events)
            for event in events:
                raw_events.append((slug, league_name, flag, event))
        print(f"[INFO] {slug}: {league_count} eventos brutos em {DAYS_AHEAD} dias.")

    matches_out = build_matches(raw_events, previous_map, apply_filter=FILTER_BY_TOP_TEAMS)

    if not matches_out and FILTER_BY_TOP_TEAMS and raw_events:
        print("[INFO] Filtro TOP_TEAMS retornou 0 jogos; liberando todos os jogos das ligas.")
        matches_out = build_matches(raw_events, previous_map, apply_filter=False)

    if not matches_out:
        if current.get("matches"):
            print("[INFO] Nenhum jogo encontrado na janela; mantendo matches anteriores.")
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
    print(f"[OK] jogos.json atualizado com {len(matches_out)} jogos.")


if __name__ == "__main__":
    main()
