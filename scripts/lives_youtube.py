"""Procura lives nos canais oficiais do YouTube e grava o link em jogos.json."""
import json, os, re, sys, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ARQ = Path(__file__).resolve().parent.parent / "jogos.json"
CHAVE = os.environ.get("YOUTUBE_API_KEY", "")
# (nome no guia, @ do canal, texto que o nome do canal precisa conter). A ordem é a prioridade.
CANAIS = [("CazéTV", "@CazeTV", "caze"), ("GE TV", "@getv", "getv"), ("ESPN", "@ESPNBrasil", "espnbrasil"),
          ("TNT Sports", "@TNTSportsBR", "tntsports"), ("Canal GOAT", "@canalgoatbr", "goat"),
          ("SportyNet", "@SportyNetBrasil", "sportynet"), ("Xsports", "@XSportsBrasil", "xsports")]
APELIDOS = {
    "paris saint germain": ["psg"], "atletico madrid": ["atletico de madrid"],
    "bayern munich": ["bayern de munique", "bayern"], "inter milan": ["inter de milao", "internazionale"],
    "ac milan": ["milan"], "monaco": ["mônaco"], "hamburg": ["hamburgo"], "koln": ["colonia"],
    "ipswich town": ["ipswich"], "tottenham hotspur": ["tottenham"], "newcastle united": ["newcastle"],
    "leeds united": ["leeds"], "brighton and hove albion": ["brighton"], "manchester city": ["man city"],
    "manchester united": ["man united"], "atletico mineiro": ["atletico mg"],
}
IGNORAR = re.compile(r"\b(pre jogo|pos jogo|react|melhores momentos|feminino|sub ?\d\d)\b")


def norm(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def cita(titulo, time):
    nomes = [norm(time)] + [norm(a) for a in APELIDOS.get(norm(time), [])]
    return any(f" {n} " in f" {titulo} " for n in nomes)


def quando(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def achar(jogo, videos):
    inicio = quando(jogo["kickoff_utc"])
    for v in videos:
        titulo = norm(v["titulo"])
        if (abs(v["inicio"] - inicio) <= timedelta(hours=2) and not IGNORAR.search(titulo)
                and cita(titulo, jogo["home"]) and cita(titulo, jogo["away"])):
            return v


def api(recurso, **p):
    url = f"https://www.googleapis.com/youtube/v3/{recurso}?" + urllib.parse.urlencode({**p, "key": CHAVE})
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)


def lives(arroba, esperado):
    itens = api("channels", part="snippet,contentDetails", forHandle=arroba).get("items")
    nome = itens[0]["snippet"]["title"] if itens else ""
    if esperado not in norm(nome).replace(" ", ""):
        print(f"::warning::{arroba} não confere (achado: '{nome}'); canal ignorado.")
        return []
    lista = itens[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, pagina = [], ""
    for _ in range(3):  # até 150 vídeos recentes
        r = api("playlistItems", part="contentDetails", playlistId=lista, maxResults=50, pageToken=pagina)
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        pagina = r.get("nextPageToken", "")
        if not pagina:
            break
    saida = []
    for i in range(0, len(ids), 50):
        for v in api("videos", part="snippet,liveStreamingDetails", id=",".join(ids[i:i + 50])).get("items", []):
            d = v.get("liveStreamingDetails", {})
            ini = d.get("actualStartTime") or d.get("scheduledStartTime")
            if ini and v["snippet"].get("liveBroadcastContent") in ("live", "upcoming"):
                saida.append({"id": v["id"], "titulo": v["snippet"]["title"], "inicio": quando(ini)})
    return saida


def main():
    if not CHAVE:
        sys.exit("Falta o secret YOUTUBE_API_KEY")
    dados = json.loads(ARQ.read_text(encoding="utf-8"))
    agora = datetime.now(timezone.utc)
    jogos = [m for m in dados["matches"] if m.get("kickoff_utc")
             and timedelta(hours=-3) <= quando(m["kickoff_utc"]) - agora <= timedelta(hours=24)
             and not m.get("youtubeLiveUrl")]
    if not jogos:
        return print("Nenhum jogo sem link na janela.")
    mudou = 0
    for nome, arroba, esperado in CANAIS:
        try:
            videos = lives(arroba, esperado)
        except Exception as e:  # não imprime a URL, que contém a chave
            print(f"::warning::{nome}: {type(e).__name__} {getattr(e, 'code', '')}")
            continue
        for m in jogos:
            v = not m.get("youtubeLiveUrl") and achar(m, videos)
            if v:
                m["youtubeLiveUrl"] = f"https://www.youtube.com/watch?v={v['id']}"
                m["youtubeBroadcaster"] = nome
                if nome not in m["channels"]:
                    m["channels"].insert(0, nome)
                mudou += 1
                print(f"{m['home']} x {m['away']}: {nome} ({v['titulo']})")
    if mudou:
        ARQ.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{mudou} links gravados.")


if __name__ == "__main__":
    main()
