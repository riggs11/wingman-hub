"""What the hub shows, from one small file online, so the front page changes for everyone without a Wingman update.
In live_map.py:  if path == "/hub.json": return self.reply(200, "application/json", json.dumps(hubfeed.latest()).encode())
Only words, links and pictures come from the file, never code. Everything is checked here; show it with textContent."""
import json, os, re, sys, threading, time, urllib.request
from urllib.parse import urlsplit
URL = "https://raw.githubusercontent.com/riggs11/wingman-hub/main/hub.json"
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
PICTURES = ("cdn-live.warthunder.com", "raw.githubusercontent.com", "static.wixstatic.com")
LINKS = ("live.warthunder.com", "warthunder.com", "www.deckcrewteam.org", "deckcrewteam.org", "github.com", "discord.gg", "www.youtube.com", "youtu.be", "www.nexusmods.com")
lock, saved = threading.Lock(), {"at": 0, "data": None}

def link(u, hosts):
    p = urlsplit(u) if isinstance(u, str) else None
    return u[:400] if p and p.scheme == "https" and p.netloc in hosts else None

def tidy(raw):
    """Keep only what is expected; drop anything odd."""
    word = lambda v, n: v.strip()[:n] if isinstance(v, str) else ""
    num = lambda v: v if type(v) is int and 0 <= v < 10**9 else 0
    out = {"skins": [], "news": [], "videos": []}
    for s in (raw.get("skins") or [])[:6]:
        c = {"plane": word(s.get("plane"), 24), "name": word(s.get("name"), 40), "author": word(s.get("author"), 60), "likes": num(s.get("likes")), "downloads": num(s.get("downloads")),
             "image": link(s.get("image"), PICTURES), "small": link(s.get("small") or s.get("image"), PICTURES), "wide": s.get("wide") is True, "url": link(s.get("url"), LINKS)}
        if c["name"] and c["author"] and c["image"] and c["small"] and c["url"]:
            out["skins"].append(c)
    for n in (raw.get("news") or [])[:2]:
        c = {"title": word(n.get("title"), 90), "text": word(n.get("text"), 260), "date": n["date"] if type(n.get("date")) is int and 0 < n["date"] < 10**11 else None, "url": link(n.get("url"), LINKS), "kind": "crew"}
        if c["title"] and c["url"]:
            out["news"].append(c)
    for v in (raw.get("videos") or [])[:8]:
        i = v.get("id")
        c = {"title": word(v.get("title"), 120), "channel": word(v.get("channel"), 60), "image": link(v.get("image"), ("i.ytimg.com",))}
        if isinstance(i, str) and re.fullmatch(r"[\w-]{11}", i, re.A) and c["title"] and c["channel"] and c["image"]:
            out["videos"].append({"id": i, **c, "url": "https://www.youtube.com/watch?v=" + i})
    return out

def latest(url=URL):
    """Checked at most every 30 minutes. Offline, it keeps the last good copy, or the hub.json that came with Wingman."""
    with lock:
        if saved["data"] is None:
            try:
                with open(os.path.join(HERE, "hub.json"), encoding="utf-8") as f:
                    saved["data"] = tidy(json.load(f))
            except (OSError, ValueError, AttributeError):
                saved["data"] = {"skins": [], "news": [], "videos": []}
        if time.time() - saved["at"] > 1800:
            saved["at"] = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "wingman-hub"}), timeout=6) as r:
                    new = tidy(json.loads(r.read(200_000)))
                if new["skins"]:
                    saved["data"] = new
            except Exception:
                saved["at"] = time.time() - 1620  # try again in three minutes
        return saved["data"]
