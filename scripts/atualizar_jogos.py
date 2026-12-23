import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
now_brt = datetime.now(BRT)
updated_label = now_brt.strftime("%d/%m/%Y %H:%M • Brasília")

# Mantém uma janela de sete dias. São até 7 chamadas por execução; com duas
# execuções diárias, o consumo normal fica em até 14 chamadas/dia.
DAYS_AHEAD = 7
JOGOS_PATH = Path(__file__).resolve().parents[1] / "jogos.json"
API_KEY = os.environ.get("FOOTBALL_API_KEY", "").strip()
BASE_URL = "https://v3.football.api-sports.io"

# IDs de equipes principais (primeiros times masculinos) na API-Football.
# A lista é deliberadamente explícita para não trazer todas as partidas do mundo.
ALLOWED_TEAM_IDS = {
    # Brasil
    127, 121, 120, 124, 133, 126, 131, 128, 1062, 135, 130, 119, 134, 118, 154,
    # Inglaterra
    42, 49, 40, 50, 33, 47,
    # Espanha
    541, 529, 530,
    # Itália
    505, 489, 496, 492, 497,
    # Alemanha
    157, 165, 168,
    # França: somente PSG e Monaco
    85, 91,
    # Arábia Saudita: somente os três clubes solicitados
    2932, 2939, 2938,
    # Turquia
    645, 611, 549,
}

EXCLUDED_COMPETITION_TERMS = (
    "women", "woman", "feminine", "feminino", "feminina",
    "u19", "u-19", "u20", "u-20", "u21", "u-21", "u23", "u-23",
    "youth", "junior", "reserve", "reserves", "academy",
)

COUNTRY_FLAGS = {
    "Brazil": "🇧🇷", "England": "🏴", "Spain": "🇪🇸", "Italy": "🇮🇹",
    "Germany": "🇩🇪", "France": "🇫🇷", "Saudi-Arabia": "🇸🇦",
    "Saudi Arabia": "🇸🇦", "Turkey": "🇹🇷", "Europe": "🇪🇺",
    "World": "🌍", "South-America": "🌎", "South America": "🌎",
}

LIVE_STATUSES = {"1H", "HT", "2H", "ET", "P", "LIVE", "INT", "BT"}
FINISHED_STATUSES = {"FT", "AET", "PEN", "AWD", "WO"}


def api_get(path: str):
    if not API_KEY:
        raise RuntimeError("FOOTBALL_API_KEY não configurada nos Secrets do repositório.")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        headers={"x-apisports-key": API_KEY, "Accept": "application/json", "User-Agent": "GuiaDeTransmissoes/2.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
    errors = payload.get("errors")
    if errors:
        raise RuntimeError(f"API-Football retornou erro: {errors}")
    return payload.get("response") or []


def load_current_json():
    if not JOGOS_PATH.exists():
        return {"pinned_matches": [], "matches": []}
    try:
        data = json.loads(JOGOS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"pinned_matches": [], "matches": []}
    except (OSError, json.JSONDecodeError):
        return {"pinned_matches": [], "matches": []}


def is_excluded_competition(name: str) -> bool:
    normalized = (name or "").casefold()
    return any(term in normalized for term in EXCLUDED_COMPETITION_TERMS)


def make_match(item):
    fixture = item.get("fixture") or {}
    league = item.get("league") or {}
    teams = item.get("teams") or {}
    goals = item.get("goals") or {}
    status = fixture.get("status") or {}
    home = teams.get("home") or {}
    away = teams.get("away") or {}

    fixture_date = fixture.get("date")
    if not fixture_date:
        return None
    dt = datetime.fromisoformat(str(fixture_date).replace("Z", "+00:00")).astimezone(BRT)
    league_name = (league.get("name") or "Competição").strip()
    country = (league.get("country") or "").strip()
    short_status = (status.get("short") or "NS").upper()

    entry = {
        "fixture_id": fixture.get("id"),
        "league_id": league.get("id"),
        "league": league_name,
        "country": country,
        "flag": COUNTRY_FLAGS.get(country, "⚽"),
        "leagueLogo": league.get("logo") or "",
        "iso_date": dt.strftime("%Y-%m-%d"),
        "date": dt.strftime("%d/%m"),
        "time": dt.strftime("%H:%M"),
        "home_id": home.get("id"),
        "away_id": away.get("id"),
        "home": (home.get("name") or "").strip(),
        "away": (away.get("name") or "").strip(),
        "home_logo": (home.get("logo") or "").strip(),
        "away_logo": (away.get("logo") or "").strip(),
        "homeLogo": (home.get("logo") or "").strip(),
        "awayLogo": (away.get("logo") or "").strip(),
        "status_short": short_status,
        "status_long": status.get("long") or "",
        "elapsed": status.get("elapsed"),
        # API-Football não fornece emissora/transmissão no endpoint de fixtures.
        # Não inventar canais: a interface exibirá transmissão não confirmada.
        "channels": [],
        "broadcast_status": "unconfirmed",
    }

    gh, ga = goals.get("home"), goals.get("away")
    if gh is not None and ga is not None and short_status != "NS":
        entry["score"] = f"{gh} - {ga}"
    if short_status in LIVE_STATUSES and status.get("elapsed") is not None:
        entry["live_minute"] = f"{status['elapsed']}'"
    elif short_status == "HT":
        entry["live_minute"] = "Intervalo"
    elif short_status in FINISHED_STATUSES:
        entry["live_minute"] = "FIM"
    elif short_status == "PST":
        entry["status_label"] = "Adiado"
    elif short_status == "CANC":
        entry["status_label"] = "Cancelado"
    return entry


def main():
    current = load_current_json()
    matches_by_id = {}
    successful_days = 0
    failed_days = 0

    for offset in range(DAYS_AHEAD):
        day = (now_brt + timedelta(days=offset)).strftime("%Y-%m-%d")
        try:
            items = api_get(f"/fixtures?date={day}&timezone=America/Sao_Paulo")
            successful_days += 1
            print(f"[INFO] {day}: {len(items)} partidas recebidas.")
        except Exception as exc:
            failed_days += 1
            print(f"[WARN] Falha ao consultar {day}: {exc}")
            continue

        for item in items:
            league = item.get("league") or {}
            if is_excluded_competition(league.get("name", "")):
                continue
            teams = item.get("teams") or {}
            home = teams.get("home") or {}
            away = teams.get("away") or {}
            if home.get("id") not in ALLOWED_TEAM_IDS and away.get("id") not in ALLOWED_TEAM_IDS:
                continue
            match = make_match(item)
            if match and match.get("fixture_id"):
                matches_by_id[match["fixture_id"]] = match

    # Se todas as consultas falharem, não sobrescreve o último JSON válido.
    if successful_days == 0:
        print("[ERRO] Nenhum dia consultado com sucesso; mantendo jogos.json anterior.")
        raise SystemExit(1)

    matches_out = sorted(matches_by_id.values(), key=lambda m: (m["iso_date"], m["time"], m["league"]))
    pinned = [m for m in matches_out if "flamengo" in (m["home"] + " " + m["away"]).casefold()]
    output = {
        "updated_at": updated_label,
        "timezone": "America/Sao_Paulo",
        "window_days": DAYS_AHEAD,
        "successful_days": successful_days,
        "failed_days": failed_days,
        "pinned_matches": pinned,
        "matches": matches_out,
    }
    JOGOS_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] {len(matches_out)} partidas selecionadas; {len(pinned)} do Flamengo.")
    print("[INFO] Transmissões não são fornecidas pelo endpoint consultado; nenhuma emissora foi inventada.")


if __name__ == "__main__":
    main()
