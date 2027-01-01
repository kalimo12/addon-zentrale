"""Holt die öffentlichen CurseForge-Daten aller Addons von Kalimo.

Läuft auf GitHub Actions (siehe .github/workflows/daten.yml) und schreibt
data.json, changes.json und tr.json in den Ordner aus dem ersten Argument.
Braucht nur Python, keine Zusatzpakete und keine Schlüssel.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

AUTHOR = "kalimo"
OUT = sys.argv[1] if len(sys.argv) > 1 else "d"
HERE = os.path.dirname(os.path.abspath(__file__))
CF = "https://www.curseforge.com"
UA = {"User-Agent": "Mozilla/5.0 (Kalimo Addon-Zentrale; +https://discord.gg/C7a5EXKqH8)"}
BERLIN = ZoneInfo("Europe/Berlin")
# off: Downloads von Dateien, die auf CurseForge nicht mehr gelistet sind (Stand 1.1.2027).
# tab: ob Kommentare auf der Projektseite eingeschaltet sind.
ADDONS = [
    {"id": "waystone", "pid": 1744819, "slug": "waystone-forever-bis", "name": "Waystone", "sub": "BiS, Dungeon-Journal, Simulation", "off": 626, "tab": True,
     "logo": "https://media.forgecdn.net/avatars/thumbnails/2341/880/256/256/639338268080448948.webp"},
    {"id": "hawkstring", "pid": 1853681, "slug": "hawkstring-auto-shot-swing-timer-for-hunters", "name": "Hawkstring", "sub": "Auto-Shot-Timer für Jäger", "off": 0, "tab": False,
     "logo": "https://media.forgecdn.net/avatars/thumbnails/2272/484/256/256/639320800521961871.png"},
    {"id": "shadowblades", "pid": 1807854, "slug": "shadowblades-hud", "name": "ShadowBlades HUD", "sub": "HUD für Schurken, von Invisuria", "off": 0, "tab": True,
     "logo": "https://media.forgecdn.net/avatars/thumbnails/2370/816/256/256/639343467666473307.png"},
    {"id": "combosmith", "pid": 1913518, "slug": "combosmith", "name": "Combosmith", "sub": "Combos und Makros", "off": 0, "tab": True,
     "logo": "https://media.forgecdn.net/avatars/thumbnails/2355/94/256/256/639340829382799086.png"},
    {"id": "runerivals", "pid": 1902766, "slug": "rune-rivals", "name": "Rune Rivals", "sub": "Kartenduelle und Match-3", "off": 0, "tab": True,
     "logo": "https://media.forgecdn.net/avatars/thumbnails/2340/162/256/256/639337905580610614.png"},
    {"id": "holdfast", "pid": 1903331, "slug": "holdfast-battleground-timers-callouts", "name": "Holdfast", "sub": "Schlachtfeld-Timer", "off": 8, "tab": True,
     "logo": "https://media.forgecdn.net/avatars/thumbnails/2340/977/256/256/639338082926254202.png"},
    {"id": "threat", "pid": 1768719, "slug": "kalimo-threat", "name": "Classic Threat Reworked", "sub": "Bedrohungsanzeige für Classic Era", "off": 0, "tab": False,
     "logo": "https://media.forgecdn.net/avatars/thumbnails/2152/707/256/256/639286909190217974.png"},
]
problems = []


def get(url, accept="*/*", tries=2):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, "Accept": accept}), timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if n + 1 == tries:
                raise
            time.sleep(3)


def api(path):
    return json.loads(get(CF + "/api/v1" + path, "application/json"))


def load(name, default):
    for folder in (OUT, HERE):
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return default


def save(name, data):
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, os.path.join(OUT, name))


def text_of(t):
    """HTML zu einfachem Text: '## ' für Überschriften, '• ' für Listen."""
    t = (t or "").replace("\r", "")
    t = re.sub(r"(?is)<h[1-6][^>]*>(.*?)</h[1-6]>", r"\n## \1\n", t)
    t = re.sub(r"(?is)<li[^>]*>", "\n• ", t)
    t = re.sub(r"(?is)<br\s*/?>|</(p|li|ul|ol|div|blockquote)>|<p[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"(?s)<[^>]+>", "", t)).replace("\xa0", " ").replace("**", "")
    t = re.sub(r"[ \t]+\n|\n[ \t]+", "\n", t)
    t = re.sub(r"•\s*\n+", "• ", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def version_of(name):
    m = re.search(r"(\d+)[_.](\d+)(?:[_.](\d+))?(?:[_.](\d+))?(-beta|-alpha)?", name or "")
    return ".".join(p for p in m.groups()[:4] if p) + (m.group(5) or "") if m else (name or "?")


def widget(ref):
    """CFWidget kennt Gesamtzahl und Logo, hinkt aber etwas hinterher."""
    return json.loads(get(f"https://api.cfwidget.com/{ref}", "application/json"))


def files_of(pid):
    out, page = [], 0
    while page < 10:
        j = api(f"/mods/{pid}/files?pageIndex={page}&pageSize=50&sort=dateCreated&sortDescending=true")
        out += j["data"]
        if not j["data"] or len(out) >= j["pagination"]["totalCount"]:
            break
        page += 1
    return [{"i": f["id"], "v": version_of(f.get("fileName")), "f": f.get("fileName"), "at": f["dateCreated"],
             "n": f["totalDownloads"], "mb": round(f.get("fileLength", 0) / 1048576, 1), "g": (f.get("gameVersions") or [""])[0]} for f in out]


def comments_of(pid, addon):
    threads, page = [], 0
    while page < 20:
        j = api(f"/mods/{pid}/comments?page={page}&size=20")
        if not j["data"]:
            break
        for c in j["data"]:
            msgs = []

            def walk(x, to=None):
                a = x["author"]
                name = a.get("displayName") or a.get("username") or "?"
                msgs.append({"i": x["id"], "a": name, "me": name.lower() == AUTHOR, "to": to,
                             "at": int(float(x["datePosted"]) / 1000), "t": text_of(x.get("body") or x.get("text"))})
                for y in x.get("replies") or []:
                    walk(y, name)

            walk(c)
            msgs.sort(key=lambda m: m["at"])
            threads.append({"i": c["id"], "addon": addon, "pin": bool(c.get("isPinned")), "m": msgs})
        page += 1
        time.sleep(0.3)
    return threads


def discover(known):
    """Neue Addons des Autors tauchen von selbst auf."""
    try:
        for x in widget(f"author/search/{AUTHOR}").get("projects", []):
            if x["id"] not in known:
                w = widget(x["id"])
                url = (w.get("urls") or {}).get("curseforge") or (w.get("urls") or {}).get("project") or ""
                slug = url.rstrip("/").split("/")[-1]
                if "/wow/addons/" not in url:
                    continue
                name = re.split(r"\s+[–—-]\s+", w.get("title") or slug)
                yield {"id": slug, "pid": x["id"], "slug": slug, "name": name[0], "sub": name[1] if len(name) > 1 else "", "off": 0, "tab": True, "logo": w.get("thumbnail")}
    except Exception as e:  # noqa: BLE001
        print("Suche nach neuen Addons:", e)


def translate(text):
    """Kostenloser Dienst MyMemory, ohne Schlüssel. Nur öffentliche Kommentartexte."""
    lang = "ru" if re.search(r"[а-яА-Я]", text) else "en"
    body = re.split(r"(?m)^(?:Stack:|Locals:|Time: )", text)[0][:1800]
    parts, cur = [], ""
    for s in re.split(r"(?<=[.!?\n])\s*", body):
        if len((cur + " " + s).encode()) > 430 and cur:
            parts.append(cur)
            cur = s
        else:
            cur = (cur + " " + s).strip()
    if cur:
        parts.append(cur)
    out = []
    for s in parts:
        j = json.loads(get("https://api.mymemory.translated.net/get?" + urllib.parse.urlencode({"q": s[:480], "langpair": lang + "|de"})))
        if str(j.get("responseStatus")) != "200":
            raise RuntimeError(j.get("responseDetails"))
        out.append(html.unescape(j["responseData"]["translatedText"]))
        time.sleep(1)
    return " ".join(out).strip()


def main():
    now = dt.datetime.now(dt.timezone.utc)
    old = load("data.json", {})
    changes = load("changes.json", {})
    tr = load("tr.json", {})
    with open(os.path.join(HERE, "tr.json"), encoding="utf-8") as f:
        tr.update(json.load(f))  # von Hand geprüfte Übersetzungen gehen vor
    prev = {a["id"]: a for a in old.get("addons", [])}
    oldthreads = old.get("threads", [])
    extra = [{k: a[k] for k in ("id", "pid", "slug", "name", "sub", "off", "tab", "logo")} for a in old.get("addons", []) if a["id"] not in {x["id"] for x in ADDONS}]
    todo = ADDONS + extra
    todo += list(discover({a["pid"] for a in todo}))
    addons, threads, ok = [], [], 0
    for a in todo:
        p = prev.get(a["id"], {})
        r = {**p, **a, "off": max(a["off"], p.get("off", 0))}
        try:
            r["files"] = files_of(a["pid"])
            ids = {f["i"] for f in r["files"]}
            r["off"] += sum(f["n"] for f in p.get("files", []) if f["i"] not in ids)  # gelöschte Dateien zählen weiter
            ok += 1
        except Exception as e:  # noqa: BLE001
            problems.append(f"{a['name']}: Versionen ({e})")
        r.setdefault("files", [])
        r["dl"] = max(p.get("dl", 0), r["off"] + sum(f["n"] for f in r["files"]))
        try:
            w = widget(a["pid"])
            r["dl"] = max(r["dl"], int((w.get("downloads") or {}).get("total") or 0))
            if str(w.get("thumbnail", "")).startswith("https://media.forgecdn.net/"):
                r["logo"] = w["thumbnail"]
        except Exception as e:  # noqa: BLE001
            print(a["name"], "CFWidget:", e)
        try:
            mine = comments_of(a["pid"], a["id"])
            threads += mine
            r["tab"] = a["tab"] or bool(mine)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{a['name']}: Kommentare ({e})")
            threads += [t for t in oldthreads if t["addon"] == a["id"]]
        addons.append(r)
        time.sleep(0.5)
    if not ok:
        print("CurseForge war nicht erreichbar, der alte Stand bleibt.", problems)
        sys.exit(1)

    for a in addons:
        for f in a["files"][:15]:
            if str(f["i"]) in changes:
                continue
            try:
                raw = get(f"{CF}/api/v1/mods/{a['pid']}/files/{f['i']}/change-log", "application/json")
                try:
                    j = json.loads(raw)
                    if isinstance(j, dict):
                        j = j.get("data", j)
                    if isinstance(j, dict):
                        j = j.get("changelogBody") or j.get("changelog") or j.get("changeLog") or ""
                    raw = j if isinstance(j, str) else ""
                except ValueError:
                    pass
                changes[str(f["i"])] = text_of(raw)
                time.sleep(0.4)
            except Exception as e:  # noqa: BLE001
                if "404" in str(e):
                    changes[str(f["i"])] = ""  # ohne Änderungsliste hochgeladen
                else:
                    problems.append(f"{a['name']} {f['v']}: Änderungsliste ({e})")

    budget = 8
    for t in sorted(threads, key=lambda t: -t["m"][-1]["at"]):
        for m in t["m"]:
            k = str(m["i"])
            if m["me"] or k in tr or not budget or len(re.findall(r"(?i)\b(und|ich|nicht|ist|das)\b", m["t"])) > 2:
                continue
            budget -= 1
            try:
                tr[k] = translate(m["t"])
            except Exception as e:  # noqa: BLE001
                print("Übersetzung:", e)
                budget = 0
    for t in threads:
        for m in t["m"]:
            if str(m["i"]) in tr:
                m["de"] = tr[str(m["i"])]

    total = {a["id"]: a["dl"] for a in addons}
    hist = old.get("hist", {})
    hist[now.astimezone(BERLIN).strftime("%Y-%m-%d")] = total
    recent = [x for x in old.get("recent", []) if x[0] > now.timestamp() - 3 * 86400]
    if not recent or recent[-1][1] != total:
        recent.append([int(now.timestamp()), total])
    save("data.json", {"at": int(now.timestamp()), "addons": addons, "threads": threads, "hist": hist, "recent": recent, "problems": problems})
    save("changes.json", changes)
    save("tr.json", tr)
    print("Downloads", sum(total.values()), total)
    print("Kommentare", sum(len(t["m"]) for t in threads), "| Versionen", sum(len(a["files"]) for a in addons), "| Änderungslisten", len(changes), "| Übersetzungen", len(tr))
    print("Probleme:", problems or "keine")


if __name__ == "__main__":
    main()
