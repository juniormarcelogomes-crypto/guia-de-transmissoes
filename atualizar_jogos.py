import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
now_brt = datetime.now(BRT)
updated_label = now_brt.strftime("%d/%m/%Y %H:%M • Brasília")

DAYS_AHEAD = 7  # 7 dias x 2 execuções/dia = 14 req/dia (folgado no limite de 100/dia)
JOGOS_PATH = Path("jogos.json")

API_KEY = os.environ.get("FOOTBALL_API_KEY", "").strip()
BASE_URL = "https://v3.football.api-sports.io"

# IDs numéricos exatos dos clubes acompanhados na API-Football
# (elimina homônimos como Santos Laguna, Maringá, base e feminino)
ALLOWED_TEAM_IDS = {
    # Brasil (principais)
    127,   # Flamengo
    121,   # Palmeiras
    120,   # Botafogo
    124,   # Fluminense
    133,   # Vasco da Gama
    126,   # São Paulo
    131,   # Corinthians
    128,   # Santos
    1062,  # Atlético Mineiro
    135,   # Cruzeiro
    130,   # Grêmio
    119,   # Internacional
    134,   # Athletico-PR
    118,   # Bahia
    154,   # Fortaleza

    # Europa (principais)
    42,    # Arsenal
    49,    # Chelsea
    40,    # Liverpool
    50,    # Manchester City
    33,    # Manchester United
    47,    # Tottenham
    541,   # Real Madrid
    529,   # Barcelona
    530,   # Atlético de Madrid
    505,   # Inter de Milão
    489,   # AC Milan
    496,   # Juventus
    492,   # Napoli
    497,   # AS Roma
    157,   # Bayern de Munique
    165,   # Borussia Dortmund
    168,   # Bayer Leverkusen
    85,    # PSG
    211,   # Benfica
    212,   # FC Porto
    228,   # Sporting CP

    # Arábia Saudita (principais)
    2932,  # Al Hilal
    2939,  # Al Nassr
    2938,  # Al Ittihad
    2929,  # Al Ahli
    2934,  # Al Ettifaq
    2937,  # Al Qadsiah
}

# Mapa 100% brasileiro por league.id (ignora transmissões estrangeiras)
BR_CHANNELS_BY_LEAGUE = {
    71: ("Brasileirão Série A", "🇧🇷", ["Premiere", "SporTV"]),
    73: ("Copa do Brasil", "🇧🇷", ["SporTV", "Premiere", "Amazon Prime Video"]),
    13: ("Libertadores", "🌎", ["ESPN", "Disney+ Premium", "Globo", "Paramount+"]),
    11: ("Sul-Americana", "🌎", ["ESPN", "Disney+ Premium", "SBT", "Paramount+"]),
    39: ("Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", ["ESPN", "Disney+ Premium"]),
    45: ("FA Cup", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", ["ESPN", "Disney+ Premium"]),
    48: ("Carabao Cup", "🏴󠁧󠁢󠁥󠁮󠁧󠁿", ["ESPN", "Disney+ Premium"]),
    140: ("LaLiga", "🇪🇸", ["CazéTV"]),
    143: ("Copa do Rei", "🇪🇸", ["ESPN", "Disney+ Premium"]),
    556: ("Supercopa da Espanha", "🇪🇸", ["ESPN", "Disney+ Premium"]),
    135: ("Serie A Italiana", "🇮🇹", ["Disney+ Premium"]),
    137: ("Copa da Itália", "🇮🇹", ["CazéTV"]),
    547: ("Supercopa da Itália", "🇮🇹", ["CazéTV"]),
    78: ("Bundesliga", "🇩🇪", ["SportyNet (TV)", "OneFootball"]),
    81: ("Copa da Alemanha", "🇩🇪", ["ESPN", "Disney+ Premium"]),
    61: ("Ligue 1", "🇫🇷", ["CazéTV"]),
    66: ("Copa da França", "🇫🇷", ["CazéTV"]),
    307: ("Saudi Pro League", "🇸🇦", ["BandSports", "Canal GOAT"]),
    504: ("Copa do Rei Saudita", "🇸🇦", ["BandSports", "Canal GOAT"]),
    826: ("Supercopa da Arábia Saudita", "🇸🇦", ["BandSports", "Canal GOAT"]),
    2: ("Champions League", "🇪🇺", ["TNT", "Max"]),
    3: ("Europa League", "🇪🇺", ["CazéTV", "Band"]),
}


def api_get(path: str) -> dict | None:
    if not API_KEY:
        print("[ERRO] FOOTBALL_API_KEY não configurada nos Secrets do repositório.")
        return None
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        headers={
            "x-apisports-key": API_KEY,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"[WARN] Falha API-Football {path}: {exc}")
        return None


def load_current_json() -> dict:
    if not JOGOS_PATH.exists():
        return {"pinned_matches": [], "matches": []}
    try:
        data = json.loads(JOGOS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"pinned_matches": [], "matches": []}
    except Exception:
        return {"pinned_matches": [], "matches": []}


def main() -> None:
    current = load_current_json()
    matches_out = []
    seen_fids = set()

    for offset in range(DAYS_AHEAD):
        day = (now_brt + timedelta(days=offset)).strftime("%Y-%m-%d")
        payload = api_get(f"/fixtures?date={day}&timezone=America/Sao_Paulo")
        if not payload:
            continue
        errors = payload.get("errors")
        if errors:
            print(f"[WARN] Erros API em {day}: {errors}")
            continue

        items = payload.get("response") or []
        print(f"[INFO] {day}: {len(items)} jogos recebidos.")

        for item in items:
            league = item.get("league") or {}
            teams = item.get("teams") or {}
            fixture = item.get("fixture") or {}
            goals = item.get("goals") or {}
            status = fixture.get("status") or {}

            league_id = league.get("id")
            if league_id not in BR_CHANNELS_BY_LEAGUE:
                continue

            home = teams.get("home") or {}
            away = teams.get("away") or {}
            home_id = home.get("id")
            away_id = away.get("id")

            if home_id not in ALLOWED_TEAM_IDS and away_id not in ALLOWED_TEAM_IDS:
                continue

            fid = fixture.get("id")
            if fid in seen_fids:
                continue
            seen_fids.add(fid)

            dt = datetime.fromisoformat(str(fixture["date"]).replace("Z", "+00:00")).astimezone(BRT)
            league_name, flag, channels = BR_CHANNELS_BY_LEAGUE[league_id]

            entry = {
                "league": league_name,
                "flag": flag,
                "leagueLogo": league.get("logo") or "",
                "iso_date": dt.strftime("%Y-%m-%d"),
                "date": dt.strftime("%d/%m"),
                "time": dt.strftime("%H:%M"),
                "home": (home.get("name") or "").strip(),
                "away": (away.get("name") or "").strip(),
                "home_logo": (home.get("logo") or "").strip(),
                "away_logo": (away.get("logo") or "").strip(),
                "homeLogo": (home.get("logo") or "").strip(),
                "awayLogo": (away.get("logo") or "").strip(),
                "channels": channels,
            }

            short_st = (status.get("short") or "").upper()
            g_home, g_away = goals.get("home"), goals.get("away")
            if g_home is not None and g_away is not None and short_st in {"1H", "HT", "2H", "ET", "P", "LIVE", "FT", "AET", "PEN"}:
                entry["score"] = f"{g_home} - {g_away}"
                if short_st in {"1H", "2H", "ET", "LIVE"} and status.get("elapsed"):
                    entry["live_minute"] = f"{status['elapsed']}'"
                elif short_st == "HT":
                    entry["live_minute"] = "INT"
                elif short_st in {"FT", "AET", "PEN"}:
                    entry["live_minute"] = "FIM"

            matches_out.append(entry)

    matches_out.sort(key=lambda m: (m["iso_date"], m["time"]))

    if not matches_out and current.get("matches"):
        print("[INFO] Nenhum jogo retornado ou erro/limite; mantendo jogos.json anterior.")
        return

    output = {
        "updated_at": updated_label,
        "pinned_matches": current.get("pinned_matches", []),
        "matches": matches_out,
    }
    JOGOS_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "
", encoding="utf-8")
    print(f"[OK] jogos.json atualizado com {len(matches_out)} jogos (API-Football por ID).")


if __name__ == "__main__":
    main()
