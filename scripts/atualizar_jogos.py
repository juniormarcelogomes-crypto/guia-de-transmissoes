import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
now_brt = datetime.now(BRT)
today_espn = now_brt.strftime("%Y%m%d")
updated_label = now_brt.strftime("%d/%m/%Y %H:%M • Brasília")

LEAGUES = {
    "ita.1": ("Serie A Italiana", "🇮🇹"),
    "esp.1": ("LaLiga", "🇪🇸"),
    "ned.1": ("Eredivisie", "🇳🇱"),
    "eng.1": ("Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "ger.1": ("Bundesliga", "🇩🇪"),
    "bra.1": ("Brasileirão Série A", "🇧🇷"),
}

CHANNEL_HINTS = {
    "Serie A Italiana": ["Disney+ Premium"],
    "LaLiga": ["CazéTV"],
    "Eredivisie": ["Disney+ Premium"],
    "Premier League": ["ESPN", "Disney+ Premium"],
    "Bundesliga": ["SportyNet (TV)", "OneFootball"],
    "Brasileirão Série A": ["Premiere", "SporTV"],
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


def fetch_league_events(slug: str) -> list[dict] | None:
    url = (
        f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
        f"?dates={today_espn}"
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
        print(f"[WARN] Falha ao buscar {slug}: {exc}")
        return None


def main() -> None:
    current = load_current_json()
    previous_map = {}

    for m in current.get("matches", []):
        if not isinstance(m, dict):
            continue
        key = f"{str(m.get('home', '')).strip().lower()}|{str(m.get('away', '')).strip().lower()}"
        if key != "|":
            previous_map[key] = m

    matches_out = []
    seen_keys = set()
    failed = False

    for slug, (league_name, flag) in LEAGUES.items():
        events = fetch_league_events(slug)
        if events is None:
            failed = True
            continue

        for event in events:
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

            home_logo = (home_team.get("logo") or "").strip()
            away_logo = (away_team.get("logo") or "").strip()

            dt = parse_espn_date(str(event.get("date") or ""))
            date_str = dt.strftime("%d/%m") if dt else now_brt.strftime("%d/%m")
            time_str = dt.strftime("%H:%M") if dt else "--:--"

            key = f"{home_name.lower()}|{away_name.lower()}"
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
                "date": date_str,
                "time": time_str,
                "home": home_name,
                "away": away_name,
                "home_logo": home_logo,
                "away_logo": away_logo,
                "channels": channels,
            }

            if isinstance(prev.get("note"), str) and prev["note"].strip():
                entry["note"] = prev["note"].strip()

            # Mantém os links do YouTube cadastrados à mão (mesmo jogo, mesma data).
            if prev.get("date") == date_str:
                for field in ("youtubeLiveUrl", "youtubeChannelUrl", "youtubeBroadcaster"):
                    if prev.get(field):
                        entry[field] = prev[field]

            matches_out.append(entry)

    if not matches_out and failed:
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
