"""Gera o jogos.json. API-Football (chave deste guia) + agenda pública da Sporty.live."""
import json, os, re, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRT = timezone(timedelta(hours=-3))
AGORA = datetime.now(BRT)
RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "jogos.json"
API_KEY = os.environ.get("FOOTBALL_API_KEY", "").strip()
CLAUDE_KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
DIAS_AGENDA = 30
MEDIA = "https://media.api-sports.io/football"

# id API-Football -> nomes aceitos (normalizados). Para incluir um clube, some uma linha.
BRASIL = {127: ["flamengo"], 121: ["palmeiras"], 131: ["corinthians"], 126: ["sao paulo"], 128: ["santos"],
          124: ["fluminense"], 120: ["botafogo"], 133: ["vasco", "vasco da gama"], 130: ["gremio"],
          119: ["internacional"], 135: ["cruzeiro"], 1062: ["atletico mineiro", "atletico mg"]}
EUROPA = {42: ["arsenal"], 49: ["chelsea"], 40: ["liverpool"], 50: ["manchester city"], 33: ["manchester united"],
          47: ["tottenham", "tottenham hotspur"], 541: ["real madrid"], 529: ["barcelona"],
          530: ["atletico madrid", "atletico de madrid"], 496: ["juventus"], 489: ["ac milan", "milan"],
          505: ["inter", "inter milan", "internazionale"], 492: ["napoli", "ssc napoli"], 497: ["roma", "as roma"],
          157: ["bayern munich", "bayern munchen", "bayern"], 165: ["borussia dortmund"],
          168: ["bayer leverkusen", "bayer 04 leverkusen"], 85: ["psg", "paris saint germain"],
          91: ["monaco", "as monaco"]}
# nomes em português usados pela fonte de canais
for i, nomes in {157: ["bayern de munique"], 505: ["inter de milao"], 530: ["atletico de madri"],
                 492: ["napoles"], 85: ["paris saint germain"]}.items():
    if i in EUROPA:
        EUROPA[i] += [n.lower() for n in nomes]
TIMES = {**BRASIL, **EUROPA}
CANAIS_HOJE = "https://raw.githubusercontent.com/sants2tech/sants-jogos-do-dia/main/data/jogos-hoje.json"

# nome na Sporty (normalizado) -> (nome exibido, id do campeonato na API-Football)
LIGAS = {"premier league": ("Premier League", 39), "fa cup": ("FA Cup", 45), "efl cup": ("Copa da Liga Inglesa", 48),
         "fa community shield": ("Supercopa da Inglaterra", 528), "laliga": ("La Liga", 140),
         "copa del rey": ("Copa do Rei", 143), "supercopa de espana": ("Supercopa da Espanha", 556),
         "spanish super cup": ("Supercopa da Espanha", 556), "serie a": ("Serie A (Itália)", 135),
         "coppa italia": ("Copa da Itália", 137), "supercoppa italiana": ("Supercopa da Itália", 547),
         "italian super cup": ("Supercopa da Itália", 547), "bundesliga": ("Bundesliga", 78),
         "dfb pokal": ("Copa da Alemanha", 81), "german super cup": ("Supercopa da Alemanha", 529),
         "ligue 1": ("Ligue 1", 61), "coupe de france": ("Copa da França", 66),
         "trophee des champions": ("Supercopa da França", 526), "champions league": ("Champions League", 2),
         "uefa champions league": ("Champions League", 2), "europa league": ("Europa League", 3),
         "uefa conference league": ("Conference League", 848), "uefa super cup": ("Supercopa da UEFA", 531),
         "fifa club world cup": ("Mundial de Clubes", 15), "fifa intercontinental cup": ("Copa Intercontinental", 1168),
         "club friendlies": ("Amistoso", 667), "international friendlies": ("Amistoso", 667)}

# Lista fechada: só emissoras e plataformas que transmitem no Brasil. (padrão, nome exibido)
EMISSORAS = [(r"(tv )?globo", "Globo"), (r"sportv( ?[234])?", "SporTV"), (r"premiere( ?\d| fc)?", "Premiere"),
             (r"ge ?tv", "GE TV"), (r"(tv )?record( ?tv)?", "Record"), (r"band", "Band"), (r"band ?sports", "BandSports"),
             (r"sbt", "SBT"), (r"rede ?tv!?", "RedeTV!"), (r"tv brasil", "TV Brasil"), (r"caz[eé] ?tv", "CazéTV"),
             (r"sporty ?net\+?( ?\d)?", "SportyNet"), (r"(canal )?goat( tv)?", "Canal GOAT"), (r"x ?sports", "Xsports"),
             (r"n ?sports", "N Sports"), (r"jovem pan( esportes)?", "Jovem Pan"), (r"globoplay", "Globoplay"), (r"rom[aá]rio ?tv", "Romário TV"), (r"espn( ?[2-6])?", "ESPN"),
             (r"disney ?(\+|plus)( premium)?", "Disney+"), (r"tnt( sports)?", "TNT Sports"), (r"space", "Space"),
             (r"(hbo )?max", "HBO Max"), (r"(amazon )?prime( video)?", "Prime Video"), (r"paramount ?(\+|plus)", "Paramount+")]

# Quem tem direitos no Brasil, por id de campeonato (temporada 2026/27). REVISAR a cada temporada.
DIREITOS_BR = {39: ["ESPN", "Disney+", "CazéTV"], 140: ["CazéTV"], 135: ["ESPN", "Disney+", "CazéTV", "SportyNet"],
               78: ["SporTV", "CazéTV", "Canal GOAT", "Xsports"], 61: ["CazéTV", "Xsports"],
               2: ["TNT Sports", "HBO Max", "SBT", "Space"], 3: ["CazéTV"], 848: ["CazéTV"],
               45: ["ESPN", "Disney+"], 48: ["ESPN", "Disney+"], 143: ["ESPN", "Disney+"], 81: ["ESPN", "Disney+"],
               137: ["SportyNet"],
               71: ["Globo", "GE TV", "SporTV", "Premiere", "Record", "CazéTV", "Prime Video"],
               73: ["Globo", "GE TV", "SporTV", "Premiere", "Prime Video"],
               13: ["Globo", "GE TV", "SporTV", "ESPN", "Disney+", "Paramount+"]}


def canal_br(nome):
    """Devolve o nome padronizado se for emissora brasileira; senão, None."""
    n = re.sub(r"^\s*transmiss[aã]o:\s*|\s*\((brazil|brasil|youtube)\)|\s+(brasil|brazil|(no )?youtube)\s*$", "",
               str(nome or ""), flags=re.I).strip()
    n = re.sub(r"^youtube(?:\s*[(:/-]\s*|\s+)(.+?)\)?$", r"\1", n, flags=re.I)
    for padrao, exibido in EMISSORAS:
        if re.fullmatch(padrao, n, re.I):
            numero = re.search(r" ?([2-6])$", n)  # mantém ESPN 4, SporTV 3 etc.
            return f"{exibido} {numero[1]}" if numero and exibido in ("ESPN", "SporTV", "Premiere") else exibido
    return None


def canais_br(nomes):
    return list(dict.fromkeys(c for c in map(canal_br, nomes) if c))


def completar_canais(jogos):
    """Sem canal confirmado para o jogo: mostra os detentores do campeonato, marcados como prováveis."""
    for m in jogos:
        if m.get("channels_status") == "provavel":
            m["channels"] = []
        m["channels"] = canais_br(m["channels"])
        m["channels_status"] = "confirmado" if m["channels"] else "indefinido"
        if not m["channels"] and m.get("league_id") in DIREITOS_BR:
            m["channels"], m["channels_status"] = list(DIREITOS_BR[m["league_id"]]), "provavel"


_BASE_FEM = re.compile(r"women|femin|\bu[- ]?(15|17|19|20|21|23)\b|\bsub[- ]?\d\d|youth|junior|juvenil|"
                       r"aspirantes|copinha|copa sao paulo|\bW$", re.I)

# A agenda marca até NBA e NBB como "Futebol": só vale competição desta lista. Para incluir uma, some aqui.
COMP_FUTEBOL = re.compile(
    r"brasileir|copa do brasil|supercopa|libertadores|copa sul americana|recopa|carioca|paulista|mineiro|gaucho|"
    r"premier league|fa cup|efl cup|community shield|la ?liga|copa del rey|copa do rei|serie a|coppa italia|"
    r"bundesliga|dfb pokal|ligue 1|coupe de france|champions league|liga dos campeoes|europa league|"
    r"conference league|mundial de clubes|club world cup|intercontinental|amistoso|friendl")
OUTRO_ESPORTE = re.compile(r"basquete|basket|\bnb[ab]\b|volei|volley|futsal|handebol|futebol americano|\bnfl\b|beach")


def sem_acento(texto):
    v = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return v.lower().replace("-", " ")


def base_ou_fem(texto):
    v = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return bool(_BASE_FEM.search(v))


def futebol_principal(x):
    """Jogo da agenda que é futebol de campo, masculino e profissional."""
    texto = " ".join(str(x.get(k) or "") for k in ("titulo", "mandante", "visitante", "categoria", "competicao"))
    comp = sem_acento(x.get("competicao") or x.get("categoria"))
    return bool(COMP_FUTEBOL.search(comp)) and not OUTRO_ESPORTE.search(sem_acento(texto)) and not base_ou_fem(texto)


def norm(nome):
    v = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()
    v = re.sub(r"[^a-z0-9]+", " ", v.replace("&", " and "))
    return " ".join(p for p in v.split() if p not in {"fc", "cf", "sc", "afc"})


IDS = {alias: i for i, nomes in TIMES.items() for alias in nomes}
ESCUDOS = {norm(n): u for n, u in json.loads((RAIZ / "scripts/escudos.json").read_text(encoding="utf-8")).items()}


def chave(nome):
    n = norm(nome)
    return IDS.get(n, n)


def escudo(nome):
    i = IDS.get(norm(nome))
    if i:
        return f"{MEDIA}/teams/{i}.png"
    n = norm(nome)
    return ESCUDOS.get(n) or next((u for k, u in ESCUDOS.items() if len(n) > 4 and (n in k or k in n)), "")


def baixar(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "GuiaDeTransmissoes/3.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def jogo(dt, casa, fora, liga, liga_id, logo_casa, logo_fora, origem, **extra):
    return {"iso_date": dt.strftime("%Y-%m-%d"), "date": dt.strftime("%d/%m"), "time": dt.strftime("%H:%M"),
            "kickoff_utc": dt.astimezone(timezone.utc).isoformat(), "home": casa, "away": fora,
            "league": liga, "league_id": liga_id, "leagueLogo": f"{MEDIA}/leagues/{liga_id}.png" if liga_id else "",
            "homeLogo": logo_casa, "awayLogo": logo_fora, "channels": [], "source": origem, "status_short": "NS", **extra}


def da_api(dia):
    """1 requisição. O plano gratuito só libera datas de ontem a amanhã."""
    d = baixar(f"https://v3.football.api-sports.io/fixtures?date={dia}&timezone=America/Sao_Paulo",
               {"x-apisports-key": API_KEY})
    if d.get("errors"):
        raise RuntimeError(d["errors"])
    saida = []
    for x in d.get("response", []):
        casa, fora, liga, fx = x["teams"]["home"], x["teams"]["away"], x["league"], x["fixture"]
        if not ({casa["id"], fora["id"]} & TIMES.keys()):
            continue
        if any(base_ou_fem(t) for t in (liga["name"], casa["name"], fora["name"])):
            continue
        st = fx["status"]["short"]
        extra = {"fixture_id": fx["id"], "status_short": st}
        gols = x.get("goals") or {}
        if gols.get("home") is not None:
            extra["score"] = f"{gols['home']} - {gols['away']}"
        if st in {"1H", "2H", "ET"}:
            extra["live_minute"] = f"{fx['status']['elapsed']}'"
        nome_liga = liga["name"]
        if liga["id"] == 135:
            nome_liga = "Serie A (Itália)"
        elif liga["id"] == 71:
            nome_liga = "Brasileirão Série A"
        saida.append(jogo(datetime.fromisoformat(fx["date"]).astimezone(BRT), casa["name"], fora["name"],
                          nome_liga, liga["id"], casa["logo"], fora["logo"], "api", **extra))
    return saida


def da_sporty(feed):
    jogos = []
    for f in feed["fixtures"]:
        if "football" not in f.get("sport", "").lower() or "american" in f.get("sport", "").lower():
            continue
        partes = re.split(r"\s+vs\.?\s+", f.get("name", ""), maxsplit=1)
        if len(partes) != 2 or base_ou_fem(f["name"] + " " + f.get("competition", "")):
            continue
        if not any(IDS.get(norm(p)) in EUROPA for p in partes):
            continue
        liga = LIGAS.get(norm(f.get("competition"))) or (f.get("competition") or "Futebol", 0)
        dt = datetime.fromisoformat(f["start_utc"].replace("Z", "+00:00")).astimezone(BRT)
        if not AGORA - timedelta(hours=3) <= dt <= AGORA + timedelta(days=DIAS_AGENDA):
            continue
        canais = (f.get("channels_by_market") or {}).get("BR") or []
        jogos.append(jogo(dt, *partes, *liga, escudo(partes[0]), escudo(partes[1]), "sporty",
                          channels=canais_br(canais), broadcast_url=f.get("app_url", "")))
    return jogos


def mesmo_jogo(a, b):
    delta = datetime.fromisoformat(a["kickoff_utc"]) - datetime.fromisoformat(b["kickoff_utc"])
    ta, tb = {chave(a["home"]), chave(a["away"])}, {chave(b["home"]), chave(b["away"])}
    # um clube acompanhado não joga duas vezes em 3 h: basta ele coincidir (Hull x Hull City)
    return abs(delta) <= timedelta(hours=3) and (ta == tb or any(isinstance(i, int) for i in ta & tb))


def canais_do_dia(jogos, dados):
    """Completa a emissora dos jogos de hoje (um clube acompanhado + horário até 30 min de diferença)."""
    total = 0
    for x in dados.get("jogos", []):
        if not futebol_principal(x):
            continue
        ids = {IDS.get(norm(x.get(k))) for k in ("mandante", "visitante")} - {None}
        nomes = canais_br(c.get("nome", "") for c in x.get("canais", []))
        if not ids or not nomes:
            continue
        inicio = datetime.fromisoformat(x["inicio_iso"])
        for m in jogos:
            perto = abs(datetime.fromisoformat(m["kickoff_utc"]) - inicio) <= timedelta(minutes=30)
            if perto and ids & {IDS.get(norm(m["home"])), IDS.get(norm(m["away"]))}:
                m["channels"] = list(dict.fromkeys(m["channels"] + nomes))
                total += 1
    return total


def da_agenda(dados, jogos):
    """Inclui jogos dos clubes acompanhados que as outras fontes não trouxeram (sem precisar de chave)."""
    ids_liga = {"brasileirao": 71, "brasileirao serie a": 71, "copa do brasil": 73,
                "libertadores": 13, "copa libertadores": 13}
    novos = 0
    for x in dados.get("jogos", []):
        casa, fora = x.get("mandante"), x.get("visitante")
        nome = x.get("competicao") or x.get("categoria") or "Futebol"
        if not casa or not fora or not futebol_principal(x):
            continue
        if not {IDS.get(norm(casa)), IDS.get(norm(fora))} - {None}:
            continue
        dt = datetime.fromisoformat(x["inicio_iso"]).astimezone(BRT)
        if dt < AGORA - timedelta(hours=3):
            continue
        liga_id = ids_liga.get(norm(nome)) or LIGAS.get(norm(nome), ("", 0))[1]
        novo = jogo(dt, casa, fora, nome, liga_id, escudo(casa), escudo(fora), "agenda",
                    channels=canais_br(c.get("nome", "") for c in x.get("canais", [])))
        if not any(mesmo_jogo(m, novo) for m in jogos):
            jogos.append(novo)
            novos += 1
    return novos


def pedir_claude(lista):
    """Pesquisa na web as emissoras. Devolve (texto da resposta, URLs que a busca realmente retornou)."""
    pedido = ("Pesquise onde assistir NO BRASIL a cada jogo abaixo (horário de Brasília). Só informe canais que uma "
              "página anuncie para este jogo e esta data; não deduza pelos direitos do campeonato. Responda no fim "
              'apenas com um array JSON: [{"id": 0, "canais": ["ESPN"], "fonte": "URL usada"}]. '
              "Omita jogos sem anúncio.\n" + "\n".join(lista))
    msgs, texto, urls = [{"role": "user", "content": pedido}], "", set()
    for _ in range(4):
        corpo = {"model": "claude-haiku-5-5", "max_tokens": 8000, "messages": msgs,
                 "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 10,
                            "user_location": {"type": "approximate", "country": "BR", "timezone": "America/Sao_Paulo"}}]}
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(corpo).encode(),
                                     {"x-api-key": CLAUDE_KEY, "anthropic-version": "2026-10-21",
                                      "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=240) as r:
            d = json.load(r)
        for b in d["content"]:
            if b["type"] == "text":
                texto += b["text"]
            elif b["type"] == "web_search_tool_result" and isinstance(b["content"], list):
                urls |= {x["url"] for x in b["content"]}
        if d.get("stop_reason") != "pause_turn":
            break
        msgs.append({"role": "assistant", "content": d["content"]})
    return texto, urls


def buscar_canais(jogos, antigos):
    """Confirma canais dos jogos dos próximos 7 dias. O que já foi confirmado é reaproveitado."""
    for m in jogos:
        velho = next((a for a in antigos if a.get("fonte_canal") and mesmo_jogo(a, m)), None)
        if velho and not m["channels"]:
            m.update(channels=velho["channels"], fonte_canal=velho["fonte_canal"], broadcast_url=velho["fonte_canal"])
    pendentes = [m for m in jogos if not m["channels"]
                 and timedelta(0) <= datetime.fromisoformat(m["kickoff_utc"]) - AGORA <= timedelta(days=7)]
    if not pendentes:
        return 0
    if not CLAUDE_KEY:
        return 0  # sem chave: modo gratuito
    total = 0
    for i in range(0, len(pendentes), 8):
        lote = pendentes[i:i + 8]
        texto, urls = pedir_claude([f"{n}: {m['home']} x {m['away']}, {m['league']}, {m['date']}/{m['iso_date'][:4]} "
                                    f"{m['time']}" for n, m in enumerate(lote)])
        achado = re.search(r"\[\s*\{.*\}\s*\]", texto, re.S)
        for item in json.loads(achado[0]) if achado else []:
            n, canais = item.get("id"), canais_br(item.get("canais") or [])
            if isinstance(n, int) and 0 <= n < len(lote) and canais and item.get("fonte") in urls:
                lote[n].update(channels=canais, fonte_canal=item["fonte"], broadcast_url=item["fonte"])
                total += 1
    return total


def agenda_br():
    """Agenda de 3 dias gerada pelo workflow; se não existir, usa a publicada (só hoje)."""
    local = os.environ.get("AGENDA_BR", "")
    if local and Path(local).is_file():
        return json.loads(Path(local).read_text(encoding="utf-8"))
    print("::warning::Agenda de 3 dias indisponível; usando só a de hoje.")
    return baixar(CANAIS_HOJE)


def preservar(jogos, antigos):
    """Mantém os links já achados e os jogos de ontem e de hoje, para os melhores momentos."""
    ontem = (AGORA - timedelta(days=1)).strftime("%Y-%m-%d")
    for a in antigos:
        if not ontem <= a.get("iso_date", "") <= AGORA.strftime("%Y-%m-%d"):
            continue
        novo = next((m for m in jogos if mesmo_jogo(m, a)), None)
        if novo is None:
            if datetime.fromisoformat(a["kickoff_utc"]) <= AGORA:
                jogos.append(a)
            continue
        for k in ("youtubeLiveUrl", "youtubeBroadcaster", "highlightsUrl", "score"):
            if a.get(k):
                novo.setdefault(k, a[k])


def main():
    try:
        antigos = [m for m in json.loads(SAIDA.read_text(encoding="utf-8"))["matches"] if "source" in m]
    except (OSError, ValueError, KeyError):
        antigos = []
    hoje = AGORA.strftime("%Y-%m-%d")
    jogos, erros, ok = [], [], 0

    ontem = (AGORA - timedelta(days=1)).strftime("%Y-%m-%d")
    for dia in (ontem, hoje, (AGORA + timedelta(days=1)).strftime("%Y-%m-%d")):
        try:
            if not API_KEY:
                raise RuntimeError("Secret FOOTBALL_API_KEY não configurado")
            jogos += da_api(dia)
            ok += 1
        except Exception as e:
            erros.append(f"API-Football {dia}: {e}")
            jogos += [m for m in antigos if m["source"] == "api" and m["iso_date"] == dia]

    try:
        sporty = da_sporty(baixar("https://sporty.live/watch/schedule.json"))
        ok += 1
    except Exception as e:
        erros.append(f"Sporty: {e}")
        sporty = [m for m in antigos if m["source"] == "sporty" and m["iso_date"] >= hoje]

    for s in sporty:
        igual = next((m for m in jogos if mesmo_jogo(m, s)), None)
        if igual is None:
            jogos.append(s)
        elif s["channels"]:
            igual["channels"], igual["broadcast_url"] = s["channels"], s.get("broadcast_url", "")

    try:
        agenda = agenda_br()
        print(f"Jogos incluídos pela agenda: {da_agenda(agenda, jogos)}.")
        print(f"Canais do dia aplicados em {canais_do_dia(jogos, agenda)} jogos.")
    except Exception as e:
        erros.append(f"Canais do dia: {e}")

    try:
        print(f"Canais confirmados pela busca: {buscar_canais(jogos, antigos)} jogos.")
    except Exception as e:
        erros.append(f"Busca de canais: {e}")
    completar_canais(jogos)
    preservar(jogos, antigos)

    for e in erros:
        print(f"::warning::{e}")
    if not ok:
        raise SystemExit("Nenhuma fonte respondeu; jogos.json anterior mantido.")

    jogos.sort(key=lambda m: (m["kickoff_utc"], m["league"]))
    SAIDA.write_text(json.dumps({"updated_at": AGORA.strftime("%d/%m/%Y %H:%M • Brasília"), "errors": erros,
                                 "pinned_matches": [], "matches": jogos}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(jogos)} jogos gravados.")


if __name__ == "__main__":
    main()
