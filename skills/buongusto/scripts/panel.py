"""The control panel: what the archive knows, where it came from, and the switches to change that.

Opened by `taste.py` without arguments. It never reads a source by itself: every change is
one key pressed by the user, then the same command an agent would run, in a separate process.
Without a real terminal (a pipe, an agent) it prints the same page once and ends.
"""
import collections
import math
import os
import re
import select
import shlex
import shutil
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
import webbrowser
import zipfile
from datetime import datetime, timezone
from pathlib import Path

try:
    import fcntl
    import termios
    import tty
except ImportError:  # Windows: the page is printed, the commands still work
    fcntl = termios = tty = None

NAMES = {"github": "GitHub", "pinterest": "Pinterest", "x": "X", "instagram": "Instagram", "threads": "Threads"}
PAGES = {"github": "https://github.com/stars", "x": "https://x.com/i/history/likes",
         "instagram": "https://www.instagram.com/", "threads": "https://www.threads.com/"}
OLD_DAYS = 21

TEXT = {
    "en": {
        "github": "stars", "pinterest": "pins", "x": "likes", "items": "items", "links": "Links you gave",
        "off": "not connected", "kept": "off, {n} kept", "today": "today", "yesterday": "yesterday", "ago": "{n} days ago", "never": "never read",
        "untagged": "{n} still to be tagged. Tell your agent: “tag what is new in buongusto”",
        "no_disk": "The archive is not reachable: is its disk connected?  {p}",
        "k_open": "open", "k_connect": "connect", "k_board": "add", "k_archive": "import", "k_update": "update all", "k_off": "disconnect", "k_quit": "quit", "k_pick": "choose",
        "how_github": "Reads the stars with your own GitHub access (the gh command).",
        "how_pinterest": "Public boards, no sign-in. The newest 50 or so of each board.",
        "how_x": "From the archive X prepares for you. Recent likes are read by your agent, in the browser.",
        "how_agent": "Cannot be read from here: your agent does it with you, in a browser where you are signed in.",
        "privacy": "Everything stays in one folder on this computer. What your agent reads passes through its AI model.",
        "ask_github": "Read your GitHub stars?", "ask_on": "Use {s} again?", "ask_off": "Stop using {s}? What is saved stays, unused.",
        "yes": "yes", "no": "no", "enter": "enter", "k_ok": "confirm", "k_back": "back", "k_stop": "stop", "scale": "one turn = {n} days", "sources": "Sources", "latest": "Latest from {s}", "reading": "reading…", "saved": "saved", "in_pinterest": "Address of a public board", "in_x": "Drag here the archive from X (the .zip, its folder or like.js)",
        "in_x_how": "To get it, on X: Settings → Your account → Download an archive of your data. It takes a day or so.",
        "say": "Tell your agent:", "say_connect": "connect {s} to buongusto", "say_update": "update my likes in buongusto",
        "copied": "Copied: paste it to your agent.", "working": "Reading {s}…", "stopped": "Stopped. What was saved before is still there.",
        "nothing_new": "Up to date: nothing new.", "new": "New: {l}.", "is_off": "{s} disconnected.", "is_on": "{s} connected.", "everything": "your sources",
        "x_not_found": "There is no like.js in there: it is in the data folder of the archive.", "no_gh": "The gh command is missing: https://cli.github.com, then `gh auth login`.",
        "none": "Nothing connected yet. Choose a source and press c.", "small": "Make the window a little larger.", "x_browser": "X's recent likes: tell your agent “update my likes in buongusto”.",
        "untitled": "untitled", "failed": "Something went wrong.",
        "k_find": "search everything", "k_close": "close", "find": "Search", "found": "found", "found1": "found", "results": "Results", "nothing": "Nothing for “{q}”.",
        "find_how": "A word, an author or a tag, in everything you saved. More words narrow it down.", "find_tags": "Your most used tags: {l}.",
    },
    "it": {
        "github": "stelle", "pinterest": "pin", "x": "like", "items": "elementi", "links": "Link dati da te",
        "off": "non collegato", "kept": "spento, {n} tenuti", "today": "oggi", "yesterday": "ieri", "ago": "{n} giorni fa", "never": "mai letto",
        "untagged": "{n} ancora da etichettare. Di' al tuo agente: “etichetta le novità di buongusto”",
        "no_disk": "L'archivio non si raggiunge: il suo disco è collegato?  {p}",
        "k_open": "apri", "k_connect": "collega", "k_board": "aggiungi", "k_archive": "importa", "k_update": "aggiorna tutto", "k_off": "scollega", "k_quit": "esci", "k_pick": "scegli",
        "how_github": "Legge le stelle con il tuo accesso a GitHub (il comando gh).",
        "how_pinterest": "Bacheche pubbliche, senza login. I 50 pin più recenti di ogni bacheca, circa.",
        "how_x": "Dall'archivio che X prepara per te. I like recenti li legge il tuo agente, nel browser.",
        "how_agent": "Da qui non si può leggere: lo fa il tuo agente insieme a te, in un browser dove hai già fatto l'accesso.",
        "privacy": "Resta tutto in una cartella su questo computer. Quello che il tuo agente legge passa dal suo modello AI.",
        "ask_github": "Leggo le tue stelle di GitHub?", "ask_on": "Torno a usare {s}?", "ask_off": "Smetto di usare {s}? Quello che è salvato resta, ma non viene usato.",
        "yes": "sì", "no": "no", "enter": "invio", "k_ok": "conferma", "k_back": "indietro", "k_stop": "ferma", "scale": "un giro = {n} giorni", "sources": "Fonti", "latest": "Ultimi da {s}", "reading": "leggo…", "saved": "salvati", "in_pinterest": "Indirizzo di una bacheca pubblica", "in_x": "Trascina qui l'archivio di X (lo .zip, la cartella o like.js)",
        "in_x_how": "Per averlo, su X: Impostazioni → Il tuo account → Scarica un archivio dei tuoi dati. Ci vuole circa un giorno.",
        "say": "Di' al tuo agente:", "say_connect": "collega {s} a buongusto", "say_update": "aggiorna i miei like in buongusto",
        "copied": "Copiato: incollalo al tuo agente.", "working": "Leggo {s}…", "stopped": "Fermato. Quello che era già salvato c'è ancora.",
        "nothing_new": "Tutto aggiornato: niente di nuovo.", "new": "Novità: {l}.", "is_off": "{s} scollegato.", "is_on": "{s} collegato.", "everything": "le tue fonti",
        "x_not_found": "Lì dentro non c'è like.js: sta nella cartella data dell'archivio.", "no_gh": "Manca il comando gh: https://cli.github.com, poi `gh auth login`.",
        "none": "Ancora niente di collegato. Scegli una fonte e premi c.", "small": "Allarga un po' la finestra.", "x_browser": "Like recenti di X: di' al tuo agente “aggiorna i miei like in buongusto”.",
        "untitled": "senza titolo", "failed": "Qualcosa è andato storto.",
        "k_find": "cerca in tutto", "k_close": "chiudi", "find": "Cerca", "found": "trovati", "found1": "trovato", "results": "Risultati", "nothing": "Niente per “{q}”.",
        "find_how": "Una parola, un autore o un'etichetta, in tutto quello che hai salvato. Più parole restringono.", "find_tags": "Le tue etichette più usate: {l}.",
    },
}
# the script speaks English: the errors a person can meet from here, in Italian
ERRORS_IT = [(r"short link", "È un link abbreviato: aprilo nel browser e copia l'indirizzo completo della bacheca."),
             (r"no public board there", "Lì non c'è una bacheca pubblica: controlla l'indirizzo. Quelle segrete non si possono leggere."),
             (r"not a board", "Non è una bacheca. L'indirizzo è fatto così: pinterest.com/nome/bacheca"),
             (r"cannot be reached|no network", "Pinterest non si raggiunge: controlla la connessione."),
             (r"try again later", "Pinterest non ha risposto come doveva: riprova più tardi."),
             (r"is the disk connected", "L'archivio non si raggiunge: il suo disco è collegato?"),
             (r"gh auth login", "GitHub non ti riconosce: scrivi `gh auth login` nel terminale, poi riprova.")]

# tags and most posts are in English: how an Italian word starts, and the word to look for too
MEANS_IT = {"superero": "superhero", "personagg": "character", "illustrazion": "illustration", "disegn": "illustration", "fumett": "comic",
           "mascott": "mascot", "manifesto": "poster", "manifesti": "poster", "locandin": "poster", "caratter": "typeface", "tipografi": "typography", "marchi": "brand-identity",
           "scur": "dark", "colorat": "colorful", "monocrom": "monochrome", "minimalist": "minimal", "sfumat": "gradient", "vetr": "glass", "isometri": "isometric",
           "grigli": "grid-lines", "tecnic": "technical-drawing", "fotografi": "photo-led", "spazi": "space", "gatt": "cats", "animazion": "motion", "animat": "motion",
           "moviment": "motion", "interazion": "interaction", "suon": "sound", "strument": "tool", "risors": "resource-list",
           "botton": "button", "pulsant": "button", "interruttor": "toggle", "casell": "checkbox", "scheda": "card", "schede": "tab", "riquadr": "card",
           "navigazion": "nav", "modulo": "form", "moduli": "form", "ricerc": "search", "tendin": "dropdown", "selettor": "picker", "finestr": "dialog", "pannell": "panel",
           "notific": "notification", "avvis": "alert", "suggeriment": "tooltip", "fisarmonic": "accordion", "carosell": "carousel", "galleri": "gallery",
           "grafic": "chart", "tabell": "table", "lista": "list", "icona": "icon", "icone": "icon", "prezz": "pricing", "abbonament": "pricing",
           "copertin": "hero", "recension": "review", "profil": "profile", "caricament": "loader", "contator": "counter", "sfond": "background",
           "superfic": "surface", "messagg": "message", "conversazion": "chat", "transizion": "transition"}


def language():
    want = os.environ.get("BUONGUSTO_LANG")
    if not want and sys.platform == "darwin":  # the terminal often says English on an Italian Mac
        r = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True)
        want = "".join(re.findall(r"[a-z]{2}", r.stdout)[:1])
    want = want or os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    return "it" if want.lower().startswith("it") else "en"


# ---------- text on a grid of cells ----------

def clean(s):
    """Posts are written by strangers: no control character of theirs may reach the terminal."""
    return re.sub(r"\s+", " ", "".join(" " if c in "\t\n\r" else c for c in s or "" if c in "\t\n\r" or unicodedata.category(c)[0] != "C")).strip()


def cells(c):
    return 0 if unicodedata.combining(c) or c == "\ufe0f" else 2 if unicodedata.east_asian_width(c) in "WF" else 1


def width(s):
    return sum(map(cells, s))


def cut(s, room):
    if width(s) <= room:
        return s
    out = ""
    for c in s:
        if width(out + c) > room - 1:
            break
        out += c
    return out.rstrip() + "…" if room > 0 else ""


def fold(s, room):
    lines = [""]
    for word in s.split():
        if lines[-1] and width(lines[-1] + " " + word) > room:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return [cut(line, room) for line in lines]


# Its own colours, so that a soft theme does not wash them out. Plain text keeps the colour of the terminal.
DARK = {"main": (110, 226, 196), "hot": (255, 140, 66), "warn": (240, 190, 88), "ring": (62, 108, 97), "embers": (205, 112, 54),
        "mid": (170, 165, 152), "low": (140, 137, 126), "faint": (74, 79, 76)}
LIGHT = {"main": (0, 118, 96), "hot": (196, 76, 0), "warn": (140, 92, 0), "ring": (150, 190, 180), "embers": (222, 140, 88),
         "mid": (88, 88, 82), "low": (112, 112, 104), "faint": (196, 196, 188)}


class Canvas:
    def __init__(self, w, h):
        self.w, self.h, self.cursor = w, h, (0, 0)
        self.g = [[(" ", None, False)] * w for _ in range(h)]

    def put(self, x, y, s, color=None, bold=False, room=None):
        """Write from x; returns the column after the text."""
        for c in s if room is None else cut(s, room):
            n = cells(c)
            if 0 <= y < self.h and 0 <= x and x + n <= self.w:
                if n:
                    self.g[y][x] = (c, color, bold)
                    if n == 2:
                        self.g[y][x + 1] = ("", color, bold)
                elif x:
                    self.g[y][x - 1] = (self.g[y][x - 1][0] + c, *self.g[y][x - 1][1:])
            x += n
        return x

    def right(self, x, y, s, color=None, bold=False):
        self.put(x - width(s), y, s, color, bold)

    def lines(self, paint):
        out = []
        for row in self.g:
            s, last = "", (None, False)
            for c, *style in row:
                if tuple(style) != last:
                    last = tuple(style)
                    s += paint(*last)
                s += c
            out.append(s + ("\x1b[0m" if last != (None, False) else ""))
        return out


# ---------- the dial ----------

TURN = 30  # days in one turn
RANK = {"faint": 0, "ring": 1, "embers": 2, "main": 3, "warn": 4, "hot": 5}


class Dial:
    """One orbit for each source. Its mark starts at the top on the day it is read and goes round as the days pass.

    Drawn with braille dots, 2 by 4 in a cell. Lengths are in cell widths, so circles stay round
    whatever the shape of the cells: `aspect` is their height divided by their width.
    """

    def __init__(self, canvas, x, y, w, h, aspect):
        self.c, self.aspect, self.dots = canvas, aspect, {}
        self.rows = min((h - 1) // 2, int((w / 2 - 1) / aspect))  # radius of the scale, in rows
        self.gx, self.gy = 2 * (x + w // 2), 4 * (y + h // 2) + 2  # the centre is one dot: everything mirrors around it
        self.dx, self.dy = .5, aspect / 4

    def dot(self, i, j, color):
        gx, gy = self.gx + i, self.gy + j
        self.dots[gx, gy] = max(self.dots.get((gx, gy), color), color, key=RANK.get)

    def circle(self, r):
        """Offsets of a thin circle: one dot for each column where it runs flat, one for each row where it runs steep."""
        a, b, out = r / self.dx, r / self.dy, set()
        flat = a * a / math.hypot(a, b)
        for i in range(int(flat) + 1):
            out.add((i, round(b * math.sqrt(1 - (i / a) ** 2))))
        for j in range(int(b * b / math.hypot(a, b)) + 1):
            out.add((round(a * math.sqrt(1 - (j / b) ** 2)), j))
        return {(si * i, sj * j) for i, j in out for si in (1, -1) for sj in (1, -1)}

    def turn(self, i, j):
        """How far round a dot is, from 0 at the top, clockwise."""
        return math.atan2(i * self.dx, -j * self.dy) / math.tau % 1

    def place(self, r, turn):
        return round(math.sin(turn * math.tau) * r / self.dx), round(-math.cos(turn * math.tau) * r / self.dy)

    def orbit(self, r, on, age, rest, trail):
        dashes = max(8, round(r * 1.1) // 4 * 4)
        for i, j in self.circle(r):
            t = self.turn(i, j)
            if on:
                self.dot(i, j, trail if t <= age else rest)
            elif abs((t * dashes) % 1 - .5) > .22:  # a dash sits on each axis, so the gaps mirror too
                self.dot(i, j, rest)

    def mark(self, i, j, color, full):
        for p in range(-5, 6):
            for q in range(-5, 6):
                far = math.hypot(p * self.dx, q * self.dy)
                if far <= 1.9:
                    self.dots.pop((self.gx + i + p, self.gy + j + q), None)
                if far <= 1.15 and (full or far > .6):
                    self.dot(i + p, j + q, color)

    def draw(self, sources, at, turning=(), sweep=0, today=""):
        n, R = len(sources), self.rows * self.aspect
        step = max(1, min(2, (self.rows - 4) // max(n - 1, 1)))
        for day in range(TURN):  # the scale: a dot a day, a line every five
            for k in range(1 if day % 5 else 7):
                i, j = self.place(R - k * .3, day / TURN)
                self.dot(i, j, "ring" if day % 5 else "main")
        labels = []
        for k, s in enumerate(sources):
            r, here = (self.rows - 2 - (n - 1 - k) * step) * self.aspect, k == at
            read = s["on"] and s["days"] is not None  # otherwise its mark waits at the bottom, empty
            age = min(s["days"], TURN - 1) / TURN if read else .5
            busy = s["id"] in turning  # being read right now: its mark goes round
            if busy:
                age = (sweep + age * read) % 1
            color = "hot" if here else "warn" if s["old"] else "main" if s["on"] else "low"
            self.orbit(r, read or busy, age, "embers" if here else "ring", color)
            labels.append((*self.place(r, age), s, color, here, read or busy))
        for i, j, s, color, here, full in labels:
            self.mark(i, j, color if color != "low" else "ring", full)
        self.mark(0, 0, "main", True)
        taken = {(gx // 2, gy // 4) for gx, gy in self.dots}
        for row in range(-self.rows + 2, self.rows - 1):  # the axis, only where it crosses nothing
            if (self.gx // 2, self.gy // 4 + row) not in taken:
                self.dot(0, row * 4, "ring")
        bits = {}
        for (gx, gy), color in self.dots.items():
            X, Y = gx // 2, gy // 4
            old = bits.get((X, Y), (0, color))
            bits[X, Y] = old[0] | [[1, 8], [2, 16], [4, 32], [64, 128]][gy % 4][gx % 2], max(old[1], color, key=RANK.get)
        for (X, Y), (b, color) in bits.items():
            self.c.put(X, Y, chr(0x2800 + b), color)
        for i, j, s, color, here, _ in labels:  # names go outwards, on the row of their mark
            X, Y, name = (self.gx + i) // 2, (self.gy + j) // 4, s["name"].upper()
            if i >= 0:
                self.c.put(X + 2, Y, f" {name} ", color, here)
            else:
                self.c.put(X - 3 - width(name), Y, f" {name} ", color, here)
        cx, cy = self.gx // 2, self.gy // 4
        self.c.put(cx - width(today) // 2, cy - self.rows - 1, today, "main")
        for day in (10, 20):
            i, j = self.place(R + 2.2, day / TURN)
            X = (self.gx + i) // 2
            self.c.put(X if i > 0 else X - 1, (self.gy + j) // 4, str(day), "low")


# ---------- what the archive says ----------

def days_since(date):
    return (datetime.now(timezone.utc).date() - datetime.strptime(date[:10], "%Y-%m-%d").date()).days if date else None


def short(url):
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


def plain(s):
    """Without capitals and accents, letter by letter: positions stay the same."""
    return "".join((unicodedata.normalize("NFD", c)[0].lower() or c)[0] for c in s)


class Archive:
    """A read-only look at settings and database: opening the panel changes nothing."""

    def __init__(self, taste, names):
        cfg = taste.load_config()["sources"]
        self.taste = taste
        self.home, self.sources, self.reachable = taste.HOME, [], True
        rows, latest = {}, {}
        if os.path.exists(taste.DB):
            try:
                db = self.open()
                for s, n, t, a in db.execute("SELECT source, count(*), sum(coalesce(tags,'')!=''), max(added) FROM items GROUP BY source"):
                    rows[s] = (n, t, a)
                    latest[s] = db.execute(f"SELECT {self.ENTRY} FROM items i WHERE source=? ORDER BY coalesce(liked, added) DESC, rowid DESC LIMIT 6",
                                           (taste.CODED_PIN, s)).fetchall()
                db.close()
            except sqlite3.Error:
                self.reachable = False
        elif os.path.exists(taste.CONFIG) and not os.path.isdir(os.path.dirname(taste.HOME)):
            self.reachable = False
        order = list(NAMES) + sorted((set(cfg) | set(rows)) - set(NAMES) - {"manual"}) + (["manual"] if "manual" in rows else [])
        for s in order:
            c, (n, t, added) = cfg.get(s, {}), rows.get(s, (0, 0, None))
            on = s == "manual" or bool(c.get("allowed"))
            days = 0 if s == "manual" else days_since(c.get("read") or added)
            links = [f"https://www.pinterest.com/{b}/" for b in c.get("boards", [])] or ([PAGES[s]] if on and s in PAGES else [])
            self.sources.append({"id": s, "name": names(s), "on": on, "n": n, "tagged": n if s == "github" else t,  # a star is found by its readme too
                                 "days": days, "old": on and (days or 0) >= OLD_DAYS, "links": links,
                                 "latest": [self.entry(*row)[1:4] for row in latest.get(s, [])]})

    # the address that opens: see CODED_PIN
    ENTRY = "i.source, i.handle, i.text, CASE WHEN i.url LIKE ? THEN coalesce(json_extract(i.media, '$[0].url'), i.url) ELSE i.url END, i.tags"

    def open(self):
        return sqlite3.connect(Path(self.taste.DB).resolve().as_uri() + "?mode=ro", uri=True)

    @staticmethod
    def entry(source, handle, text, url, tags):
        """What a line shows of a saved thing: source, who, words, address, tags. Without words, its tags speak."""
        who, tags = clean(handle), clean((tags or "").replace(",", ", "))
        text = clean(re.sub(r"\.? ?Board: .*", "", text or "")) or tags
        repo, _, rest = text.partition(" ")
        if who and repo.lower().startswith(who.lower() + "/"):
            return source, repo, rest, url, tags
        return source, "@" + who if who else "", text, url, tags

    def count(self):
        return {s["id"]: s["n"] for s in self.sources}

    def words(self, typed):
        """What was typed, word by word, each with its meaning in English: 'bottoni scuri' -> [bottoni, button], [scuri, dark]"""
        out = []
        for w in re.findall(r"[^\W_]+", typed.lower()):
            means = [word for start, word in MEANS_IT.items() if w.startswith(start) or (len(w) > 3 and start.startswith(w))]
            out.append(list(dict.fromkeys([w, *means])))
        return out

    def ask(self, sql, *values):
        """Rows from the connected sources only. `{on}` in the question stands for them."""
        on = [s["id"] for s in self.sources if s["on"]]
        try:
            db = self.open()
            try:
                return db.execute(sql.replace("{on}", ",".join("?" * len(on))), [*values, *on]).fetchall()
            finally:
                db.close()
        except sqlite3.Error:
            return []

    def search(self, words):
        """Everything that has all the words, or their beginning, the closest first. Rows for `entry`."""
        if not words:
            return []
        match = " AND ".join("(" + " OR ".join(f'"{v}"*' for v in same) + ")" for same in words)
        return self.ask(f"SELECT {self.ENTRY} FROM fts JOIN items i ON i.id=fts.id WHERE fts MATCH ? AND i.source IN ({{on}}) "
                        "ORDER BY bm25(fts, 0, 1.0, 1.0, 6.0), coalesce(i.liked, i.added) DESC", self.taste.CODED_PIN, match)

    def common_tags(self, n=16):
        seen = collections.Counter(t.strip() for tags, in self.ask("SELECT tags FROM items WHERE source IN ({on})") for t in (tags or "").split(","))
        return [clean(t) for t, _ in seen.most_common(n + 3) if t not in ("", "non-design", "unclear")][:n]


# ---------- the page ----------

class Panel:
    def __init__(self, taste):
        self.taste, self.lang = taste, language()
        self.t = TEXT[self.lang]
        self.at, self.note, self.note_color = 0, "", None
        self.mode, self.typed, self.links = "list", "", []
        self.tick, self.turning, self.progress, self.job_name, self.error = 0, set(), "", "", ""
        self.words, self.hits, self.pick, self.top, self.tags = [], [], 0, 0, []
        self.reload()
        if not any(s["on"] for s in self.a.sources):
            self.say(self.t["none"])

    def reload(self):
        self.a = Archive(self.taste, self.name)

    def look(self):
        """Search again, after each letter."""
        self.words = self.a.words(self.typed)
        self.hits, self.pick, self.top = self.a.search(self.words), 0, 0

    @property
    def lit(self):
        """The source to light up: the selected one or, in a search, where the selected result comes from."""
        if self.mode != "find" or not self.typed.strip():
            return self.at
        return next((i for i, s in enumerate(self.a.sources) if self.hits and s["id"] == self.hits[self.pick][0]), -1)

    @property
    def now(self):
        return self.a.sources[self.at]

    def name(self, s):
        return self.t["links"] if s == "manual" else NAMES.get(s, s.capitalize())

    def say(self, text, color=None):
        self.note, self.note_color = text, color

    def when(self, s):
        d, t = s["days"], self.t
        if s["id"] in self.turning:
            return t["reading"]
        if s["id"] == "manual" or not self.a.reachable:
            return ""
        return t["never"] if d is None else t["today"] if d < 1 else t["yesterday"] if d == 1 else t["ago"].format(n=d)

    def unit(self, s):
        return self.t[s["id"] if s["id"] in ("github", "pinterest", "x") else "items"]

    def table(self, c, x, y, w):
        """Every fact in its own column: name, leader dots, amount, unit, age."""
        ages = max(width(self.t["ago"].format(n=99)), width(self.t["off"]))
        units = max(width(self.unit(s)) for s in self.a.sources)
        end = x + w - ages - 3 - units  # where units start
        names = min(max(width(s["name"]) for s in self.a.sources), max(end - 10 - x, 4))
        finding, lit = self.mode == "find", self.lit
        found = collections.Counter(hit[0] for hit in self.hits) if finding and self.typed.strip() else None
        for i, s in enumerate(self.a.sources):
            here = i == lit
            if here and not finding:
                c.put(x - 2, y + i, ">", "hot")
                c.cursor = (x - 2, y + i)
            c.put(x, y + i, cut(s["name"].upper(), names), "hot" if here else "main" if s["on"] else "low", here)
            for k in range(x + names + 2, end - 6, 2):
                c.put(k, y + i, "·", "faint")
            if s["on"] or s["n"]:
                n = s["n"] if found is None or not s["on"] else found[s["id"]]  # in a search, how many of its things have the words
                c.right(end - 1, y + i, str(n) if self.a.reachable else "–", None if s["on"] and (n or found is None) else "low", here)
                c.put(end, y + i, self.unit(s).upper(), "mid" if s["on"] else "low")
            else:
                c.right(end - 1, y + i, "–", "low")
            reading = s["id"] in self.turning
            c.right(x + w, y + i, (self.when(s) if s["on"] or reading else self.t["off"]).upper(), "hot" if reading else "warn" if s["old"] else "mid" if s["on"] else "low")
        return y + len(self.a.sources)

    def detail(self, c, x, y, w, end):
        """Where the selected source comes from, and the last things taken from it. Numbers open links."""
        s, t = self.now, self.t
        self.links = []

        def link(url, who, text, column=0):
            nonlocal y
            self.links.append(url)
            c.put(x, y, f"[{len(self.links)}]", "hot")
            if column:
                c.put(x + 5, y, who, "mid", room=column)
            at = x + 5 + (column + 2 if column else 0)
            c.put(at, y, text or t["untitled"], None if text else "low", room=x + w - at)
            y += 1

        def para(text, color):
            nonlocal y
            for part in fold(text, w):
                if y < end:
                    c.put(x, y, part, color)
                    y += 1

        how = {"github": "how_github", "pinterest": "how_pinterest", "x": "how_x", "manual": None}.get(s["id"], "how_agent")
        if how and not (s["on"] and s["n"]):
            para(t[how], "mid")
            y += 1
        for url in s["links"][:9]:
            if y < end:
                link(url, "", short(url))
        y += bool(s["links"])
        if s["on"] and s["n"]:
            untagged = s["n"] - s["tagged"]
            talk = fold(t["untagged"].format(n=untagged), w) if untagged else []
            rows = s["latest"][:9 - len(self.links)]
            column = min(max([width(who) for who, _, _ in rows] or [0]), w // 3)
            for who, text, url in rows:
                if y >= end - (len(talk) + 1 if talk else 0):
                    break
                link(url, who, text, column)
            if talk and y + len(talk) < end:
                y += 1
                para(" ".join(talk), "mid")

    def bar(self, c, x, y, w):
        """Closed it is one more key; open, one types there and the amount found is at its end."""
        t = self.t
        if self.mode != "find":
            usable = self.can_find
            c.put(x, y, "[f]", "hot" if usable else "faint")
            c.put(x + 5, y, t["k_find"], "mid" if usable else "faint")
            return
        at = c.put(x, y, t["find"].upper(), "main", True) + 2
        amount = f"{len(self.hits)} {t['found1' if len(self.hits) == 1 else 'found'].upper()}" if self.typed.strip() else ""
        end, shown = x + w - width(amount), self.typed
        while width(shown) > end - at - 3:
            shown = shown[1:]
        after = c.put(at, y, shown, None, True)
        c.cursor = (after, y)
        for k in range(end - 2, after + 1, -2):
            c.put(k, y, "·", "faint")
        c.put(end, y, amount, "hot" if self.hits else "low")

    @property
    def can_find(self):
        return self.a.reachable and any(s["on"] and s["n"] for s in self.a.sources)

    def results(self, c, x, y, w, end):
        """What was found, wherever it comes from. The words looked for are lit, or the tag that has them."""
        t = self.t
        if not self.hits:
            talk = [t["nothing"].format(q=clean(self.typed))] if self.typed.strip() else [t["find_how"]]
            talk += [t["find_tags"].format(l=", ".join(self.tags))] if self.tags else []
            for k, text in enumerate(talk):
                for part in fold(text, w):
                    if y < end:
                        c.put(x, y, part, "mid" if k or not self.typed.strip() else None)
                        y += 1
                y += 1
            return
        room = max(end - y, 1)
        self.top = max(min(self.top, self.pick), self.pick - room + 1)
        rows = [self.a.entry(*row) for row in self.hits[self.top:self.top + room]]
        names = max(width(s["name"]) for s in self.a.sources if s["on"])
        names = min(names, w // 4)
        column = min(max(width(hit[1]) for hit in rows), w // 3) if w >= 50 else 0
        lit = re.compile(r"(?<![^\W_])(?:" + "|".join(re.escape(plain(v)) for same in self.words for v in same) + ")")
        for k, (source, who, text, _, tags) in enumerate(rows):
            here = self.top + k == self.pick
            if here:
                c.put(x - 2, y, ">", "hot")
            c.put(x, y, cut(self.name(source).upper(), names), "hot" if here else "low", here)
            at = x + names + 2
            if column:
                self.lighted(c, at, y, cut(who, column), "mid", here, lit)
                at += column + 2
            elif who and source == "github":
                text = f"{who} {text}"
            left = x + w - at
            if not lit.search(plain(cut(text, left))) and not (column and lit.search(plain(cut(who, column)))):  # say why it is here
                why, deep = [tag for tag in tags.split(", ") if lit.search(plain(tag))], lit.search(plain(text))
                if why:
                    text = " · ".join([*why[:2], *([text] if text and text != tags else [])])
                elif deep:  # further along in a long text: start from the word before
                    text = "…" + text[text.rfind(" ", 0, max(deep.start() - 10, 0)) + 1:]
            self.lighted(c, at, y, cut(text or t["untitled"], left), None if text else "low", here, lit)
            y += 1

    @staticmethod
    def lighted(c, x, y, text, color, bold, lit):
        c.put(x, y, text, color, bold)
        for m in lit.finditer(plain(text)):
            c.put(x + width(text[:m.start()]), y, text[m.start():m.end()], "main", bold)

    def keys(self, c, x, y, w):
        """Above the keys to look around, below those that change something. They never move: one that cannot be used now is faint."""
        s, t = self.now, self.t
        words = [max(width(t[k]) for k in ("k_pick", "k_connect", "k_board", "k_archive")), width(t["k_off"]), 0]
        if self.mode == "find":
            return self.hints(c, x, y, w, [[("↑↓", t["k_pick"], len(self.hits) > 1), (t["enter"], t["k_open"], bool(self.hits)), ("esc", t["k_close"], True)]], words)
        mine = s["id"] != "manual"
        connect = {"pinterest": "k_board", "x": "k_archive"}.get(s["id"], "k_connect") if s["on"] else "k_connect"
        self.hints(c, x, y, w, [
            [("↑↓", t["k_pick"], True), (f"1-{len(self.links)}" if len(self.links) > 1 else "1", t["k_open"], bool(self.links)), ("q", t["k_quit"], True)],
            [("c", t[connect], mine and not (s["on"] and s["id"] == "github")), ("d" if self.lang == "en" else "s", t["k_off"], mine and s["on"]),
             ("a", t["k_update"], any(z["on"] for z in self.a.sources))]], words)

    @staticmethod
    def hints(c, x, y, w, rows, labels=(0, 0, 0)):
        """Keys and their words, in the same columns on every row. `labels` are the least widths of the words."""
        columns = [[row[i] if i < len(row) else ("", "", False) for row in rows] for i in range(max(map(len, rows)))]
        sizes = [(max(max(width(k) for k, *_ in col) + 3, 6 if i == 1 and labels[0] else 0), max(labels[i], *(width(what) for _, what, _ in col))) for i, col in enumerate(columns)]
        gap = max(1, min(4, (w - sum(map(sum, sizes))) // max(len(sizes) - 1, 1)))
        for col, (key, label) in zip(columns, sizes):
            for j, (k, what, usable) in enumerate(col):
                if k:
                    c.put(x, y + j, f"[{k}]", "hot" if usable else "faint")
                    c.put(x + key, y + j, what, "mid" if usable else "faint")
            x += key + label + gap

    def ask(self, c, x, y, w):
        """An open question takes the place of the detail, never a window on top. Returns the keys to show."""
        s, t, m = self.now, self.t, self.mode

        def para(text, color=None, bold=False):
            nonlocal y
            for part in fold(text, w):
                c.put(x, y, part, color, bold)
                y += 1

        if m == "input":
            para(t[f"in_{s['id']}"], None, True)
            if s["id"] == "x":
                para(t["in_x_how"], "mid")
            shown = self.typed
            while width(shown) > w - 4:  # the end of a long address is the part being typed
                shown = shown[1:]
            c.put(x, y + 1, ">", "hot")
            c.cursor = (c.put(x + 2, y + 1, shown), y + 1)
            y += 3
            para(t["privacy"], "mid")
            return [(t["enter"], t["k_ok"]), ("esc", t["k_back"])]
        if m in ("ask_on", "ask_off", "ask_github"):
            para(t[m].format(s=s["name"]), None, True)
            if m != "ask_off":
                y += 1
                para(t["privacy"], "mid")
            return [("y" if self.lang == "en" else "s", t["yes"]), ("n", t["no"])]
        para(t["working"].format(s=self.job_name), None, True)
        c.put(x, y, self.progress, "mid", room=w)
        return [("esc", t["k_stop"])]

    def frame(self, w, h, aspect=2.1):
        c, t = Canvas(w, h), self.t
        if w < 58 or h < max(17, 11 + len(self.a.sources)):
            c.put(1, 1, t["small"], room=w - 2)
            return c
        W, H = min(w, 176), min(h, 50)
        X, Y = (w - W) // 2, (h - H) // 2
        L, T, R, B = X + 2, Y + 1, X + W - 3, Y + H - 2  # the frame: only its corners are drawn
        for x, y, s in ((L, T, "┌─"), (R - 1, T, "─┐"), (L, B, "└─"), (R - 1, B, "─┘")):
            c.put(x, y, s, "main")
        c.put(L + 3, T, "BUONGUSTO", "main", True)
        if self.a.reachable:
            c.right(R - 2, T, t["saved"].upper(), "mid")
            c.right(R - 3 - width(t["saved"]), T, str(sum(s["n"] for s in self.a.sources if s["on"])), "hot", True)
        shown = [s for s in self.a.sources if s["id"] != "manual"]
        x, side = L + 5, 0
        if W >= 108 and H >= 24 and len(shown) <= 9:
            tall = H - 6 - (1 - H % 2)
            side = min(W // 2 - 2, W - 63, int(tall * aspect) + 8)  # the column beside it keeps room for its keys
            dial = Dial(c, L + 1, T + 2, side, tall, aspect)
            if dial.rows >= len(shown) + 2:
                dial.draw(shown, self.lit if self.lit < len(shown) else -1, self.turning, self.tick / 24, t["today"].upper())
                c.put(L + 3, B, t["scale"].format(n=TURN).upper(), "low")
                x = L + side + 7
            else:
                side = 0
        foot = B - 3
        bar = foot - (2 if H >= 30 else 1)
        w = R - 2 - x
        y = T + 4
        # in a low window the results need the place of the sources
        table = self.mode != "find" or bar - 1 - (y + len(self.a.sources) + 2) >= 6
        c.put(x, T + 2, t["sources" if table else "results"].upper(), "low")
        if not self.a.reachable:
            for part in fold(t["no_disk"].format(p=self.a.home), w):
                c.put(x, y, part, "warn")
                y += 1
            y += 1
        if table:
            y = self.table(c, x, y, w) + 2
        note = fold(self.note, w)[:3] if self.note else []
        if self.mode == "list":
            self.detail(c, x, y, w, bar - 1 - (len(note) + 1 if note else 0))
        elif self.mode == "find":
            self.results(c, x, y, w, bar - 1)
        if self.mode in ("list", "find"):
            self.bar(c, x, bar, w)
            self.keys(c, x, foot, w)
        else:
            self.hints(c, x, foot, w, [[], [(k, what, True) for k, what in self.ask(c, x, y, w)]])
        for k, part in enumerate(note):
            c.put(x, bar - 1 - len(note) + k, part, self.note_color or "main")
        return c

    def page(self):
        """The same facts, once and without colours, for a pipe or an agent."""
        c = Canvas(80, len(self.a.sources) + 1)
        self.at = -1
        self.table(c, 2, 0, 76)
        out = ["BUONGUSTO", ""] + ([self.t["no_disk"].format(p=self.a.home), ""] if not self.a.reachable else [])
        out += [re.sub(r"\x1b\[\d*m", "", x).rstrip() for x in c.lines(lambda *_: "")]
        out += [f"  {short(u)}" for s in self.a.sources for u in s["links"]] or [f"  {self.t['none']}"]
        return "\n".join(out)


# ---------- the terminal ----------

class Screen:
    """Takes the terminal and always gives it back, whatever happens in between."""

    def __enter__(self):
        self.fd = sys.stdin.fileno()
        self.saved, self.buffer = termios.tcgetattr(self.fd), b""
        for s in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(s, lambda *_: sys.exit(1))
        signal.signal(signal.SIGTSTP, signal.SIG_IGN)
        tty.setcbreak(self.fd)
        self.write("\x1b[?1049h\x1b[?2004h")
        self.palette = LIGHT if self.is_light() else DARK
        return self

    def is_light(self):
        """Ask the terminal for its background. One that does not answer is taken for dark."""
        self.write("\x1b]11;?\x07\x1b[c")  # every terminal answers the second question: no need to wait for the first
        while not re.search(rb"\x1b\[\?[\d;]*c", self.buffer) and self.fill(.2):
            pass
        m = re.search(rb"\x1b\]11;rgba?:([0-9a-fA-F]+)/([0-9a-fA-F]+)/([0-9a-fA-F]+)[^\x07\x1b]*(?:\x07|\x1b\\)", self.buffer)
        self.buffer = re.sub(rb"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[\?[\d;]*c", b"", self.buffer)
        return bool(m) and sum(k * int(v, 16) / (16 ** len(v) - 1) for k, v in zip((.3, .59, .11), m.groups())) > .5

    def paint(self, color, bold):
        out = "\x1b[0" + (";1" if bold else "")
        if color and not os.environ.get("NO_COLOR"):
            rgb = self.palette[color]
            if os.environ.get("COLORTERM") in ("truecolor", "24bit"):
                out += ";38;2;%d;%d;%d" % rgb
            else:  # the nearest of the 256 that every terminal has
                out += ";38;5;%d" % (16 + sum(k * (0 if v < 48 else 1 if v < 115 else (v - 35) // 40) for k, v in zip((36, 6, 1), rgb)))
        return out + "m"

    def size(self):
        """Columns, rows and the shape of a cell, when the terminal tells it."""
        rows, cols, wide, tall = struct.unpack("HHHH", fcntl.ioctl(self.fd, termios.TIOCGWINSZ, b"\0" * 8))
        aspect = (tall / rows) / (wide / cols) if rows and cols and wide and tall else 2.1
        return cols or 80, rows or 24, min(max(aspect, 1.5), 3.5)

    def __exit__(self, *_):
        self.write("\x1b[?2004l\x1b[?25h\x1b[?1049l")
        termios.tcsetattr(self.fd, termios.TCSAFLUSH, self.saved)

    @staticmethod
    def write(s):
        sys.stdout.write(s)
        sys.stdout.flush()

    def draw(self, canvas):
        """The cursor stays in sight, on the selected row or where one types: effects and screen readers follow it."""
        x, y = canvas.cursor
        self.write("\x1b[?2026h\x1b[?25l\x1b[H" + "\r\n".join(canvas.lines(self.paint)) + f"\x1b[J\x1b[{y + 1};{x + 1}H\x1b[?25h\x1b[?2026l")

    def fill(self, wait):
        if select.select([self.fd], [], [], wait)[0]:
            got = os.read(self.fd, 65536)
            if not got:  # the window was closed
                sys.exit(1)
            self.buffer += got
            return True
        return False

    def key(self, wait):
        """One key, or ('paste', text). None when nothing happened."""
        if not self.buffer and not self.fill(wait):
            return None
        if self.buffer == b"\x1b":  # escape alone, or the start of an arrow
            self.fill(0.03)
        b = self.buffer
        if b.startswith(b"\x1b[200~"):
            while b"\x1b[201~" not in self.buffer and self.fill(1):
                pass
            text, _, self.buffer = self.buffer[6:].partition(b"\x1b[201~")
            return "paste", text.decode("utf-8", "ignore")
        if b.startswith(b"\x1b]"):  # a late answer about the background: not a key
            while not re.search(rb"\x07|\x1b\\", self.buffer) and self.fill(.2):
                pass
            self.buffer = re.sub(rb"^\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?", b"", self.buffer)
            return "other"
        m = re.match(rb"\x1b[\[O][?]?[0-9;]*[A-Za-z~]", b)
        if m:
            self.buffer = b[m.end():]
            return {b"A": "up", b"B": "down", b"C": "right", b"D": "left"}.get(m.group()[-1:], "other")
        if b[:1] == b"\x1b":
            self.buffer = b[1:]
            return "esc"
        size = 1 if b[0] < 0xC0 else 2 if b[0] < 0xE0 else 3 if b[0] < 0xF0 else 4
        while len(self.buffer) < size and self.fill(0.05):
            pass
        ch, self.buffer = self.buffer[:size].decode("utf-8", "ignore"), self.buffer[size:]
        return {"\r": "enter", "\n": "enter", "\x7f": "back", "\x08": "back", "\x15": "wipe"}.get(ch, ch)


# ---------- acting ----------

def x_likes_file(typed):
    """What a person drags in: the zip, the folder or the file itself. Returns the path of like.js, and the folder to delete after."""
    try:
        path = shlex.split(typed)[0] if not os.path.exists(typed) else typed
    except (ValueError, IndexError):
        path = typed
    path = os.path.expanduser(path)
    if os.path.isdir(path):
        path = next((p for p in (os.path.join(path, "data", "like.js"), os.path.join(path, "like.js")) if os.path.isfile(p)), "")
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            inside = next((n for n in z.namelist() if re.search(r"(^|/)data/like\.js$", n)), None)
            if inside:
                tmp = tempfile.mkdtemp(prefix="buongusto-")
                with z.open(inside) as src, open(os.path.join(tmp, "like.js"), "wb") as dst:
                    shutil.copyfileobj(src, dst)
                return dst.name, tmp
        path = ""
    return (path, None) if path.endswith(".js") and os.path.isfile(path) else (None, None)


def copy(text):
    for cmd in (["pbcopy"], ["wl-copy"], ["xclip", "-selection", "clipboard"], ["clip"]):
        if shutil.which(cmd[0]):
            return subprocess.run(cmd, input=text.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    return False


class App(Panel):
    def __init__(self, taste, screen):
        super().__init__(taste)
        self.screen = screen

    def draw(self):
        self.screen.draw(self.frame(*self.screen.size()))

    def command(self, *args):
        """Run one command of the script, with a sign of life. True, False, or None when the user stopped it."""
        p = subprocess.Popen([sys.executable, os.path.abspath(self.taste.__file__), *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, start_new_session=True, env={**os.environ, "PYTHONUNBUFFERED": "1"})
        out = b""
        try:
            os.set_blocking(p.stdout.fileno(), False)
            while True:
                more = p.stdout.read()
                if more:
                    out += more
                    self.progress = clean((out.decode("utf-8", "replace").strip().splitlines() or [""])[-1])
                if p.poll() is not None and not more:
                    break
                self.tick += 1
                self.draw()
                if self.screen.key(0.08) == "esc":
                    return None
        finally:
            if p.poll() is None:  # the script saves at the end of each step: stopping it leaves the archive whole
                os.killpg(p.pid, signal.SIGTERM)
                p.wait()
        self.error = next((clean(x) for x in reversed(out.decode("utf-8", "replace").splitlines()) if re.search(r"error|cannot|no public|try again", x)), "")
        if p.returncode:
            lines = [clean(x) for x in out.decode("utf-8", "replace").splitlines() if x.strip()]
            self.error = " ".join(lines[-3:])
        return p.returncode == 0

    def explain(self):
        text = self.error
        if self.lang == "it":
            text = next((it for rx, it in ERRORS_IT if re.search(rx, text)), text)
        return re.sub(r"^error: ", "", text) or self.t["failed"]

    def work(self, label, *commands, undo=None, everything=False):
        """Run commands in a row and tell what changed, counting before and after."""
        before, self.mode, self.job_name, self.progress = self.a.count(), "work", label, ""
        self.turning, self.tick = {self.now["id"]} if everything is False else {s["id"] for s in self.a.sources if s["on"]} & {"github", "pinterest"}, 0
        self.say("")
        ok = True
        for c in commands:
            ok = self.command(*c)
            if not ok:
                break
        if not ok and undo:
            why = self.error
            self.command(*undo)
            self.error = why
        self.reload()
        self.mode, self.turning = "list", set()
        new = [f"+{n - before.get(s, 0)} {self.name(s)}" for s, n in self.a.count().items() if n > before.get(s, 0)]
        if ok:
            self.say(self.t["new"].format(l=", ".join(new)) if new else self.t["nothing_new"])
        elif ok is None:
            self.say(self.t["stopped"])
        else:
            self.say(self.explain(), "warn")
        return ok

    def connect(self):
        s = self.now
        if s["id"] == "manual":
            return
        if s["id"] in ("pinterest", "x"):
            self.mode, self.typed = ("ask_on", "") if not s["on"] and s["n"] else ("input", "")
        elif s["id"] == "github":
            if s["on"]:
                return
            if shutil.which("gh"):
                self.mode = "ask_github"
            else:
                self.say(self.t["no_gh"], "warn")
        elif not s["on"] and s["n"]:
            self.mode = "ask_on"
        else:
            self.tell_agent("say_connect" if not s["on"] else "say_update")

    def tell_agent(self, what):
        phrase = self.t[what].format(s=self.name(self.now["id"]))
        self.say(f"{self.t['say']} “{phrase}”. " + (self.t["copied"] if copy(phrase) else ""))

    def confirm(self):
        s, typed = self.now, self.typed.strip()
        undo = None if s["on"] else ("deny", s["id"])  # a connection that brought nothing is not left open
        if not typed:
            self.mode = "list"
        elif s["id"] == "pinterest":
            if self.work("Pinterest", ("allow", "pinterest"), ("pinterest", "--", typed), undo=undo) is False:
                self.mode = "input"  # what was typed stays there, to be corrected
        else:
            path, tmp = x_likes_file(typed)
            if not path:
                self.say(self.t["x_not_found"], "warn")
                return
            try:
                self.work("X", ("allow", "x"), ("import-x-archive", path), undo=undo)
            finally:
                if tmp:
                    shutil.rmtree(tmp, ignore_errors=True)

    def answer(self, yes):
        s, m = self.now["id"], self.mode
        self.mode = "list"
        if not yes:
            return
        if m == "ask_github":
            self.work("GitHub", ("allow", "github"), ("github",), ("libs",), undo=("deny", "github"))
        else:
            ok = self.work(self.name(s), ("allow" if m == "ask_on" else "deny", s))
            if ok:
                self.say(self.t["is_on" if m == "ask_on" else "is_off"].format(s=self.name(s)))

    def update(self):
        on = {s["id"] for s in self.a.sources if s["on"]}
        if not on - {"manual"}:
            return self.say(self.t["none"])
        ok = self.work(self.t["everything"], ("update",), everything=True)
        x = next(s for s in self.a.sources if s["id"] == "x")
        if ok and x["on"] and (x["days"] or 0) >= OLD_DAYS:
            self.say(f"{self.note} {self.t['x_browser']}")

    def press(self, k):
        """False to leave."""
        if self.mode in ("input", "find"):
            before = self.typed
            if k == "esc":
                self.mode = "list"
            elif k == "enter" and self.mode == "find":
                if self.hits:
                    webbrowser.open(self.hits[self.pick][3])
            elif k in ("up", "down"):
                if self.mode == "find" and self.hits:
                    self.pick = (self.pick + (1 if k == "down" else -1)) % len(self.hits)
            elif k == "enter":
                self.confirm()
            elif k == "back":
                self.typed = self.typed[:-1]
            elif k == "wipe":
                self.typed = ""
            elif isinstance(k, tuple):
                self.typed += clean(k[1])
            elif len(k) == 1 and k.isprintable():
                self.typed += k
            if self.mode == "find" and self.typed != before:
                self.look()
            return True
        if isinstance(k, tuple):
            return True
        if self.mode != "list":
            if k in ("y", "s", "Y", "S", "enter"):
                self.answer(True)
            elif k in ("n", "N", "esc", "q"):
                self.answer(False)
            return True
        self.say("")
        if k in ("q", "esc"):
            return False
        if k in ("up", "k", "left", "down", "j", "right"):
            self.at = (self.at + (1 if k in ("down", "j", "right") else -1)) % len(self.a.sources)
        elif k == "enter" or (len(k) == 1 and k in "123456789"):
            n = 0 if k == "enter" else int(k) - 1
            if n < len(self.links):
                webbrowser.open(self.links[n])
            elif k == "enter":
                self.connect()
        elif k in ("f", "/") and self.can_find:
            self.mode, self.typed, self.tags = "find", "", self.a.common_tags()
            self.look()
        elif k == "c":
            self.connect()
        elif k in ("a", "u"):
            self.update()
        elif k in ("d", "s") and self.now["on"] and self.now["id"] != "manual":
            self.mode = "ask_off"
        return True

    def run(self):
        size = None
        while True:
            if not self.screen.buffer:  # when keys come fast, only the last one is worth drawing
                self.draw()
            size, k = self.screen.size(), None
            while k is None and size == self.screen.size():
                k = self.screen.key(0.25)
            if k is not None and not self.press(k):
                return


def run(taste):
    if not (termios and sys.stdin.isatty() and sys.stdout.isatty()) or os.environ.get("TERM", "dumb") == "dumb":
        print(Panel(taste).page())
        return
    try:
        with Screen() as screen:
            App(taste, screen).run()
    except KeyboardInterrupt:
        pass
