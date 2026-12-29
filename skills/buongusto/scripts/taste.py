#!/usr/bin/env python3
"""buongusto: a private, local archive of the design work its user already likes.

It joins two things: components from the libraries the user starred on GitHub, and
visual references from the likes and saves the user chose to connect.

A source is read only after the user has said yes to it (`allow`). Everything stays in
one local folder:
  refs.sqlite   index with full-text search
  media/<id>/   downloaded images and videos
  frames/<id>/  extracted frames and contact sheets
  cards/<id>.md analysis cards

Without a command it opens the control panel (panel.py).

Needs Python 3.9+. Optional: gh (GitHub stars), ffmpeg (frames), yt-dlp (videos),
Pillow (contact sheets, palettes).
"""
import argparse
import collections
import concurrent.futures
import hashlib
import html
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

CONFIG = os.path.expanduser(os.environ.get("BUONGUSTO_CONFIG", "~/.config/buongusto/config.json"))
PREFS = os.path.join(os.path.dirname(CONFIG), "preferences.md")  # beside the settings: known even with the archive's disk unplugged
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
TWITTER_EPOCH_MS = 1288834974657  # X post ids carry their date, counted from this moment


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ago(date):
    """'2026-01-31…' -> 'today', '1 day ago', '12 days ago'"""
    if not date:
        return "never"
    days = (datetime.now(timezone.utc).date() - datetime.strptime(date[:10], "%Y-%m-%d").date()).days
    return "today" if days < 1 else f"{days} day{'s' if days > 1 else ''} ago"


# ---------- settings and permissions ----------

def load_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"sources": {}}


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


CFG = load_config()
HOME = os.path.expanduser(os.environ.get("BUONGUSTO_HOME") or CFG.get("home") or "~/.buongusto")
DB = os.path.join(HOME, "refs.sqlite")


def allowed(source):
    # "manual" holds single links the user handed over in person: that is the permission
    return source == "manual" or bool(CFG["sources"].get(source, {}).get("allowed"))


def need(source):
    if not allowed(source):
        die(f"'{source}' is not connected. Ask the user first; if they say yes: taste.py allow {source}")


def mark_read(source):
    """Remember when a source was last read, even if nothing new came out of it."""
    CFG["sources"][source]["read"] = now()[:10]
    save_config(CFG)


def source_name(s):
    s = s.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", s):
        die(f"bad source name: {s}")
    return s


def cmd_setup(args):
    if args.home:
        CFG["home"] = os.path.abspath(os.path.expanduser(args.home))
    CFG.setdefault("home", HOME)
    save_config(CFG)
    print(f"archive: {CFG['home']}\nsettings: {CONFIG}")


def cmd_allow(args):
    s = source_name(args.source)
    CFG["sources"].setdefault(s, {}).update(allowed=True, since=now()[:10])  # boards and last read survive
    save_config(CFG)
    print(f"{s}: connected")


def cmd_deny(args):
    s = source_name(args.source)
    CFG["sources"].setdefault(s, {}).update(allowed=False, since=now()[:10])
    save_config(CFG)
    print(f"{s}: disconnected. What was already saved is kept but no longer used; `forget {s}` deletes it")


def cmd_forget(args):
    s = source_name(args.source)
    db = connect()
    ids = [r["id"] for r in db.execute("SELECT id FROM items WHERE source=?", (s,))]
    if not args.yes:
        die(f"this deletes {len(ids)} items from {s} with their media. Confirm with the user, then add --yes")
    for i in ids:
        db.execute("DELETE FROM fts WHERE id=?", (i,))
        shutil.rmtree(os.path.join(HOME, "media", safe(i)), ignore_errors=True)
        shutil.rmtree(os.path.join(HOME, "frames", safe(i)), ignore_errors=True)
        thumb = os.path.join(HOME, "thumbs", safe(i) + ".jpg")
        if os.path.exists(thumb):
            os.remove(thumb)
    db.execute("DELETE FROM items WHERE source=?", (s,))
    if s == "github":
        db.execute("DELETE FROM components")
    db.commit()
    if CFG["sources"].get(s, {}).pop("boards", None):  # the names of the boards were saved data too
        save_config(CFG)
    print(f"{s}: {len(ids)} items deleted (analysis cards are kept)")


def load_prefs():
    try:
        with open(PREFS, encoding="utf-8") as f:
            return [line[2:].strip() for line in f if line.startswith("- ") and line[2:].strip()]
    except FileNotFoundError:
        return []


def show_prefs():
    prefs = load_prefs()
    if prefs:
        print("PREFERENCES (the user's own words: they come before likes)")
        for n, text in enumerate(prefs, 1):
            print(f"  {n}. {text}")
        print()


def cmd_prefs(args):
    """Lasting taste the user stated in words. A plain list, so it can be edited by hand too."""
    prefs = load_prefs()
    if args.add:
        text = re.sub(r"\s+", " ", args.add).strip()
        if not text:
            die("nothing to save")
        if text.lower() in (p.lower() for p in prefs):
            print(f"already there: {text}")
        else:
            os.makedirs(os.path.dirname(PREFS), exist_ok=True)
            old = open(PREFS, encoding="utf-8").read() if os.path.exists(PREFS) else "# What I like and what I don't\n\n"
            with open(PREFS, "w", encoding="utf-8") as f:
                f.write(old + ("" if old.endswith("\n") else "\n") + f"- {text}\n")
            print(f"saved: {text}")
    elif args.remove is not None:
        if not 1 <= args.remove <= len(prefs):
            die(f"there is no preference {args.remove}: run `prefs` to see the numbers")
        with open(PREFS, encoding="utf-8") as f:
            lines = f.readlines()
        del lines[[i for i, line in enumerate(lines) if line.startswith("- ") and line[2:].strip()][args.remove - 1]]
        with open(PREFS, "w", encoding="utf-8") as f:
            f.writelines(lines)
        print(f"removed: {prefs[args.remove - 1]}")
    elif prefs:
        show_prefs()
        print(f"file: {PREFS}")
    else:
        print("no preferences yet: `prefs --add \"…\"` when the user states a lasting one")


def cmd_sources(args):
    show_prefs()
    missing = "" if os.path.isdir(HOME) else "  (new: it is created with the first import)" if os.path.isdir(os.path.dirname(HOME)) \
        or not CFG.get("home") else "  (cannot be reached: is its disk connected?)"
    print(f"archive: {HOME}{missing}")
    counts = {}
    if os.path.exists(DB):
        db = connect()
        for r in db.execute("SELECT source, count(*) n, sum(coalesce(tags,'')!='') t, max(added) a FROM items GROUP BY source"):
            counts[r["source"]] = r
        c = db.execute("SELECT count(*) n, count(DISTINCT lib) l, max(added) a FROM components").fetchone()
        print(f"components: {c['n']} in {c['l']} libraries, last indexed {(c['a'] or 'never')[:10]}")
    for s in sorted(set(CFG["sources"]) | set(counts)):
        r = counts.get(s)
        state = "connected" if allowed(s) else "NOT connected"
        if not os.path.exists(DB):  # nothing to count, which is not the same as nothing saved
            print(f"{s:10s} {state}")
            continue
        read = CFG["sources"].get(s, {}).get("read") or (r["a"] if r else None)
        print(f"{s:10s} {state:14s} " + (f"{r['n']} items, {r['t']} tagged" if r else "empty") + ("" if s == "manual" else f", last read {ago(read)}"))
        for b in CFG["sources"].get(s, {}).get("boards", []):
            print(f"{'':10s} board {b}")
    if not CFG["sources"]:
        print("no source connected yet: ask the user which ones they allow")


# ---------- database ----------

def connect():
    if CFG.get("home") and not os.path.isdir(os.path.dirname(HOME)):  # set up before, so a disk is missing
        die(f"{os.path.dirname(HOME)} is not there: is the disk connected?")
    os.makedirs(HOME, exist_ok=True)
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS items(
          id TEXT PRIMARY KEY, source TEXT, url TEXT, author TEXT, handle TEXT,
          created TEXT, liked TEXT, text TEXT, media TEXT, links TEXT,
          extra TEXT, tags TEXT DEFAULT '', added TEXT);
        CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(
          id UNINDEXED, author, text, tags, tokenize='unicode61 remove_diacritics 2');
        CREATE TABLE IF NOT EXISTS components(
          url TEXT PRIMARY KEY, lib TEXT, name TEXT, section TEXT, kind TEXT,
          platform TEXT, origin TEXT, added TEXT);
        """
    )
    if db.execute("SELECT 1 FROM items WHERE source='pinterest' AND url LIKE ? LIMIT 1", (CODED_PIN,)).fetchone():
        # saved by version 0.4.0 or before: the picture opens, that address does not
        db.execute("UPDATE items SET url=json_extract(media, '$[0].url') WHERE source='pinterest' AND url LIKE ? "
                   "AND json_extract(media, '$[0].url') IS NOT NULL", (CODED_PIN,))
        db.commit()
    return db


def reindex(db, item_id):
    r = db.execute("SELECT id, author, handle, text, tags FROM items WHERE id=?", (item_id,)).fetchone()
    db.execute("DELETE FROM fts WHERE id=?", (item_id,))
    if r:
        db.execute("INSERT INTO fts(id, author, text, tags) VALUES(?,?,?,?)",
                   (r["id"], f"{r['author'] or ''} {r['handle'] or ''}", r["text"] or "", r["tags"] or ""))


def upsert(db, it):
    """Insert a new item; for a known one refresh the fields but keep its tags and date."""
    old = db.execute("SELECT tags, added FROM items WHERE id=?", (it["id"],)).fetchone()
    if old and old["tags"]:
        it["tags"] = old["tags"]
    it.setdefault("tags", "")
    it["added"] = old["added"] if old else now()
    cols = ["id", "source", "url", "author", "handle", "created", "liked", "text", "media", "links", "extra", "tags", "added"]
    db.execute(f"INSERT OR REPLACE INTO items({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
               [it.get(c) for c in cols])
    reindex(db, it["id"])
    return old is None


def clean_tags(tags):
    return ",".join(sorted({t.strip().lower() for t in tags.split(",") if t.strip()}))


# ---------- GitHub stars ----------

LIBRARY = re.compile(r"component-library|ui-library|ui-components|react-components|shadcn-registry|component registry|"
                     r"icon-set|icon library|\b(ui|react|vue|svelte|compose|swiftui|animated|shadcn|interactive)\b[\w ,&/-]{0,30}\bcomponents?\b", re.I)
PLATFORM_WORDS = {"react-native": r"react[- ]native|\bexpo\b", "compose": r"jetpack[- ]compose|compose-ui|\bcompose multiplatform\b",
                  "swiftui": r"swiftui", "flutter": r"flutter", "vue": r"\bvue", "react": r"\breact\b(?![- ]native)|next\.?js"}


def guess_tags(repo, readme):
    """First tags for a new star, so that libraries are indexed without manual work. The agent can fix them."""
    short = " ".join(filter(None, [repo["name"], repo.get("description") or "", " ".join(repo.get("topics") or [])]))
    if "awesome" in repo["name"].lower() or not (LIBRARY.search(short) or LIBRARY.search(readme[:500])):
        return ""
    tags = ["component-library"] + [p for p, rx in PLATFORM_WORDS.items() if re.search(rx, short + " " + readme[:500], re.I)]
    return clean_tags(",".join(tags))


def license_of(repo, spdx):
    """SPDX id, 'Commons Clause', 'custom' or 'none'. GitHub says NOASSERTION for a licence it cannot name."""
    if spdx and spdx != "NOASSERTION":
        return spdx
    if not spdx:
        return "none"
    r = subprocess.run(["gh", "api", f"repos/{repo}/license", "-H", "Accept: application/vnd.github.raw"], capture_output=True, text=True)
    return "Commons Clause" if re.search(r"commons clause", r.stdout, re.I) else "custom"


def license_note(lic):
    if not lic:
        return "licence unknown: check it"
    if lic == "none":
        return "NO LICENCE: look, do not copy the code"
    if lic == "Commons Clause":
        return "Commons Clause: fine inside a product, not to be resold as components"
    if lic == "custom":
        return "custom licence: read it first"
    if re.match(r"(A|L)?GPL|MPL|EUPL|SSPL|CC-BY-(NC|SA|ND)", lic):
        return f"{lic}: has conditions, read them first"
    return lic


def cmd_github(args):
    need("github")
    if not shutil.which("gh"):
        die("the GitHub CLI (gh) is missing: https://cli.github.com, then `gh auth login`")
    db = connect()
    out = subprocess.run(["gh", "api", "--paginate", "-H", "Accept: application/vnd.github.star+json",
                          "user/starred?per_page=100", "--jq", ".[] | @json"], capture_output=True, text=True)
    if out.returncode:
        die(out.stderr.strip())
    stars = [json.loads(line) for line in out.stdout.splitlines()]
    known = {r["id"]: json.loads(r["extra"] or "{}") for r in db.execute("SELECT id, extra FROM items WHERE source='github'")}

    def details(s):
        r = s["repo"]
        old = known.get(f"gh:{r['full_name']}")
        readme = (old or {}).get("readme", "")
        if old is None or args.refresh:
            rd = subprocess.run(["gh", "api", f"repos/{r['full_name']}/readme", "-H", "Accept: application/vnd.github.raw"],
                                capture_output=True, text=True)
            readme = clean_markdown(rd.stdout)[:2500] if rd.returncode == 0 else readme
        return s, readme, license_of(r["full_name"], (r.get("license") or {}).get("spdx_id"))

    new = []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for s, readme, lic in pool.map(details, stars):
            r = s["repo"]
            item_id = f"gh:{r['full_name']}"
            text = " ".join(filter(None, [r["full_name"], r.get("description") or "", " ".join(r.get("topics") or [])]))
            extra = {"language": r.get("language"), "stars": r.get("stargazers_count"), "homepage": r.get("homepage"),
                     "license": lic, "readme": readme}
            tags = guess_tags(r, readme) if item_id not in known else ""
            if upsert(db, {
                "id": item_id, "source": "github", "url": r["html_url"], "author": r["owner"]["login"],
                "handle": r["owner"]["login"], "created": r.get("created_at"), "liked": s["starred_at"],
                "text": text + "\n\n" + readme, "media": "[]", "tags": tags,
                "links": json.dumps([r["homepage"]] if r.get("homepage") else []),
                "extra": json.dumps(extra, ensure_ascii=False),
            }):
                new.append((r["full_name"], tags, (r.get("description") or "")[:90]))
    db.commit()
    mark_read("github")
    total = db.execute("SELECT count(*) FROM items WHERE source='github'").fetchone()[0]
    print(f"GitHub: {len(new)} new, {total} in the archive")
    for name, tags, desc in new:
        print(f"  {name}  [{tags or 'no tags'}]  {desc}")
    if new:
        print("check the guessed tags: `tag gh:owner/repo --tags …`, then `libs --lib owner/repo` for the ones you changed")


def clean_markdown(md):
    md = re.sub(r"```.*?```", " ", md, flags=re.S)
    md = re.sub(r"<[^>]+>", " ", md)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", md)
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"[#>*_`|-]{2,}", " ", md)
    return re.sub(r"\s+", " ", md).strip()


# ---------- likes and saves ----------

def web_url(u):
    return isinstance(u, str) and re.match(r"https?://", u) is not None


def expand_media(u, poster=False):
    """Full URLs pass through; collect_x.js exports short forms."""
    if web_url(u):
        return u
    if poster:
        return "https://pbs.twimg.com/" + u
    return f"https://pbs.twimg.com/media/{u}{'&' if '?' in u else '?'}name=small"


def snowflake_date(tweet_id):
    try:
        ms = (int(tweet_id) >> 22) + TWITTER_EPOCH_MS
        return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def cmd_import_x(args):
    """JSON from collect_x.js: [{id, handle, name, text, photos, poster, links, quoted}]."""
    need("x")
    db = connect()
    data = json.load(open(args.file, encoding="utf-8"))
    quoted_in = {q: t["id"] for t in data for q in t.get("quoted", [])}
    new = 0
    for t in data:
        media = [{"type": "photo", "url": expand_media(p)} for p in t.get("photos", [])]
        if t.get("poster"):
            media.append({"type": "video", "poster": expand_media(t["poster"], poster=True)})
        extra = {"quoted": t.get("quoted", []), "truncated": t.get("truncated", False)}
        if t["id"] in quoted_in:
            extra["quoted_in"] = quoted_in[t["id"]]  # quoted inside a like, not liked directly
        new += upsert(db, {
            "id": f"x:{t['id']}", "source": "x", "url": f"https://x.com/{t['handle']}/status/{t['id']}",
            "author": t.get("name"), "handle": t["handle"], "created": snowflake_date(t["id"]),
            "liked": t.get("seen") or now(), "text": t.get("text", ""), "media": json.dumps(media),
            "links": json.dumps(t.get("links", [])), "extra": json.dumps(extra)})
    db.commit()
    mark_read("x")
    print(f"X: {new} new of {len(data)} read")


def cmd_import_x_archive(args):
    """like.js from the official X archive: the whole history, text and links only."""
    need("x")
    db = connect()
    raw = open(args.file, encoding="utf-8").read()
    new = 0
    for row in json.loads(raw[raw.index("["):]):
        like = row.get("like", row)
        tid = like.get("tweetId")
        if not tid or db.execute("SELECT 1 FROM items WHERE id=?", (f"x:{tid}",)).fetchone():
            continue
        url = like.get("expandedUrl") or f"https://x.com/i/status/{tid}"
        m = re.search(r"(?:x|twitter)\.com/([^/]+)/status", url)
        new += upsert(db, {
            "id": f"x:{tid}", "source": "x", "url": url, "handle": m.group(1) if m and m.group(1) != "i" else None,
            "created": snowflake_date(tid), "text": like.get("fullText", ""), "media": "[]", "links": "[]",
            "extra": json.dumps({"from_archive": True})})
    db.commit()
    mark_read("x")
    print(f"X archive: {new} new")


def cmd_known_x(args):
    rows = connect().execute("SELECT id FROM items WHERE source='x' ORDER BY added DESC, id DESC LIMIT ?", (args.n,))
    print(json.dumps([r["id"][2:] for r in rows]))


def cmd_known(args):
    """The last part of each saved address, which is how a page collector recognises a post."""
    s = source_name(args.source)
    rows = connect().execute("SELECT url FROM items WHERE source=? ORDER BY added DESC, id DESC LIMIT ?", (s, args.n))
    print(json.dumps([r["url"].split("?")[0].rstrip("/").rsplit("/", 1)[-1] for r in rows]))


def save_link(db, source, it):
    if not web_url(it.get("url")):
        return None
    media = [{"type": "photo", "url": u} for u in it.get("images", []) if web_url(u)]
    if it.get("video"):
        media.append({"type": "video", "poster": it["poster"] if web_url(it.get("poster")) else None})
    item_id = f"{source}:{hashlib.sha1(it['url'].encode()).hexdigest()[:12]}"
    new = upsert(db, {
        "id": item_id, "source": source, "url": it["url"], "author": it.get("author"),
        "handle": (it.get("handle") or it.get("author") or "").lstrip("@") or None, "created": it.get("created"),
        "liked": it.get("liked") or now(), "text": it.get("text", ""), "media": json.dumps(media),
        "links": json.dumps([u for u in it.get("links", []) if web_url(u)]), "extra": "{}",
        "tags": clean_tags(it.get("tags", ""))})
    return item_id, new


def cmd_import(args):
    """Any other source: [{url, author, handle, text, images[], video, poster, links[], tags, created}], only url is required."""
    s = source_name(args.source)
    if s in ("x", "github"):
        die(f"use the dedicated command for {s}")
    need(s)
    db = connect()
    data = json.load(open(args.file, encoding="utf-8"))
    done = [save_link(db, s, it) for it in data]
    db.commit()
    mark_read(s)
    print(f"{s}: {sum(1 for d in done if d and d[1])} new of {len(data)} read" +
          (f", {done.count(None)} skipped without a web address" if None in done else ""))


# ---------- Pinterest boards ----------

def board_name(link):
    """https://it.pinterest.com/ann/posters/ -> ann/posters"""
    link = link.strip()
    if re.match(r"(https?://)?pin\.it/", link):
        die("that is a short link: open it in the browser and copy the full address of the board")
    m = re.fullmatch(r"(?:(?:https?://)?(?:[a-z]{2,3}\.)?pinterest\.[a-z.]{2,6}/)?([\w-]+)/([^/?#\s]+)(?:/[^?#\s]*)?(?:[?#]\S*)?", link)
    if not m:
        die(f"not a board: {link}. It looks like https://www.pinterest.com/<user>/<board>/")
    user, board = m.group(1), urllib.parse.unquote(m.group(2))
    if user in ("pin", "ideas", "search") or board in ("_saved", "_created"):
        die(f"not a board: {link}. For a single pin use `add <url>`; for a board open it and copy its address")
    return f"{user}/{board[:-4] if board.endswith('.rss') else board}"


PICTURE = re.compile(r"https://i\.pinimg\.com/[^/\"\s]+/([^\"\s]+)")
# the feed of a board names its pins with a coded address, which Pinterest itself then cannot find
CODED_PIN = "%pinterest.%/pin/e1%"


def one_line(s):
    """Words written by strangers, without line breaks or control characters."""
    return re.sub(r"[\s\x00-\x1f\x7f-\x9f]+", " ", s).strip()


def newest_pins(board):
    """About 50 pins, newest first, from the service behind Pinterest's own embeds: the only one that gives addresses that open."""
    data = json.loads(fetch_text(f"https://widgets.pinterest.com/v3/pidgets/boards/{urllib.parse.quote(board)}/pins/")).get("data")
    pins = []
    for p in data["pins"]:
        img = PICTURE.match(next(iter((p.get("images") or {}).values()), {}).get("url") or "")
        if img and re.fullmatch(r"\d+", str(p.get("id"))):
            pins.append({"url": f"https://www.pinterest.com/pin/{p['id']}/", "words": [one_line(p.get("description") or "")],
                         "created": None, "picture": img.group(1), "links": [p["link"]] if p.get("link") else []})
    return pins, one_line(str(data["board"]["name"])), int(data["board"].get("pin_count") or 0)


def feed_pins(board):
    """About 25 pins, in no order of date, from the board's feed: it reaches some older ones and knows titles and dates."""
    root = ET.fromstring(fetch_text(f"https://www.pinterest.com/{urllib.parse.quote(board)}.rss"))
    pins = []
    for item in root.iter("item"):
        body = html.unescape(item.findtext("description") or "")
        img = PICTURE.search(body)
        if not img:  # a removed pin, or one without a picture to look at
            continue
        words = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip() for s in (html.unescape(item.findtext("title") or ""), body)]
        try:
            created = datetime.strptime((item.findtext("pubDate") or "")[5:16], "%d %b %Y").strftime("%Y-%m-%d")
        except ValueError:
            created = None
        number = re.search(r"/pin/(\d+)/?$", (item.findtext("link") or "").strip())
        pins.append({"url": number and f"https://www.pinterest.com/pin/{number.group(1)}/", "words": words, "created": created,
                     "picture": img.group(1), "links": []})
    return pins, (root.findtext("channel/title") or "").strip()


def read_board(board):
    """What a public board shows without signing in: its pins, newest first, and how many it holds in all."""
    pins, title, total, older = [], "", 0, []
    try:
        pins, title, total = newest_pins(board)
    except (OSError, ValueError, LookupError, TypeError, AttributeError):  # changed or closed one day: the feed is still there
        pass
    try:
        older, name = feed_pins(board)
        title = name or title
    except (urllib.error.HTTPError, ET.ParseError, OSError) as e:
        if not pins:
            if isinstance(e, urllib.error.HTTPError):
                raise ValueError("no public board there: check the address, secret boards cannot be read" if e.code == 404
                                 else f"Pinterest answered {e.code}: try again later") from e
            raise ValueError("Pinterest did not send the list of pins: try again later" if isinstance(e, ET.ParseError)
                             else f"Pinterest cannot be reached ({e})") from e
    found = {}
    for pin in pins + older:
        same = found.setdefault(pin["picture"].rsplit("/", 1)[-1], pin)
        if same is not pin:  # in both: the address from the first, words and date from the second
            same["words"] += pin["words"]
            same["created"] = same["created"] or pin["created"]
    title = title or board.split("/")[1]
    out = []
    for pin in found.values():
        picture = f"https://i.pinimg.com/736x/{pin['picture']}"
        # most pins have no words of their own: the name of the board is what makes them findable
        text = ". ".join([*dict.fromkeys(w for w in pin["words"] if w), f"Board: {title}"])
        out.append({"url": pin["url"] or picture, "text": text, "created": pin["created"], "images": [picture], "links": pin["links"],
                    "liked": pin["created"] if pins and pin not in pins else None})  # one of the older: not to be shown as just saved
    return out, total


def cmd_pinterest(args):
    """Connect public boards, or read again the ones already connected."""
    need("pinterest")
    cfg = CFG["sources"]["pinterest"]
    boards = list(dict.fromkeys(map(board_name, args.boards))) or cfg.get("boards", [])
    if not boards:
        die("no board yet: `pinterest <address of a public board>`")
    db = connect()
    picture = {m["url"].rsplit("/", 1)[-1]: r["id"] for r in db.execute("SELECT id, media FROM items WHERE source='pinterest'")
               for m in json.loads(r["media"] or "[]") if m.get("url")}
    failed = 0
    for board in boards:
        try:
            pins, total = read_board(board)
        except ValueError as e:
            print(f"{board}: {e}", file=sys.stderr)
            failed += 1
            continue
        new = 0
        for pin in reversed(pins):  # the newest is saved last
            name = pin["images"][0].rsplit("/", 1)[-1]
            old = picture.get(name)
            if not old:
                picture[name] = save_link(db, "pinterest", pin)[0]
                new += 1
                continue
            if "/pin/" in pin["url"]:  # saved before with an address that did not open
                db.execute("UPDATE items SET url=? WHERE id=? AND url NOT LIKE '%/pin/%'", (pin["url"], old))
            text = db.execute("SELECT text FROM items WHERE id=?", (old,)).fetchone()["text"] or ""
            where = pin["text"].rsplit("Board: ", 1)[1]
            if f"Board: {where}" not in text:  # saved before, or in another board too
                db.execute("UPDATE items SET text=? WHERE id=?", (". ".join(filter(None, [text, f"Board: {where}"])), old))
                reindex(db, old)
        db.commit()
        if board not in cfg.setdefault("boards", []):
            cfg["boards"].append(board)
        mark_read("pinterest")
        print(f"{board}: {new} new of {len(pins)} read" + (f" (the board holds {total}: Pinterest shows the others only to who signs in)" if total > len(pins) else ""))
    if failed:
        die(f"{failed} of {len(boards)} boards not read: what was saved before is still there")


def cmd_add(args):
    db = connect()
    r = save_link(db, "manual", {"url": args.url, "text": args.note, "tags": args.tags, "author": args.author,
                                 "images": args.image or []})
    if not r:
        die("a web address (https://…) is needed")
    db.commit()
    print(f"{'saved' if r[1] else 'already there, refreshed'}: {r[0]}")


# ---------- the component index ----------

# kind: (words in component names, everyday words a person may ask with, Italian included)
KINDS = {
    "button": (r"button|btn|cta|magnetic|fab", "btn cta bottone pulsante"),
    "toggle": (r"toggle|toggler|switch", "switch interruttore"),
    "checkbox": (r"checkbox|check-box|radio", "radio casella"),
    "tabs": (r"tab|tabbar|segment|segmented", "tab tabbar segmented schede"),
    "navbar": (r"nav|navbar|navigation|menu|menubar|header|dock|sidebar|breadcrumb|app-bar", "nav navigation menu menù header dock sidebar navigazione"),
    "footer": (r"footer", "sitemap"),
    "card": (r"card|tile|bento", "tile bento scheda riquadro"),
    "input": (r"input|text-?field|search|search-?bar|otp|textarea|form|field", "textfield form search campo modulo ricerca"),
    "select": (r"select|dropdown|combobox|picker|autocomplete", "dropdown combobox picker tendina selettore"),
    "slider": (r"slider|range|scrubber|stepper", "range cursore"),
    "dialog": (r"dialog|modal|drawer|sheet|popover|overlay|popup", "modal drawer sheet popover popup finestra pannello"),
    "toast": (r"toast|toaster|notification|sonner|alert|banner|snackbar", "notification alert snackbar banner notifica avviso"),
    "tooltip": (r"tooltip|hover-card", "hint suggerimento"),
    "accordion": (r"accordion|collapsible|faq|disclosure|expandable", "faq collapsible fisarmonica"),
    "carousel": (r"carousel|slideshow|marquee|gallery|scroller", "slideshow gallery marquee carosello galleria"),
    "chart": (r"chart|graph|sparkline|stat|histogram|gauge", "graph graphs sparkline grafico grafici statistiche"),
    "pricing": (r"pricing|plan|paywall|checkout", "paywall plans checkout prezzi abbonamento"),
    "hero": (r"hero|landing|header-section", "landing intro copertina"),
    "testimonial": (r"testimonial|review|quote", "review reviews recensione recensioni"),
    "avatar": (r"avatar|profile", "profile profilo"),
    "badge": (r"badge|chip|tag|pill", "chip tag pill etichetta"),
    "progress": (r"progress|loader|spinner|skeleton|placeholder|loading|pull-to-refresh", "loader spinner skeleton loading caricamento"),
    "text-effect": (r"text|typewriter|counter|number|ticker|slot|word|letter|scramble|typing|countdown", "counter ticker typewriter testo contatore"),
    "background": (r"background|bg|grid|noise|aurora|particle|beam|gradient|star|dither", "aurora noise particles gradient sfondo"),
    "surface": (r"glass|blur|frost|frosted|material|shader|holographic|foil|liquid", "glass blur shader vetro superficie"),
    "motion": (r"animation|animated|transition|reveal|morph|ripple|spring|orbit|shimmer|effect|island|tilt|magnet", "animation transition reveal animazione transizione"),
    "icon": (r"icon", "icons icona icone"),
    "list": (r"list|table|timeline|kanban|tree", "table timeline kanban lista tabella"),
    "chat": (r"chat|message|prompt|ai-input|bubble|conversation", "message conversation messaggio messaggi conversazione"),
}
KIND_RX = {k: re.compile(rf"(?:^|-)(?:{rx})(?:s|es)?(?:-|$)") for k, (rx, _) in KINDS.items()}
WORD_KIND = {w: k for k, (_, words) in KINDS.items() for w in [k, k + "s", *words.split()]}

SKIP = re.compile(r"introduction|installation|getting-started|changelog|license|contribut|privacy|terms|about|blog|pricing-plans$|"
                  r"faq$|showcase|sponsor|roadmap|mcp|llms|theming|cli$|/docs/?$|/components/?$|/(guides|compare|category|collection|technologies)/")
# libraries made of one component, whose own site has no list of pages to read
SINGLE = {"emilkowalski/vaul": "dialog", "emilkowalski/sonner": "toast", "danielwh2/slot-text": "text-effect",
          "robinhood/ticker": "text-effect", "charlieclark/thiings-grid": "carousel", "phosphor-icons/homepage": "icon",
          "google/material-design-icons": "icon", "rit3zh/expo-linear-like-bottom-tabs": "tabs",
          "RevenueCat/placeholder-compose": "progress", "mttmcknn/sea-glass": "surface", "guillermolg00/morphicons": "icon",
          "lucasmarkes/hairline": "illustration", "joshkim456/visi": "avatar"}
ICON_LIBS = {"pqoqubbw/icons", "kubai087/kubai-icons"}  # every page is one icon

# Official pages: the honest answer when the user's own libraries have nothing for that platform
M3 = "https://developer.android.com/develop/ui/compose/components/"
HIG = "https://developer.apple.com/design/human-interface-guidelines/"
APG = "https://www.w3.org/WAI/ARIA/apg/patterns/"
OFFICIAL = {
    "compose": {k: M3 + v for k, v in {"button": "button", "toggle": "switch", "checkbox": "checkbox", "tabs": "tabs", "navbar": "navigation-bar",
                "card": "card", "badge": "chip", "dialog": "dialog", "toast": "snackbar", "tooltip": "tooltip", "slider": "slider",
                "progress": "progress", "carousel": "carousel", "input": "search-bar", "select": "menu"}.items()}
    | {"motion": "https://developer.android.com/develop/ui/compose/animation/introduction",
       "text-effect": "https://developer.android.com/develop/ui/compose/animation/introduction",
       "background": "https://developer.android.com/develop/ui/compose/graphics/draw/brush"},
    "swiftui": {k: HIG + v for k, v in {"button": "buttons", "toggle": "toggles", "tabs": "tab-bars", "navbar": "sidebars", "dialog": "sheets",
                "toast": "notifications", "slider": "sliders", "progress": "progress-indicators", "input": "text-fields",
                "select": "menus", "chart": "charts", "surface": "materials"}.items()},
    "web": {k: APG + v + "/" for k, v in {"button": "button", "toggle": "switch", "tabs": "tabs", "dialog": "dialog-modal", "toast": "alert",
            "tooltip": "tooltip", "accordion": "accordion", "carousel": "carousel", "slider": "slider", "select": "combobox",
            "checkbox": "checkbox", "navbar": "menubar"}.items()},
}


def slug(name):
    """ToggleButtonGroup, toggle_button.group -> toggle-button-group"""
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "-", name)
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def kinds_of(name):
    s = slug(name)
    found = [k for k, rx in KIND_RX.items() if rx.search(s)]
    if "input" in found and "text-effect" in found and re.search(r"text-?(field|area|input)", s):
        found.remove("text-effect")
    return ",".join(found) or "other"


def platform_of(tags):
    t = set((tags or "").split(","))
    if "react" in t:
        return "web"
    for p in ("react-native", "compose", "swiftui", "flutter", "vue"):
        if p in t:
            return p
    return "android-view" if "android" in t else "web"


def fetch_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def sitemap_urls(home):
    host = re.match(r"https?://[^/]+", home).group(0)
    for base in dict.fromkeys([home.rstrip("/"), host]):
        try:
            xml = fetch_text(base + "/sitemap.xml")
        except Exception:
            continue
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
        if "<sitemapindex" in xml:  # an index of sitemaps: go one level down
            sub = []
            for u in locs[:10]:
                try:
                    sub += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", fetch_text(u))
                except Exception:
                    pass
            locs = sub
        if locs:
            return locs
    return []


def library_rows(lib):
    """Component pages of one library: its sitemap, or its source files when it has no site."""
    repo, plat = lib["id"][3:], platform_of(lib["tags"])
    home = (json.loads(lib["extra"] or "{}").get("homepage") or "").strip()
    if repo in SINGLE:
        good = web_url(home) and not re.search(r"npmjs\.com|medium\.com", home)
        return [(home if good else lib["url"], repo.split("/")[1], "", SINGLE[repo], plat)]
    rows = []
    if web_url(home) and not re.search(r"npmjs\.com|medium\.com", home):
        urls = sitemap_urls(home)
        paths = {re.sub(r"^https?://[^/]+", "", u).rstrip("/") for u in urls}
        for u in urls:
            path = re.sub(r"^https?://[^/]+", "", u).rstrip("/")
            lang = re.match(r"/[a-z]{2}(-[a-z]{2,4})?(/.*)", path)
            if lang and lang.group(2) in paths:  # a translation of a page already in the list
                continue
            segs = [s for s in path.split("/") if s]
            if len(segs) < 2 or SKIP.search(path.lower()):
                continue
            name, section = segs[-1], "/".join(segs[:-1])
            icon = section.startswith("icons") or repo in ICON_LIBS
            rows.append((u, name, section, "icon" if icon else kinds_of(name), "vue" if "/vue/" in u else plat))
    if not rows:
        tree = subprocess.run(["gh", "api", f"repos/{repo}/git/trees/HEAD?recursive=1", "--jq",
                               '.tree[] | select(.type=="blob") | .path'], capture_output=True, text=True)
        for path in tree.stdout.splitlines():
            if not re.search(r"\.(kt|swift|tsx|vue|dart)$", path) or re.search(
                    r"test|preview|sample|demo|theme|util|model|viewmodel|activity|application|navigation|route|screen", path, re.I):
                continue
            if not re.search(r"component|ui/|widget|composable|views?/", path, re.I):
                continue
            name = os.path.splitext(os.path.basename(path))[0]
            if name.lower() in ("index", "page", "layout"):
                name = os.path.basename(os.path.dirname(path))
            rows.append((f"https://github.com/{repo}/blob/HEAD/{path}", name, os.path.dirname(path), kinds_of(name), plat))
    return rows


def cmd_libs(args):
    need("github")
    db = connect()
    marks = ",".join("?" * len(SINGLE))
    libs = db.execute(f"SELECT * FROM items WHERE source='github' AND (',' || tags || ',' LIKE '%,component-library,%' OR id IN ({marks}))",
                      [f"gh:{k}" for k in SINGLE]).fetchall()
    if args.lib:
        libs = [r for r in libs if r["id"] == f"gh:{args.lib}"]
        if not libs:
            die(f"{args.lib} is not a starred library: star it, run `github`, tag it component-library")
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        results = list(pool.map(library_rows, [dict(r) for r in libs]))
    for lib, rows in zip(libs, results):
        repo = lib["id"][3:]
        had = db.execute("SELECT count(*) FROM components WHERE lib=?", (repo,)).fetchone()[0]
        # A site that is down looks like an empty library: never trade a good index for a much smaller one
        if len(rows) < had / 2 and not args.force:
            print(f"{repo:42s} KEPT the old {had} pages: only {len(rows)} found now (--force to replace)")
            continue
        db.execute("DELETE FROM components WHERE lib=?", (repo,))
        for url, name, section, kind, plat in rows:
            db.execute("INSERT OR REPLACE INTO components VALUES(?,?,?,?,?,?,?,?)",
                       (url, repo, name, section, kind, plat, "github" if "github.com" in url else "sitemap", now()))
        print(f"{repo:42s} {len(rows):5d} pages" + (f"  (were {had})" if had != len(rows) else ""))
    db.commit()
    print(f"total: {db.execute('SELECT count(*) FROM components').fetchone()[0]}")


# ---------- everything at once ----------

def cmd_update(args):
    """What can be refreshed alone is refreshed; what needs the user's browser is listed, with how old it is."""
    connected = [s for s in sorted(CFG["sources"]) if allowed(s) and s != "manual"]
    if not connected:
        die("no source connected yet: ask the user which ones they allow")
    db = connect()
    failed = []
    if "github" in connected:
        try:
            cmd_github(argparse.Namespace(refresh=False))
            print("\nreading the component pages of the starred libraries…")
            cmd_libs(argparse.Namespace(lib=None, force=False))
        except SystemExit:  # the reason is already on screen: the other sources still deserve their line
            failed.append("GitHub")
    boards = CFG["sources"].get("pinterest", {}).get("boards") if "pinterest" in connected else None
    if boards:
        print("\nreading the Pinterest boards…")
        try:
            cmd_pinterest(argparse.Namespace(boards=[]))
        except SystemExit:
            failed.append("Pinterest")  # each board already said what went wrong
    browser = [s for s in connected if s != "github" and not (s == "pinterest" and boards)]
    if browser:
        print("\nTO READ WITH THE USER (this script has no access to their accounts, see references/sources.md)")
        for s in browser:
            r = db.execute("SELECT count(*) n, max(added) a FROM items WHERE source=?", (s,)).fetchone()
            print(f"  {s:10s} {r['n']} items, last read {ago(CFG['sources'][s].get('read') or r['a'])}")
    if failed:
        die(f"not updated completely: {', '.join(failed)}. What was saved before is still there")


# ---------- searching ----------

def expand(words):
    """Turn what a person asked for into kinds and search words: 'bottone' -> button, btn, cta…"""
    words = [w.lower() for w in re.split(r"[\s,]+", " ".join(words)) if w]
    kinds = list(dict.fromkeys(WORD_KIND[w] for w in words if w in WORD_KIND))
    extra = [w for w in words if w not in WORD_KIND]
    terms = list(dict.fromkeys(words + [t for k in kinds for t in [k, *KINDS[k][1].split()]]))
    return kinds, extra, terms


def fts_query(terms):
    # prefix match only for words long enough not to catch everything ("tab" would find "table")
    clean = [t.replace('"', "") for t in terms]
    return " OR ".join(f'"{t}"*' if len(t) > 4 else f'"{t}"' for t in clean if t)


def search_items(db, query, limit, source=None, media=False, everything=False, skip_github=False):
    ok = [s for s in ["manual", *CFG["sources"]] if allowed(s)]
    if source:
        need(source)
        ok = [source]
    if skip_github:
        ok = [s for s in ok if s != "github"]
    if not ok or not query:
        return []
    sql = f"SELECT i.* FROM fts JOIN items i ON i.id=fts.id WHERE fts MATCH ? AND i.source IN ({','.join('?' * len(ok))})"
    params = [query, *ok]
    if media:
        sql += " AND i.media LIKE '%\"type\"%'"
    if not everything:  # fan art, news and the like stay out of design searches
        sql += " AND i.tags NOT LIKE '%non-design%'"
    return db.execute(sql + " ORDER BY bm25(fts, 0, 1.0, 1.0, 6.0) LIMIT ?", [*params, limit]).fetchall()


def brief(r, width=140):
    text = one_line(r["text"] or "")[:width]
    kinds = ",".join(sorted({m["type"] for m in json.loads(r["media"] or "[]")})) or "text"
    card = "  ✎ has a card" if os.path.exists(os.path.join(HOME, "cards", safe(r["id"]) + ".md")) else ""
    return f"  {r['id']}  @{r['handle']}  ({kinds}) [{r['tags']}]{card}\n      {r['url']}\n      {text}"


NEAR = {"compose": ["android", "material"], "android-view": ["android"], "swiftui": ["ios", "swiftui"], "react-native": ["ios", "android"]}


def cmd_find(args):
    """One question, both halves of the archive: components to adopt and liked work to learn from."""
    db = connect()
    kinds, extra, terms = expand(args.words)
    show_prefs()
    print(f"looking for: {', '.join(kinds + extra)}")
    if allowed("github"):
        lic = {r["id"][3:]: json.loads(r["extra"] or "{}").get("license") for r in db.execute("SELECT id, extra FROM items WHERE source='github'")}
        sql, params = "SELECT * FROM components", []
        if args.platform:
            sql, params = sql + " WHERE platform=?", [args.platform]
        by_lib = collections.defaultdict(list)
        for r in db.execute(sql, params):
            own = r["kind"].split(",")
            if "icon" in own and "icon" not in kinds:
                continue
            name = slug(r["name"])
            score = 3 * (own[0] in kinds) + 2 * any(k in own[1:] for k in kinds) + 2 * any(w in name for w in extra)
            if score:
                by_lib[r["lib"]].append((score, r))
        total = sum(map(len, by_lib.values()))
        print(f"\nCOMPONENTS{' for ' + args.platform if args.platform else ''}: {total} in {len(by_lib)} starred libraries")
        for lib, found in sorted(by_lib.items(), key=lambda kv: -max(s for s, _ in kv[1])):
            found.sort(key=lambda t: (-t[0], len(t[1]["name"])))
            print(f"\n  {lib}  [{found[0][1]['platform']}]  {license_note(lic.get(lib))}")
            for _, r in found[:args.per_lib]:
                print(f"    {r['name']:32s} {r['url']}")
            if len(found) > args.per_lib:
                print(f"    … {len(found) - args.per_lib} more (--per-lib {len(found)})")
    else:
        print("\nCOMPONENTS: GitHub stars are not connected")
    official = [(k, OFFICIAL.get(args.platform or "", {}).get(k)) for k in kinds]
    if any(u for _, u in official):
        print("\nOFFICIAL GUIDE (expected behaviour, and the fallback when nothing above fits):")
        for k, u in official:
            if u:
                print(f"    {k:14s} {u}")
    likes = search_items(db, fts_query(terms), args.likes, skip_github=True)
    print(f"\nLIKED WORK: {len(likes)} references")
    for r in likes:
        print(brief(r))
    if len(likes) < 4:
        # people rarely like "a toast": they like how something moves or feels. Offer those, to be judged by eye
        seen = {r["id"] for r in likes}
        near = search_items(db, " OR ".join(f'tags:"{t}"' for t in ["component", "interaction", *NEAR.get(args.platform, ["web"])]),
                            40, media=True, skip_github=True)
        near = [r for r in near if r["id"] not in seen][:8]
        if near:
            print("\nNEARBY LIKES (same medium, not the same component: look at them for movement, materials, proportions)")
            for r in near:
                print(brief(r, 90))


def cmd_search(args):
    q = fts_query([w for w in re.split(r"[\s,]+", " ".join(args.words)) if w])
    rows = search_items(connect(), q, args.limit, args.source, args.media, args.everything)
    print(f"{len(rows)} results")
    for r in rows:
        print(brief(r))


def cmd_profile(args):
    """What the likes say about the user's taste, to rule out what clashes with it."""
    db = connect()
    show_prefs()
    ok = [s for s in ["manual", *CFG["sources"]] if allowed(s) and s != "github"]
    rows = db.execute(f"SELECT handle, tags FROM items WHERE source IN ({','.join('?' * len(ok))}) AND coalesce(tags,'') NOT LIKE '%non-design%'", ok).fetchall()
    tags = collections.Counter(t for r in rows for t in (r["tags"] or "").split(",") if t and t != "unclear")
    people = collections.Counter(r["handle"] for r in rows if r["handle"])
    print(f"{len(rows)} liked references")
    print("tags: " + ", ".join(f"{t} {n}" for t, n in tags.most_common(25)))
    print("designers: " + ", ".join(f"@{h} {n}" for h, n in people.most_common(12) if n > 1))


# ---------- tags ----------

def cmd_tag(args):
    db = connect()
    tags = set(clean_tags(",".join(args.tags)).split(","))
    done = 0
    for item_id in args.ids:
        r = db.execute("SELECT tags FROM items WHERE id=?", (item_id,)).fetchone()
        if not r:
            print(f"not found: {item_id}")
            continue
        merged = tags | set((r["tags"] or "").split(",")) if args.add else tags
        db.execute("UPDATE items SET tags=? WHERE id=?", (clean_tags(",".join(merged)), item_id))
        reindex(db, item_id)
        done += 1
    db.commit()
    print(f"tagged {done}")


def cmd_untagged(args):
    sql, params = "SELECT * FROM items WHERE coalesce(tags,'')=''", []
    if args.source:
        sql, params = sql + " AND source=?", [args.source]
    for r in connect().execute(sql + " ORDER BY added DESC LIMIT ?", [*params, args.limit]):
        thumb = next((m.get("url") or m.get("poster") for m in json.loads(r["media"] or "[]")), "")
        print(json.dumps({"id": r["id"], "handle": r["handle"], "text": (r["text"] or "")[:200], "thumb": thumb}, ensure_ascii=False))


def cmd_tag_batch(args):
    """1=footer,big-type 2=poster: numbers on the last contact sheet, or ids. Also a JSON file {"1": "footer,big-type"}."""
    db = connect()
    sheet = args.legend or os.path.join(HOME, "contact", "legend.json")
    legend = {str(e["n"]): e["id"] for e in json.load(open(sheet, encoding="utf-8"))} if os.path.exists(sheet) else {}
    if len(args.tags) == 1 and os.path.isfile(args.tags[0]):
        wanted = json.load(open(args.tags[0], encoding="utf-8"))
    else:
        wrong = [x for x in args.tags if not re.fullmatch(r"[^=\s]+=[^=\s]+", x)]
        if wrong:
            die(f"not a tag: {wrong[0]}. It looks like 3=footer,big-type")
        wanted = dict(x.split("=") for x in args.tags)
    n = 0
    for key, tags in wanted.items():
        item_id = legend.get(str(key), key)
        if db.execute("UPDATE items SET tags=? WHERE id=?", (clean_tags(tags), item_id)).rowcount:
            reindex(db, item_id)
            n += 1
        else:
            print(f"not found: {key}")
    db.commit()
    print(f"tagged {n}")


# ---------- media, frames, cards ----------

def safe(item_id):
    return re.sub(r"[^A-Za-z0-9._-]", "_", item_id)


def download(url, path):
    if not web_url(url):
        raise ValueError("not a web address")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as f:
        shutil.copyfileobj(r, f)


def get_item(db, item_id):
    return db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone() or die(f"not found: {item_id}")


def cmd_media(args):
    r = get_item(connect(), args.id)
    need(r["source"])
    folder = os.path.join(HOME, "media", safe(args.id))
    os.makedirs(folder, exist_ok=True)
    got = []

    def fetch(url, path):
        try:
            if not os.path.exists(path):
                download(url, path)
            got.append(path)
        except Exception as e:
            print(f"not downloaded: {url} ({e})", file=sys.stderr)

    for n, m in enumerate(json.loads(r["media"] or "[]"), 1):
        if m["type"] == "photo":
            fetch(re.sub(r"name=\w+", "name=large", m["url"]), os.path.join(folder, f"photo{n}.jpg"))
            continue
        if m.get("poster"):
            fetch(m["poster"], os.path.join(folder, "poster.jpg"))
        if not any(f.startswith("video.") for f in os.listdir(folder)):
            if not shutil.which("yt-dlp"):
                print("yt-dlp is missing: open the post in the browser to watch the video", file=sys.stderr)
                continue
            dl = subprocess.run(["yt-dlp", "-q", "--no-warnings", "-f", "best[ext=mp4]/best",
                                 "-o", os.path.join(folder, "video.%(ext)s"), r["url"]], capture_output=True, text=True)
            if dl.returncode:
                print(f"video not downloaded: {dl.stderr.strip()[:300]}", file=sys.stderr)
        got += [os.path.join(folder, f) for f in os.listdir(folder) if f.startswith("video.")]
    print("\n".join(got) if got else "no media")


def cmd_frames(args):
    folder = os.path.join(HOME, "media", safe(args.id))
    vids = [f for f in os.listdir(folder) if f.startswith("video.")] if os.path.isdir(folder) else []
    if not vids:
        die("no video: run `media` first")
    if not shutil.which("ffmpeg"):
        die("ffmpeg is missing")
    src = os.path.join(folder, vids[0])
    out = os.path.join(HOME, "frames", safe(args.id), args.mode)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=r_frame_rate,width,height",
                            "-of", "json", src], capture_output=True, text=True)
    cmd = ["ffmpeg", "-v", "error"]
    if args.start is not None:
        cmd += ["-ss", str(args.start)]
    if args.duration is not None:
        cmd += ["-t", str(args.duration)]
    pick = f"select='gt(scene,{args.threshold})'" if args.mode == "scene" else f"fps={args.fps}"
    cmd += ["-i", src, "-vf", f"{pick},scale=640:-2", *(["-vsync", "vfr"] if args.mode == "scene" else []),
            "-frame_pts", "1", os.path.join(out, "f_%05d.jpg")]
    subprocess.run(cmd, check=True)
    frames = [f for f in os.listdir(out) if f.startswith("f_")]
    # contact sheets: 4x4 frames per image, in order
    subprocess.run(["ffmpeg", "-v", "error", "-pattern_type", "glob", "-i", os.path.join(out, "f_*.jpg"),
                    "-vf", "scale=360:-2,tile=4x4:padding=6:color=white", os.path.join(out, "sheet_%02d.jpg")])
    sheets = sorted(f for f in os.listdir(out) if f.startswith("sheet_"))
    print(json.dumps({"video": src, "info": json.loads(probe.stdout or "{}"), "frames": len(frames), "dir": out,
                      "sheets": [os.path.join(out, s) for s in sheets]}, ensure_ascii=False, indent=1))


def cmd_contact(args):
    """Numbered contact sheets: likes without tags, to tag them at a glance, or everything about a theme, to study it."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        die("Pillow is missing (pip install pillow)")
    db = connect()
    if args.about:  # a theme can be anything, so what design searches leave out counts too
        found = search_items(db, fts_query(re.split(r"[\s,]+", " ".join(args.about))), 10**6, args.source, media=True,
                             everything=True, skip_github=True)
        rows = found[args.offset:args.offset + args.limit]
        if not rows:
            die("no picture about that in the archive: try other words, or connect a source that has some")
    else:
        ok = [args.source] if args.source else [s for s in ["manual", *CFG["sources"]] if allowed(s) and s != "github"]
        sql = f"SELECT * FROM items WHERE source IN ({','.join('?' * len(ok))})" + ("" if args.all else " AND coalesce(tags,'')=''")
        rows = db.execute(sql + " ORDER BY added, id DESC LIMIT ? OFFSET ?", (*ok, args.limit, args.offset)).fetchall()
    tdir, out = os.path.join(HOME, "thumbs"), os.path.join(HOME, "contact")
    os.makedirs(tdir, exist_ok=True)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    cells, legend = [], []
    for r in rows:
        url = next((m.get("poster") or m.get("url") for m in json.loads(r["media"] or "[]") if m.get("poster") or m.get("url")), None)
        path = os.path.join(tdir, safe(r["id"]) + ".jpg")
        if url and not os.path.exists(path):
            try:
                download(re.sub(r"name=\w+", "name=small", url), path)
            except Exception as e:  # no preview: the cell stays empty
                print(f"no preview for {r['id']}: {e}", file=sys.stderr)
        cells.append((r, path if os.path.exists(path) else None))
    try:
        font, small = (ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", n) for n in (22, 15))
    except OSError:
        font = small = ImageFont.load_default()
    W, H, cols, per = 380, 300, 4, 16
    sheets = []
    for s in range(0, len(cells), per):
        chunk = cells[s:s + per]
        sheet = Image.new("RGB", (cols * W, (len(chunk) + cols - 1) // cols * H), "white")
        d = ImageDraw.Draw(sheet)
        for k, (r, p) in enumerate(chunk):
            n, x, y = s + k + 1, (k % cols) * W, (k // cols) * H
            if p:
                try:
                    im = Image.open(p).convert("RGB")
                    im.thumbnail((W - 10, H - 50))
                    sheet.paste(im, (x + 5, y + 5))
                except OSError:
                    pass
            kind = ",".join(sorted({m["type"] for m in json.loads(r["media"] or "[]")})) or "text"
            d.rectangle([x + 5, y + 5, x + 52, y + 33], fill="black")
            d.text((x + 10, y + 7), str(n), fill="white", font=font)
            d.text((x + 6, y + H - 42), f"@{r['handle'] or '?'} - {kind}", fill="black", font=small)
            d.text((x + 6, y + H - 23), re.sub(r"\s+", " ", r["text"] or "")[:48], fill="#444", font=small)
            legend.append({"n": n, "id": r["id"], "url": r["url"], "by": r["handle"], "seen": bool(p), "text": (r["text"] or "")[:160]})
        sheets.append(os.path.join(out, f"sheet_{s // per + 1:02d}.jpg"))
        sheet.save(sheets[-1], quality=82)
    with open(os.path.join(out, "legend.json"), "w", encoding="utf-8") as f:
        json.dump(legend, f, ensure_ascii=False, indent=0)
    report = {"sheets": sheets, "legend": os.path.join(out, "legend.json"), "items": len(cells)}
    if args.about:  # what an honest summary has to say about its own basis
        report |= {"found": len(found), "with_picture": sum(e["seen"] for e in legend), "sources": collections.Counter(r["source"] for r in rows),
                   "known_authors": len({r["handle"] for r in rows if r["handle"]}), "without_author": sum(not r["handle"] for r in rows)}
    print(json.dumps(report, indent=1))


def lab(rgb):
    """CIE Lab, where distance is close to what the eye sees."""
    r, g, b = (c / 3294.6 if c <= 10.31475 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb)
    x, y, z = ((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b,
               (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883)
    x, y, z = (v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116 for v in (x, y, z))
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def hexes(values):
    out = []
    for v in values:
        m = re.fullmatch(r"#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", v)
        if not m:
            die(f"not a colour: {v}. Write it as #1C3A5B")
        h = m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])
        out.append(tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)))
    return out


def contrast(a, b):
    """WCAG 2 contrast ratio."""
    def light(rgb):
        r, g, b = (c / 3294.6 if c <= 10.31475 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((light(a), light(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def cmd_contrast(args):
    cols = hexes(args.colours)
    if len(cols) < 2:
        die("give at least two colours")
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            c = int(contrast(a, b) * 100) / 100  # cut, not rounded: 4.499 does not pass
            use = "any text" if c >= 4.5 else "large text, icons and borders" if c >= 3 else "decoration only"
            print(f"#{'%02X%02X%02X' % a} on #{'%02X%02X%02X' % b}  {c:5.2f}:1  {use}")


def cmd_palette(args):
    """The colours really in a picture: the big areas and the small accents, not an average of the two."""
    try:
        from PIL import Image
    except ImportError:
        die("Pillow is missing (pip install pillow)")
    files = [args.picture]
    if not os.path.isfile(args.picture):
        need(get_item(connect(), args.picture)["source"])
        folder = os.path.join(HOME, "media", safe(args.picture))
        files = sorted(os.path.join(folder, f) for f in (os.listdir(folder) if os.path.isdir(folder) else [])
                       if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
        if not files:
            die(f"no picture downloaded yet: run `media {args.picture}` first")
    for path in files:
        try:
            im = Image.open(path).convert("RGBA")
        except OSError:
            die(f"not a picture: {path}")
        im.thumbnail((240, 240), Image.Resampling.NEAREST)  # real pixels, no blends
        raw = im.tobytes()
        px = [tuple(raw[i:i + 3]) for i in range(0, len(raw), 4) if raw[i + 3] > 200]
        if not px:
            die(f"nothing but transparency in {path}")
        cells = collections.defaultdict(list)  # neighbours in Lab, so shades of one colour fall together
        for rgb, n in collections.Counter(px).items():
            cells[tuple(round(v / 9) for v in lab(rgb))].append((rgb, n))
        groups = []
        for members in cells.values():
            n = sum(k for _, k in members)
            if n >= len(px) * 0.002:
                rgb = max(members, key=lambda m: m[1])[0] if len(members) < 4 else tuple(round(sum(c[i] * k for c, k in members) / n) for i in range(3))
                groups.append((rgb, n, lab(rgb)))
        groups.sort(key=lambda g: -g[1])
        chosen = groups[:1]
        while groups and len(chosen) < args.n:  # next: large, or far from what is already in
            far = lambda g: min(sum((x - y) ** 2 for x, y in zip(g[2], c[2])) ** 0.5 for c in chosen)
            new = [g for g in groups if far(g) >= 14]
            if not new:
                break
            chosen.append(max(new, key=lambda g: far(g) * g[1] ** 0.35))
        share = collections.Counter()
        for rgb, n, l in groups:
            share[min(range(len(chosen)), key=lambda i: sum((x - y) ** 2 for x, y in zip(l, chosen[i][2])))] += n
        if len(files) > 1:
            print(os.path.basename(path))
        for i, _ in share.most_common():
            print(f"#{'%02X%02X%02X' % chosen[i][0]}  {100 * share[i] / sum(share.values()):3.0f}%")


def cmd_card(args):
    os.makedirs(os.path.join(HOME, "cards"), exist_ok=True)
    path = os.path.join(HOME, "cards", safe(args.id) + ".md")
    if args.file:
        shutil.copyfile(args.file, path)
        print(f"card saved: {path}")
    else:
        print(open(path, encoding="utf-8").read() if os.path.exists(path) else "no card")


def cmd_show(args):
    d = dict(get_item(connect(), args.id))
    for k in ("media", "links", "extra"):
        d[k] = json.loads(d[k] or "null")
    d["card"] = os.path.exists(os.path.join(HOME, "cards", safe(args.id) + ".md"))
    print(json.dumps(d, ensure_ascii=False, indent=1))


# ---------- the word `buongusto` in the terminal ----------

MARK = "# made by buongusto: `buongusto command --remove` deletes it"


def cmd_command(args):
    """A tiny launcher in ~/.local/bin: `buongusto` opens the panel, `buongusto find toggle` runs a command."""
    path = os.path.expanduser("~/.local/bin/buongusto")
    mine = os.path.exists(path) and MARK in open(path, encoding="utf-8", errors="replace").read()
    if os.path.lexists(path) and not mine:
        die(f"{path} exists and was not made by this skill: nothing changed")
    if args.remove:
        if mine:
            os.remove(path)
        print("command removed" if mine else "there was no command")
        return
    here = os.path.dirname(os.path.abspath(__file__))
    plugin = re.match(r"(.*/plugins/cache/[^/]+/[^/]+)/[^/]+(/.*)", here)
    # a plugin gets a new folder at each update: take the newest one every time
    find = f'"$(ls -td {shlex.quote(plugin.group(1))}/*{shlex.quote(plugin.group(2))} 2>/dev/null | head -1)"' if plugin else shlex.quote(here)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'#!/bin/sh\n{MARK}\ndir={find}\n[ -f "$dir/taste.py" ] || {{ echo "buongusto is no longer in $dir" >&2; exit 1; }}\n'
                'exec python3 "$dir/taste.py" "$@"\n')
    os.chmod(path, 0o755)
    print(f"ready: write `buongusto` in a terminal ({path})")
    if os.path.dirname(path) not in os.environ.get("PATH", "").split(os.pathsep):
        print('first add this line to ~/.zshrc or ~/.bashrc and open a new window:\n  export PATH="$HOME/.local/bin:$PATH"')


def main():
    if len(sys.argv) == 1:
        sys.dont_write_bytecode = True  # leave no cache files in the skill's folder
        import panel
        panel.run(sys.modules[__name__])
        return
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")

    def cmd(name, fn, help_, *arguments):
        s = sub.add_parser(name, help=help_)
        for flags, kw in arguments:
            s.add_argument(*flags, **kw)
        s.set_defaults(f=fn)

    def a(*flags, **kw):
        return flags, kw

    yes = {"action": "store_true"}
    cmd("sources", cmd_sources, "what is connected, how much is in it, how fresh it is")
    cmd("command", cmd_command, "make `buongusto` work as a word in the terminal", a("--remove", **yes))
    cmd("setup", cmd_setup, "choose the archive folder", a("--home"))
    cmd("allow", cmd_allow, "connect a source, after the user said yes", a("source"))
    cmd("deny", cmd_deny, "disconnect a source", a("source"))
    cmd("forget", cmd_forget, "delete what was saved from a source", a("source"), a("--yes", **yes))
    cmd("update", cmd_update, "refresh GitHub stars, libraries and Pinterest boards, and list what else is getting old")
    cmd("prefs", cmd_prefs, "lasting taste the user stated in words", a("--add", metavar="TEXT"), a("--remove", type=int, metavar="NUMBER"))
    cmd("find", cmd_find, "components and liked work for one need", a("words", nargs="+"),
        a("--platform", choices=["web", "vue", "compose", "android-view", "swiftui", "react-native", "flutter"]),
        a("--per-lib", type=int, default=5), a("--likes", type=int, default=12))
    cmd("search", cmd_search, "free search in the archive", a("words", nargs="+"), a("--source"), a("--media", **yes),
        a("--everything", **yes), a("--limit", type=int, default=25))
    cmd("profile", cmd_profile, "the user's taste in numbers")
    cmd("show", cmd_show, "everything about one item", a("id"))
    cmd("media", cmd_media, "download images and video of one item", a("id"))
    cmd("frames", cmd_frames, "frames and contact sheets from a video", a("id"), a("--mode", choices=["scene", "fps"], default="scene"),
        a("--fps", type=float, default=10), a("--threshold", type=float, default=0.12), a("--start", type=float), a("--duration", type=float))
    cmd("palette", cmd_palette, "the colours in a picture, sampled from its pixels", a("picture", help="a file, or the id of an item"), a("-n", type=int, default=6))
    cmd("contrast", cmd_contrast, "which pairs of colours can carry text", a("colours", nargs="+", metavar="#RRGGBB"))
    cmd("card", cmd_card, "read or save an analysis card", a("id"), a("--file"))
    cmd("add", cmd_add, "save one link the user gave", a("url"), a("--note", default=""), a("--tags", default=""), a("--author"),
        a("--image", action="append"))
    cmd("github", cmd_github, "read the GitHub stars", a("--refresh", **yes))
    cmd("libs", cmd_libs, "rebuild the component index", a("--lib"), a("--force", **yes))
    cmd("import-x", cmd_import_x, "import likes collected from X", a("file"))
    cmd("import-x-archive", cmd_import_x_archive, "import like.js from the official X archive", a("file"))
    cmd("known-x", cmd_known_x, "ids already saved from X", a("n", type=int, nargs="?", default=60))
    cmd("known", cmd_known, "ids already saved from another source, for its page collector", a("source"), a("n", type=int, nargs="?", default=200))
    cmd("pinterest", cmd_pinterest, "connect public boards, or read the connected ones again", a("boards", nargs="*", metavar="board"))
    cmd("import", cmd_import, "import from any other source", a("file"), a("--source", required=True))
    cmd("untagged", cmd_untagged, "items without tags", a("--source"), a("--limit", type=int, default=30))
    cmd("tag", cmd_tag, "set tags", a("ids", nargs="+"), a("--tags", nargs="+", required=True), a("--add", **yes))
    cmd("contact", cmd_contact, "numbered sheets of untagged likes, or of a theme", a("--about", nargs="+", metavar="WORD"), a("--source"), a("--limit", type=int, default=64),
        a("--offset", type=int, default=0), a("--all", **yes))
    cmd("tag-batch", cmd_tag_batch, "set many tags at once, by number on the contact sheet", a("tags", nargs="+", metavar="N=TAG,TAG"), a("--legend"))
    args = p.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
