"""Checks change requests from the dashboard and puts good ones into hub.json. Run by .github/workflows/update.yml.
A request only names things: skin links, YouTube ids and news text. Pictures, authors and titles are looked up here."""
import glob, hashlib, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubfeed
AGENT = {"User-Agent": "wingman-hub"}
SKINS, NEWS, VIDEOS = 6, 2, 8


def read(path, empty):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return empty


def write(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def fingerprint(path):
    """The id GitHub gives this exact file content."""
    with open(path, "rb") as f:
        b = f.read()
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def best_skins(pages=3):
    """War Thunder Live's best aircraft skins of the past month."""
    out = {}
    for page in range(pages):
        ask = {"content": "camouflage", "sort": "rating", "user": "", "period": 30, "searchString": "", "page": page, "featured": 0, "subtype": "all", "vehicleType": "aircraft"}
        with urllib.request.urlopen(urllib.request.Request("https://live.warthunder.com/api/feed/get_regular/", urllib.parse.urlencode(ask).encode(), AGENT), timeout=20) as r:
            posts = json.load(r)["data"]["list"]
        for p in posts:
            if not p.get("images"):
                continue
            im = p["images"][0]
            wide = im["width"] > im["height"]
            url = f"https://live.warthunder.com/post/{int(p['lang_group'])}/en/"
            out[url] = {"about": re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", p["description"]))).strip()[:90],
                        "author": re.sub(r"@\w+$", "", p["author"]["nickname"]), "likes": p["likes"], "downloads": p.get("downloads") or 0,
                        "image": im["src"].replace("_lq/", "/") if wide else im["src"], "small": im["src"], "wide": wide, "url": url}
    return list(out.values())


def video(i, known):
    if not isinstance(i, str) or not re.fullmatch(r"[\w-]{11}", i, re.A):
        raise ValueError("One of the videos isn't a YouTube video.")
    if i in known:
        return known[i]
    page = urllib.parse.quote("https://www.youtube.com/watch?v=" + i, safe="")
    try:
        with urllib.request.urlopen(urllib.request.Request("https://www.youtube.com/oembed?format=json&url=" + page, headers=AGENT), timeout=15) as r:
            d = json.load(r)
    except urllib.error.HTTPError:
        raise ValueError("YouTube won't share one of the videos. It may be private or deleted.")
    image = f"https://i.ytimg.com/vi/{i}/maxresdefault.jpg"
    try:
        urllib.request.urlopen(urllib.request.Request(image, headers=AGENT, method="HEAD"), timeout=15).close()
    except urllib.error.HTTPError:
        image = f"https://i.ytimg.com/vi/{i}/hqdefault.jpg"
    return {"id": i, "title": d["title"][:120], "channel": d["author_name"][:60], "image": image}


def build(ask, now, top):
    """The new hub.json for a request, or ValueError with a reason people can read."""
    if not isinstance(ask, dict):
        raise ValueError("The request couldn't be read.")
    lists = {k: ask.get(k) for k in ("skins", "news", "videos")}
    for (k, v), most in zip(lists.items(), (SKINS, NEWS, VIDEOS)):
        if not isinstance(v, list) or len(v) > most:
            raise ValueError(f"The list of {k} is missing or too long.")
    if not lists["skins"]:
        raise ValueError("Choose at least one skin.")
    # What is already on the page wins over the monthly list, so its details don't change by themselves.
    known = {s["url"]: s for s in top + now["skins"]}
    new = {"skins": [], "news": lists["news"], "videos": []}
    for s in lists["skins"]:
        if not isinstance(s, dict) or not isinstance(s.get("url"), str) or s["url"] not in known:
            raise ValueError("One of the skins is no longer in the monthly list. Reload the dashboard and choose again.")
        new["skins"].append({**known[s["url"]], "plane": s.get("plane"), "name": s.get("name")})
    had = {v["id"]: v for v in now["videos"]}
    new["videos"] = [video(i, had) for i in lists["videos"]]
    if any(not isinstance(n, dict) for n in lists["news"]):
        raise ValueError("A news post couldn't be read.")
    ok = hubfeed.tidy(new)
    for k, what in (("skins", "skin needs its plane and name"), ("news", "news post needs a title and a link from an allowed site"), ("videos", "video is missing something")):
        if len(ok[k]) != len(new[k]) or k == "skins" and any(not s["plane"] for s in ok[k]):
            raise ValueError(f"A {what}.")
    return ok


def main():
    who, notes = re.sub(r"[^\w\[\]-]", "", os.environ.get("WHO", ""))[:60] or "someone", []
    if os.environ.get("LOOK_UP_SKINS") == "true" or not os.path.exists("docs/top.json"):
        try:
            top = best_skins()
            if top:
                write("docs/top.json", {"at": int(time.time()), "skins": top})
                notes.append("Refresh the list of skins")
        except Exception as e:  # the old list stays
            print("skins not refreshed:", e)
    for path in sorted(glob.glob("requests/*.json")):
        name = os.path.basename(path)[:-5]
        try:
            if os.path.islink(path) or os.path.getsize(path) > 20000:
                raise ValueError("The request is too big.")
            ask = read(path, None)
            if not isinstance(ask, dict):
                raise ValueError("The request couldn't be read.")
            if ask.get("base") != fingerprint("hub.json"):
                raise ValueError("Someone else published in the meantime. Reload the dashboard and make your changes again.")
            write("hub.json", build(ask, hubfeed.tidy(read("hub.json", {})), read("docs/top.json", {}).get("skins", [])))
            result, note = {"ok": True, "text": "Published."}, f"Update the front page, by {who}"
        except ValueError as e:
            result, note = {"ok": False, "text": str(e)}, f"Refuse a change by {who}"
        except Exception as e:
            print(repr(e))
            result, note = {"ok": False, "text": "Something didn't answer, so nothing was changed. Try again in a few minutes."}, f"Refuse a change by {who}"
        os.remove(path)
        write("last.json", {"request": name[:80], "by": who, "at": int(time.time()), **result})
        print(name, result)
        notes.append(note)
    with open(".message", "w", encoding="utf-8") as f:
        f.write("; ".join(notes) or "Update")


if __name__ == "__main__":
    main()
