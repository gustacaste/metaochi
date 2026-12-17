#!/usr/bin/env python3
"""Metaochi: the app side of the gadget's pages. Runs on your computer.

It fetches the data, builds a page the round gadget draws (cards of a value
and views: charts, lists, text, tiles, rings and pictures, swiped through by
touch), saves it as JSON where the gadget can read it, and prints what to show
and say:

    {"page_file": "metaochi/pages/stock-META.json",
     "say": "facts to describe in the spoken reply"}

Then: the gadget's screen.show_file with that page_file.

    python3 app.py weather [--place Paris] [--units f|c] [--default]
    python3 app.py stock META [--default]
    python3 app.py dashboard --stock META --place Paris [--default]
    python3 app.py image URL-or-FILE [--title T] [--caption C] [--default]   # needs Pillow
    python3 app.py video --input CLIP.mp4 [--input MORE.mp4] [--title T] [--loop] [--mute]  # Pillow + ffmpeg
                         # with the clip's own sound (MJV2), played after the agent's reply
    python3 app.py video --frames DIR [--fps 12] [--audio SOUND]   # frames you drew, a soundtrack
    python3 app.py video --demo                   # a made-up animation, to try the gadget
    python3 app.py demo [--default]          # made-up data, no internet needed
    python3 app.py showcase [--default]      # every kind of view, made-up data

Every command takes --for round|stick (default round): the gadget the page is for,
which sizes its pictures (the Round's 466 px circle, the Stick's 135 x 240) and
names its default page.

Standard library only, except image (Pillow: pip install pillow), which makes any
picture a baseline JPEG the gadget can decode. Pages go to $METAOCHI_PAGES, else
the pages/ folder next to this file; page_file is that path relative to the home
directory, as the file API takes it. A page shown in passing gets a file of its own
(tmp/, kept a day), so no request overwrites another's; a default page is the one
file default-<for>-<name>.json, refreshed in place only by asking for it again with
--default. Pictures get names of their own too, and stay while a page uses them.
"""

import argparse
import array
import concurrent.futures
import csv
import datetime as dt
import glob
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import uuid
import warnings

from contacts import aliases_map, greeting_names, load_contacts

POINTS = 60          # per chart: plenty for a 466 px screen (the gadget takes 120)
XLBL = 10            # characters per x label
UA = "Mozilla/5.0 (Metaochi; +https://gadgets.muse.ai)"
WMO = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog",
       51: "Drizzle", 53: "Drizzle", 55: "Drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
       61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
       71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains", 80: "Showers",
       81: "Showers", 82: "Heavy showers", 85: "Snow showers", 86: "Snow showers",
       95: "Thunderstorm", 96: "Thunderstorm, hail", 99: "Thunderstorm, hail"}


# ---- Plumbing ----

def get(url, timeout=10, limit=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read() if limit is None else r.read(limit + 1)
    if limit is not None and len(data) > limit:
        raise ValueError(f"over {limit // (1024 * 1024)} MB")
    return data


def get_json(url):
    return json.loads(get(url))


def thin(xs, ys, ys2=None, n=POINTS):
    """At most n points, evenly spaced, always keeping the last."""
    if len(ys) <= n:
        return xs, ys, ys2
    idx = sorted({round(i * (len(ys) - 1) / (n - 1)) for i in range(n)})
    pick = lambda a: [a[i] for i in idx] if a is not None else None
    return pick(xs), pick(ys), pick(ys2)


def view(label, xs, ys, ys2=None, kind=None):
    xs, ys, ys2 = thin(xs, ys, ys2)
    v = {"label": label, "x": [str(x)[:XLBL] for x in xs], "y": ys}
    if ys2 is not None:
        v["y2"] = ys2
    if kind:
        v["kind"] = kind
    return v


def pct(a, b):
    return (b - a) / a * 100 if a else 0.0


def signed(p):
    return f"{'+' if p >= 0 else ''}{p:.2f}%"


def validate(page):
    """The gadget's limits (muse_screen.c), so nothing on a page is left out."""
    cards = page.get("cards")
    assert isinstance(cards, list) and 0 < len(cards) <= 6, "1 to 6 cards"
    for c in cards:
        views = c.get("views", [])
        assert len(views) <= 6, "6 views a card at most"
        assert views or c.get("value") or c.get("title"), "a card needs a title, a value or a view"
        for v in views:
            kind = v.get("kind", "line")
            if kind in ("line", "bar"):
                y = v["y"]
                assert 2 <= len(y) <= 120 and all(isinstance(n, (int, float)) and math.isfinite(n) for n in y)
                assert "y2" not in v or len(v["y2"]) == len(y)
                assert all(len(x) <= XLBL for x in v.get("x", []))
            elif kind == "list":
                assert 1 <= len(v["items"]) <= 24, "1 to 24 rows"
            elif kind == "stats":
                assert 1 <= len(v["items"]) <= 6, "1 to 6 tiles"
            elif kind == "ring":
                assert "value" in v or 1 <= len(v.get("rings", [])) <= 3, "a value, or 1 to 3 rings"
            elif kind == "text":
                assert 0 < len(v["text"].encode()) <= 2040, "text up to 2 KB"
            elif kind == "image":
                assert v["path"] and "://" not in v["path"], "an image is a file on the VM"
            elif kind == "video":
                assert v["path"] and "://" not in v["path"], "a video is a file on the VM"
    videos = sum(v.get("kind") == "video" for c in cards for v in c.get("views", []))
    assert videos <= 1, "one video a page"
    size = len(json.dumps(page, ensure_ascii=False).encode())
    assert size <= 96 * 1024, f"page is {size} bytes, over 96 KB"


def pages_folder():
    return os.environ.get("METAOCHI_PAGES") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "pages")


KEEP_S = 24 * 3600   # pages shown in passing, and pictures no page uses, are kept a day


def unique(prefix):
    """A file name no other request gets: the time, and random letters."""
    return f"{prefix}-{dt.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}"


def write_atomic(path, data):
    """Writes through a temporary file of its own, so the gadget never reads
    half a file and two requests at once never share one."""
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


# ---- Cache: repeat asks skip the network so the reply comes back fast ----
# Stocks refresh every 90 s (prices move, but not second to second);
# weather every 15 min. A miss or a stale entry just fetches live again.

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")


def cache_get(key, ttl_s):
    try:
        with open(os.path.join(CACHE_DIR, key + ".json")) as f:
            rec = json.load(f)
        if time.time() - rec["ts"] < ttl_s:
            return rec["data"]
    except Exception:
        pass
    return None


def cache_put(key, data):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = os.path.join(CACHE_DIR, key + ".json.tmp")
        with open(tmp, "w") as f:
            json.dump({"ts": time.time(), "data": data}, f)
        os.replace(tmp, os.path.join(CACHE_DIR, key + ".json"))
    except Exception:
        pass


def image_paths(page_file):
    try:
        with open(page_file, encoding="utf-8") as f:
            page = json.load(f)
    except (OSError, ValueError):
        return set()
    cards = page.get("cards", [page]) if isinstance(page, dict) else []
    names = set()
    for card in cards if isinstance(cards, list) else []:
        views = card.get("views", [card]) if isinstance(card, dict) else []
        for v in views if isinstance(views, list) else []:
            if isinstance(v, dict) and isinstance(v.get("path"), str):
                names.add(os.path.basename(v["path"]))
    return names


def cleanup():
    """Passing pages older than a day go, then pictures older than a day that
    no page left uses. A default page's pictures stay as long as it does."""
    folder, now = pages_folder(), time.time()
    for f in glob.glob(os.path.join(folder, "tmp", "*.json")):
        try:
            if now - os.path.getmtime(f) > KEEP_S:
                os.remove(f)
        except OSError:
            pass   # another request got to it first
    used = set()
    for f in glob.glob(os.path.join(folder, "*.json")) + glob.glob(os.path.join(folder, "tmp", "*.json")):
        used |= image_paths(f)
    media = glob.glob(os.path.join(folder, "img", "*.jpg")) + glob.glob(os.path.join(folder, "vid", "*.mjv"))
    for f in media + glob.glob(os.path.join(folder, "**", ".*.tmp"), recursive=True):
        try:
            if os.path.basename(f) not in used and now - os.path.getmtime(f) > KEEP_S:
                os.remove(f)
        except OSError:
            pass


def vm_path(path):
    """A path as the VM's file API takes it: relative to the home directory."""
    home = os.path.expanduser("~")
    return os.path.relpath(path, home) if path.startswith(home + os.sep) else path


def save(name, page, make_default, target="round"):
    """The page's file: default-<target>-<name>.json for a default (refreshed
    in place, on purpose), else a new file in tmp/. Its VM path."""
    if make_default:
        page["default"] = True
    page.setdefault("updated", dt.datetime.now().strftime("%b %d, %-I:%M %p"))
    validate(page)
    folder = pages_folder()
    if make_default:
        path = os.path.join(folder, f"default-{target}-{name}.json")
    else:
        path = os.path.join(folder, "tmp", unique(name) + ".json")
    write_atomic(path, json.dumps(page, ensure_ascii=False, separators=(",", ":")).encode())
    cleanup()
    return vm_path(path)


# ---- Weather (Open-Meteo, no key) ----

def weather_card(place, units):
    key = f"weather-{place.lower().replace(' ', '-')}-{units}"
    hit = cache_get(key, 900)
    if hit is not None:
        return hit[0], hit[1]
    g = get_json("https://geocoding-api.open-meteo.com/v1/search?"
                 + urllib.parse.urlencode({"name": place, "count": 1, "language": "en", "format": "json"}))
    if not g.get("results"):
        raise SystemExit(f"no place called {place!r}")
    loc = g["results"][0]
    unit = "fahrenheit" if units == "f" else "celsius"
    q = {"latitude": loc["latitude"], "longitude": loc["longitude"], "timezone": "auto",
         "temperature_unit": unit, "forecast_days": 7, "forecast_hours": 24,
         "current": "temperature_2m,weather_code,is_day",
         "hourly": "temperature_2m",
         "daily": "temperature_2m_max,temperature_2m_min,weather_code"}
    w = get_json("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q))
    deg = "°F" if units == "f" else "°C"
    now = round(w["current"]["temperature_2m"])
    sky = WMO.get(w["current"]["weather_code"], "")
    hours = [dt.datetime.fromisoformat(t) for t in w["hourly"]["time"]][:24]
    temps = [round(t) for t in w["hourly"]["temperature_2m"]][:24]
    days = [dt.date.fromisoformat(d) for d in w["daily"]["time"]]
    hi = [round(t) for t in w["daily"]["temperature_2m_max"]]
    lo = [round(t) for t in w["daily"]["temperature_2m_min"]]
    name = loc["name"]
    card = {"title": name, "value": f"{now}{deg}",
            "subtitle": f"{sky} · H {hi[0]}° L {lo[0]}°", "suffix": "°",
            "views": [view("Next 24 h", [h.strftime("%-I%p").lower() for h in hours], temps),
                      view("7 days", [d.strftime("%a") for d in days], hi, lo)]}   # highs over lows
    say = (f"{name}: {now}{deg} and {sky.lower()} now; today high {hi[0]}°, low {lo[0]}°. "
           f"Next 24 hours from {min(temps)}° to {max(temps)}°. "
           f"This week highs {min(hi)}°-{max(hi)}°, lows {min(lo)}°-{max(lo)}°; warmest "
           f"{days[hi.index(max(hi))].strftime('%A')}.")
    cache_put(key, [card, say])
    return card, say


# ---- Stocks (Yahoo Finance chart data; Stooq daily closes if that fails) ----

STOCK_VIEWS = [("1D", "1d", "5m"), ("1W", "5d", "30m"), ("1M", "1mo", "1d"),
               ("6M", "6mo", "1d"), ("1Y", "1y", "1wk")]


def yahoo(symbol, rng, interval):
    q = urllib.parse.urlencode({"range": rng, "interval": interval, "includePrePost": "false"})
    data = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?{q}")
    r = data["chart"]["result"][0]
    meta, ts = r["meta"], r.get("timestamp") or []
    closes = r["indicators"]["quote"][0]["close"]
    off = dt.timedelta(seconds=meta.get("gmtoffset", 0))
    pts = [(dt.datetime.utcfromtimestamp(t) + off, c) for t, c in zip(ts, closes) if c is not None]
    return meta, pts


def parallel(fn, args):
    """fn over args at once (each is a network wait): results in order, or the first error."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(args))) as pool:
        return list(pool.map(fn, args))


def stock_card_yahoo(symbol):
    views, meta, facts = [], None, []
    ranges = parallel(lambda v: yahoo(symbol, v[1], v[2]), STOCK_VIEWS)   # all five at once: a voice turn waits
    for (label, rng, interval), (m, pts) in zip(STOCK_VIEWS, ranges):
        meta = meta or m
        if len(pts) < 2:
            continue
        if label == "1D":
            fmt = "%-I:%M"
        elif label == "1W":
            fmt = "%a %-I%p"
        else:
            fmt = "%b %-d"
        xs = [t.strftime(fmt) for t, _ in pts]
        ys = [round(c, 2) for _, c in pts]
        views.append(view(label, xs, ys))
        hi_i, lo_i = ys.index(max(ys)), ys.index(min(ys))
        facts.append(f"{label}: {ys[0]:.2f} to {ys[-1]:.2f} ({signed(pct(ys[0], ys[-1]))}), "
                     f"high {ys[hi_i]:.2f} ({xs[hi_i]}), low {ys[lo_i]:.2f} ({xs[lo_i]})")
    if not views:
        raise RuntimeError("no prices")
    price = meta.get("regularMarketPrice")
    prev = meta.get("chartPreviousClose") or meta.get("previousClose")
    cur = meta.get("currency", "USD")
    prefix = "$" if cur == "USD" else ""
    change = signed(pct(prev, price)) if price and prev else ""
    name = meta.get("longName") or meta.get("shortName") or symbol
    card = {"title": symbol.upper(), "subtitle": f"{name} · {meta.get('exchangeName', '')} · {cur}",
            "value": f"{prefix}{price:,.2f}" if price else "", "change": change, "prefix": prefix,
            "views": views}
    say = f"{name} ({symbol.upper()}) {prefix}{price:,.2f}, {change} today. " + "; ".join(facts) + "."
    return card, say


def stock_card_stooq(symbol):
    text = get(f"https://stooq.com/q/d/l/?s={urllib.parse.quote(symbol.lower())}.us&i=d").decode()
    rows = [r for r in csv.DictReader(io.StringIO(text)) if r.get("Close") not in (None, "", "N/D")]
    if len(rows) < 2:
        raise RuntimeError("no prices")
    days = [dt.date.fromisoformat(r["Date"]) for r in rows]
    closes = [round(float(r["Close"]), 2) for r in rows]
    views, facts = [], []
    for label, n in (("1W", 5), ("1M", 22), ("6M", 126), ("1Y", 252)):
        xs = [d.strftime("%b %-d") for d in days[-n:]]
        ys = closes[-n:]
        views.append(view(label, xs, ys))
        facts.append(f"{label}: {ys[0]:.2f} to {ys[-1]:.2f} ({signed(pct(ys[0], ys[-1]))}), "
                     f"high {max(ys):.2f}, low {min(ys):.2f}")
    price, prev = closes[-1], closes[-2]
    card = {"title": symbol.upper(), "subtitle": f"Last close {days[-1]:%b %-d} · USD",
            "value": f"${price:,.2f}", "change": signed(pct(prev, price)), "prefix": "$",
            "views": views}
    say = (f"{symbol.upper()} last closed at ${price:,.2f} ({signed(pct(prev, price))}). "
           + "; ".join(facts) + ".")
    return card, say


def stock_card(symbol):
    key = f"stock-{symbol.upper()}"
    hit = cache_get(key, 90)
    if hit is not None:
        return hit[0], hit[1]
    errors = []
    for source in (stock_card_yahoo, stock_card_stooq):
        try:
            card, say = source(symbol)
            cache_put(key, [card, say])
            return card, say
        except Exception as e:   # one source down or changed: try the next
            errors.append(f"{source.__name__}: {e}")
    raise SystemExit(f"no prices for {symbol}: " + " | ".join(errors))


# ---- Demo (made-up data: try the gadget without the internet) ----

def demo_cards():
    days = [dt.date.today() - dt.timedelta(days=i) for i in range(29, -1, -1)]
    price = [round(600 + 12 * math.sin(i / 4) + i * 0.6, 2) for i in range(30)]
    stock = {"title": "DEMO", "subtitle": "Made-up prices · USD", "value": f"${price[-1]:.2f}",
             "change": signed(pct(price[-2], price[-1])), "prefix": "$",
             "views": [view("1W", [d.strftime("%a") for d in days[-7:]], price[-7:]),
                       view("1M", [d.strftime("%b %-d") for d in days], price)]}
    temps = [round(62 + 8 * math.sin((h - 9) / 24 * 2 * math.pi)) for h in range(24)]
    week = [dt.date.today() + dt.timedelta(days=i) for i in range(7)]
    weather = {"title": "Demo City", "value": f"{temps[0]}°F", "subtitle": "Clear · H 70° L 54°",
               "suffix": "°",
               "views": [view("Next 24 h", [f"{(h % 12) or 12}{'a' if h < 12 else 'p'}" for h in range(24)], temps),
                         view("7 days", [d.strftime("%a") for d in week], [70, 72, 69, 66, 71, 74, 73],
                              [54, 55, 53, 52, 54, 57, 56])]}
    return [stock, weather], "Demo page with made-up data: a price curve and a weather forecast."


# ---- Pictures (Pillow) ----

IMG = 466   # the Round's diameter: edge to edge needs no more
# What a picture is made for each gadget: "full" fills the screen (cover: the
# overflow is cropped), "card" shows whole under a header (contain).
# "card": the room a picture gets under a title (about 345 x 250 on the Round,
# 125 x 160 on the Stick): more pixels than that only cost the gadget memory.
PROFILES = {
    "round": {"full": (IMG, IMG), "card": (360, 270)},
    "stick": {"full": (135, 240), "card": (135, 170)},
}
SOURCE_MAX = 20 * 1024 * 1024   # bytes of a picture to read
PIXELS_MAX = 40_000_000         # and its pixels, before shrinking


def pillow():
    try:
        from PIL import Image, ImageDraw, ImageOps
        return Image, ImageDraw, ImageOps
    except ImportError:
        return None


def save_jpeg(im, prefix, full, target="round"):
    """A picture as the gadget decodes it: a baseline RGB JPEG, cropped to the
    screen's shape when it fills it, else whole at most the profile's size; in
    a file of its own. Its VM path and size."""
    Image, _, ImageOps = pillow()
    w, h = PROFILES[target]["full" if full else "card"]
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")   # see-through parts on the screen's black
        black = Image.new("RGB", im.size)
        black.paste(im, mask=im.getchannel("A"))
        im = black
    im = im.convert("RGB")
    if full:
        im = ImageOps.fit(im, (w, h))
    else:
        im.thumbnail((w, h))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85, progressive=False)
    path = os.path.join(pages_folder(), "img", unique(prefix) + ".jpg")
    write_atomic(path, buf.getvalue())
    return vm_path(path), im.size


def read_picture(src):
    """A picture's bytes from a URL or a file, at most SOURCE_MAX."""
    if "://" in src:
        return get(src, timeout=30, limit=SOURCE_MAX)
    path = os.path.expanduser(src)
    if os.path.getsize(path) > SOURCE_MAX:
        raise ValueError(f"over {SOURCE_MAX // (1024 * 1024)} MB")
    with open(path, "rb") as f:
        return f.read()


def image_card(src, title, caption, target="round"):
    if not pillow():
        raise SystemExit("image needs Pillow: pip install pillow")
    Image = pillow()[0]
    Image.MAX_IMAGE_PIXELS = PIXELS_MAX
    full = not (title or caption)   # no header: it fills the screen
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)   # too many pixels: refuse
            im = Image.open(io.BytesIO(read_picture(src)))
            im.load()
        path, size = save_jpeg(im, "pic", full, target)
    except Exception as e:   # unreachable, missing, too big, or not a picture Pillow knows
        raise SystemExit(f"can't use the picture {src}: {e}")
    card = {"views": [{"kind": "image", "path": path}]}
    if title:
        card["title"] = title
    if caption:
        card["subtitle"] = caption
    return card, f"Picture {title or os.path.basename(src)} ({size[0]}x{size[1]}) on the screen."


def sunset_picture():
    """A made-up picture, drawn here: a sunset over hills."""
    Image, ImageDraw, _ = pillow()
    im = Image.new("RGB", (IMG, IMG))
    d = ImageDraw.Draw(im)
    for y in range(IMG):
        t = y / IMG
        d.line([(0, y), (IMG, y)], fill=(int(40 + 215 * t), int(30 + 110 * t), int(90 - 40 * t)))
    d.ellipse([168, 200, 298, 330], fill=(255, 214, 120))
    d.polygon([(0, 330), (120, 270), (240, 320), (360, 260), (466, 310), (466, 466), (0, 466)],
              fill=(40, 22, 48))
    d.polygon([(0, 390), (160, 340), (300, 380), (466, 350), (466, 466), (0, 466)], fill=(20, 12, 28))
    return im


# ---- Showcase (every kind of view, made-up data) ----

def showcase_cards(target="round"):
    today = dt.datetime.now()
    agenda = {"title": "Today", "subtitle": today.strftime("%A, %B %-d"), "views": [
        {"kind": "list", "label": "Agenda", "items": [
            {"text": "Standup", "value": "9:30", "detail": "Room 2B · 15 min"},
            {"text": "Design review", "value": "11:00", "detail": "Metaochi pages"},
            {"text": "Lunch with Sam", "value": "12:30", "detail": "Downtown café"},
            {"text": "1:1", "value": "15:00", "detail": "Video call"},
            {"text": "Gym", "value": "18:00", "detail": "Leg day"},
            {"text": "Call Alex", "value": "20:00", "detail": "Catch up"}]},
        {"kind": "list", "label": "To do", "items": [
            "Renew passport", "Book flights to Paris", "Water the plants",
            {"text": "Pay rent", "value": "due Fri", "color": "orange"}]}]}
    markets = {"title": "Markets", "subtitle": "Made-up prices", "views": [
        {"kind": "stats", "label": "Watchlist", "items": [
            {"label": "META", "value": "$627", "color": "green"},
            {"label": "AAPL", "value": "$231", "color": "red"},
            {"label": "NVDA", "value": "$142", "color": "green"},
            {"label": "BTC", "value": "$67.2K", "color": "green"},
            {"label": "S&P 500", "value": "5,808", "color": "red"},
            {"label": "EUR/USD", "value": "1.08"}]},
        {"kind": "list", "label": "Movers", "items": [
            {"text": "NVIDIA", "value": "+3.12%", "detail": "NVDA"},
            {"text": "Meta Platforms", "value": "+0.42%", "detail": "META"},
            {"text": "Apple", "value": "-0.85%", "detail": "AAPL"},
            {"text": "Tesla", "value": "-2.41%", "detail": "TSLA"}]}]}
    activity = {"title": "Activity", "views": [
        {"kind": "ring", "label": "Rings", "text": "70%", "detail": "Move goal", "rings": [
            {"value": 420, "max": 600, "label": "Move", "color": "pink"},
            {"value": 24, "max": 30, "label": "Exercise", "color": "green"},
            {"value": 9, "max": 12, "label": "Stand", "color": "teal"}]},
        {"kind": "ring", "label": "Steps", "value": 8240, "max": 10000, "text": "8,240",
         "detail": "of 10,000 steps"}]}
    words = {"title": "Words", "views": [
        {"kind": "text", "label": "Quote",
         "text": "“The best way to predict the future is to invent it.” — Alan Kay"},
        {"kind": "text", "label": "Historia",
         "text": "Valencia, en la costa mediterránea de España, mezcla lo antiguo y lo "
                 "moderno sin esfuerzo: el casco histórico con sus plazas y su catedral, "
                 "y a pocos minutos la Ciudad de las Artes y las Ciencias, blanca y "
                 "futurista junto al antiguo cauce del Turia, hoy un parque que cruza "
                 "toda la ciudad. Por la mañana se desayuna horchata con fartons, al "
                 "mediodía una paella en la Malvarrosa mirando al mar, y por la tarde se "
                 "pasea en bicicleta entre naranjos. Una ciudad para vivirla despacio."}]}
    cards = [agenda, markets, activity, words, demo_cards()[0][0]]
    if pillow():
        path, _ = save_jpeg(sunset_picture(), "showcase-sunset", True, target)
        cards.append({"views": [{"kind": "image", "label": "Sunset", "path": path}]})
    say = ("Showcase with made-up data: today's agenda and to-dos, a market watchlist and movers, "
           "activity rings and steps, a quote and a story in Spanish, a price chart"
           + (", and a sunset picture." if pillow() else "."))
    return cards, say


# ---- Videos (Pillow, and ffmpeg for clips) ----

# What a video is made for each gadget: "full" fills the screen when the card
# has no header (the Round's circle crops the corners), "card" sits under one.
# Frames at their exact size: the gadget never scales a frame, and the clip
# fits its memory ("budget" bytes: the Stick keeps clips in PSRAM; the Round,
# in flash) and arrives quickly ("rate": bytes per second of video, about
# ffmpeg -q:v 8 on real footage).
VIDEO_PROFILES = {
    "round": {"full": (320, 320), "card": (288, 216), "fps": 12, "budget": 3_500_000, "rate": 80_000},
    "stick": {"full": (136, 240), "card": (120, 90), "fps": 15, "budget": 900_000, "rate": 45_000},
}
# --size: fewer pixels decode and draw faster (smoother on a busy gadget);
# more look sharper. "medium" is the profile above.
VIDEO_SIZES = {
    "round": {"small": ((240, 240), (240, 180)), "large": ((400, 400), (320, 240))},
    "stick": {"small": ((120, 216), (96, 72)), "large": ((136, 240), (120, 90))},
}
VIDEO_SECONDS_MAX = 20
VIDEO_SOURCE_MAX = 60 * 1024 * 1024   # bytes of a clip to read
VIDEO_QUALITIES = (75, 68, 60, 52, 45, 38, 32)


def fit_frame(im, size):
    """A frame filling size, cropped (cover) and RGB, see-through parts black."""
    _, _, ImageOps = pillow()
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        black = pillow()[0].new("RGB", im.size)
        black.paste(im, mask=im.getchannel("A"))
        im = black
    return ImageOps.fit(im.convert("RGB"), size)


def frames_from_clip(src, size, fps, seconds):
    """A video file or URL's frames at fps, cropped to size, through ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("a video file needs ffmpeg on this VM")
    Image = pillow()[0]
    with tempfile.TemporaryDirectory() as tmp:
        path = src
        if "://" in src:
            path = os.path.join(tmp, "clip")
            with open(path, "wb") as f:
                f.write(get(src, timeout=60, limit=VIDEO_SOURCE_MAX))
        w, h = size
        vf = (f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={w}:{h}")
        out = os.path.join(tmp, "%05d.bmp")
        proc = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-t", str(seconds), "-an",
                               "-vf", vf, out], capture_output=True, text=True, timeout=300)
        names = sorted(glob.glob(os.path.join(tmp, "*.bmp")))
        if proc.returncode or not names:
            raise SystemExit(f"can't use the video {src}: {proc.stderr.strip()[-300:] or 'no frames'}")
        frames = []
        for n in names:
            with Image.open(n) as im:
                frames.append(im.convert("RGB"))
        return frames


def frames_from_gif(src, size, fps, seconds):
    """An animated GIF's frames, by Pillow alone (no ffmpeg), resampled to fps."""
    from PIL import Image, ImageSequence
    data = read_picture(src)
    frames = []
    with Image.open(io.BytesIO(data)) as im:
        shown = []
        for f in ImageSequence.Iterator(im):
            shown.append((fit_frame(f.copy(), size), max(20, f.info.get("duration", 100)) / 1000))
        total = sum(d for _, d in shown) or 1
        n = int(min(seconds, total) * fps)
        for i in range(max(1, n)):
            t = i / fps
            acc = 0.0
            for fr, d in shown:
                acc += d
                if t < acc:
                    frames.append(fr)
                    break
    return frames


def frames_from_dir(folder, size):
    Image = pillow()[0]
    names = sorted(n for n in os.listdir(folder)
                   if n.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".webp")))
    if not names:
        raise SystemExit(f"no frames (PNG or JPEG) in {folder}")
    frames = []
    for n in names:
        with Image.open(os.path.join(folder, n)) as im:
            frames.append(fit_frame(im, size))
    return frames


def demo_frames(size, fps, seconds):
    """A made-up animation, to try a gadget's video without making one: the
    sun coming up over the sea."""
    Image, ImageDraw, _ = pillow()
    w, h = size
    frames = []
    n = int(seconds * fps)
    for i in range(n):
        t = i / max(1, n - 1)
        im = Image.new("RGB", size)
        d = ImageDraw.Draw(im)
        for y in range(h):   # the sky, warming up
            k = y / h
            d.line([(0, y), (w, y)], fill=(int(30 + 200 * t * (1 - k) + 25 * k),
                                           int(20 + 90 * t * (1 - k)), int(70 + 60 * (1 - t) * k)))
        sea = int(h * 0.62)
        r = w // 7
        cx, cy = w // 2, int(sea + r - t * (sea * 0.55 + r))
        for g in range(4, 0, -1):   # the sun's glow, then the sun
            d.ellipse([cx - r - 6 * g, cy - r - 6 * g, cx + r + 6 * g, cy + r + 6 * g],
                      fill=(150 + 25 * (4 - g), 80 + 15 * (4 - g), 60))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 214, 120))
        d.rectangle([0, sea, w, h], fill=(10, 40, 70))
        for k in range(12):   # waves, moving
            y = sea + 6 + k * (h - sea) // 12
            ph = i * 0.35 + k
            pts = [(x, y + 2 * math.sin(x / 9 + ph)) for x in range(0, w + 8, 8)]
            d.line(pts, fill=(60 + 8 * k, 120 + 6 * k, 170), width=1)
        frames.append(im)
    return frames


SOUND_RATE = 16000                 # the gadgets' speaker rate: no resampling there
SOUND_RMS = 4000                   # about -18 dBFS: as loud as the agent's voice, roughly
IMA_STEPS = (7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73,
             80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494,
             544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499,
             2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487,
             12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767)
IMA_INDEX = (-1, -1, -1, -1, 2, 4, 6, 8)


def sound_of(src, seconds):
    """A clip's (or any audio file's) sound: 16 kHz mono 16-bit samples, exactly
    seconds long (silence where it has none), through ffmpeg."""
    want = int(round(seconds * SOUND_RATE))
    out = b""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        with tempfile.TemporaryDirectory() as tmp:
            path = src
            if "://" in src:
                path = os.path.join(tmp, "clip")
                with open(path, "wb") as f:
                    f.write(get(src, timeout=60, limit=VIDEO_SOURCE_MAX))
            proc = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-t", str(seconds), "-vn",
                                   "-af", "highpass=f=200,highpass=f=200,lowpass=f=6000,lowpass=f=6000", "-ac", "1",
                                   "-ar", str(SOUND_RATE), "-f", "s16le", "-"], capture_output=True, timeout=300)
            out = proc.stdout if proc.returncode == 0 else b""
    samples = array.array("h")
    samples.frombytes(out[: len(out) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    del samples[want:]
    samples.extend([0] * (want - len(samples)))
    return samples


def louder(samples):
    """Evened out: about SOUND_RMS loud, peaks under full scale, at most 4x."""
    if not samples:
        return samples
    peak = max(max(samples), -min(samples))
    rms = math.sqrt(sum(x * x for x in samples[::4]) / max(1, len(samples[::4])))
    if peak < 64 or rms < 8:
        return array.array("h")   # silence: no sound at all
    gain = min(SOUND_RMS / rms, 29000 / peak, 4.0)
    return array.array("h", (max(-32768, min(32767, int(x * gain))) for x in samples))


def ima_adpcm(samples):
    """IMA ADPCM exactly as the gadget decodes it (muse_adpcm.c): from a zeroed
    state, 4 bits a sample, the first of each pair in the low nibble."""
    pred, index = 0, 0
    out = bytearray((len(samples) + 1) // 2)
    for i, x in enumerate(samples):
        st = IMA_STEPS[index]
        diff = x - pred
        code = 0
        if diff < 0:
            code, diff = 8, -diff
        if diff >= st:
            code |= 4
            diff -= st
        if diff >= st >> 1:
            code |= 2
            diff -= st >> 1
        if diff >= st >> 2:
            code |= 1
        d = st >> 3   # the decoder's step, so both stay in step
        if code & 4:
            d += st
        if code & 2:
            d += st >> 1
        if code & 1:
            d += st >> 2
        pred = max(-32768, min(32767, pred - d if code & 8 else pred + d))
        index = max(0, min(88, index + IMA_INDEX[code & 7]))
        out[i >> 1] |= code << 4 if i & 1 else code
    return bytes(out)


def encode_frames(frames, budget):
    """Each frame a baseline 4:2:0 JPEG, at the best quality whose clip fits
    budget bytes; when even the lowest doesn't, fewer frames a second (5/6,
    2/3, 1/2, 1/3 of them). The frames kept, and the fraction."""
    for keep in (1, 5 / 6, 2 / 3, 1 / 2, 1 / 3):
        picked = [frames[round(i / keep)] for i in range(int(len(frames) * keep))]
        for q in VIDEO_QUALITIES:
            jpegs = []
            for im in picked:
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=q, subsampling=2, optimize=True, progressive=False)
                jpegs.append(buf.getvalue())
            if len(jpegs) >= 1 and 32 + 8 * len(jpegs) + sum(map(len, jpegs)) <= budget:
                return jpegs, keep, q
    raise SystemExit("the video is too big for this gadget even at its lowest quality: make it shorter")


def write_mjv(jpegs, size, fps, loop, sound=b""):
    """The file the gadget plays (muse_video.h): a header, the frames' offsets
    and sizes, the sound (MJV2; MJV1 when silent), then the frames."""
    head_len = 48 if sound else 32
    index_end = head_len + 8 * len(jpegs)
    data_off = index_end + len(sound)
    index, pos = [], data_off
    for j in jpegs:
        index.append(struct.pack("<II", pos, len(j)))
        pos += len(j)
    if sound:
        head = struct.pack("<4sHHHHIIIIIIHH8x", b"MJV2", size[0], size[1], round(fps * 100), len(jpegs),
                           1 if loop else 0, head_len, data_off, pos, index_end, len(sound), SOUND_RATE, 1)
    else:
        head = struct.pack("<4sHHHHIIIII", b"MJV1", size[0], size[1], round(fps * 100), len(jpegs),
                           1 if loop else 0, 32, data_off, pos, 0)
    return head + b"".join(index) + sound + b"".join(jpegs)


def video_card(inputs, frames_dir, demo, title, caption, fps, seconds, loop, target="round", quality="medium",
               mute=False, audio=None):
    if not pillow():
        raise SystemExit("video needs Pillow: pip install pillow")
    prof = VIDEO_PROFILES[target]
    full = not (title or caption)
    size = prof["full" if full else "card"]
    if quality in VIDEO_SIZES[target]:
        size = VIDEO_SIZES[target][quality][0 if full else 1]
    fps = max(1, min(30, fps or prof["fps"]))
    seconds = max(1, min(VIDEO_SECONDS_MAX, seconds or VIDEO_SECONDS_MAX))
    sound = array.array("h")
    if demo:
        frames = demo_frames(size, fps, min(seconds, 8))
    elif frames_dir:
        frames = frames_from_dir(frames_dir, size)[: int(seconds * fps)]
    else:
        frames = []
        for src in inputs:   # one after another: a long video in parts, each with its sound
            left = seconds - len(frames) / fps
            if left <= 0:
                break
            gif = src.lower().split("?")[0].endswith(".gif")
            part = (frames_from_gif if gif else frames_from_clip)(src, size, fps, left)
            frames += part
            if not mute and not audio and part:
                sound.extend(sound_of(src, len(part) / fps) if not gif else [0] * round(len(part) / fps * SOUND_RATE))
    if not frames:
        raise SystemExit("no frames to make a video of")
    if audio and not mute:   # a soundtrack for frames drawn here, or in place of the clip's own
        sound = sound_of(audio, len(frames) / fps)
    sound = louder(sound) if not mute else array.array("h")
    adpcm = ima_adpcm(sound) if sound else b""
    budget = min(prof["budget"], int(prof["rate"] * len(frames) / fps) + 65536)
    jpegs, keep, q = encode_frames(frames, max(budget - len(adpcm), 65536))
    fps = round(fps * keep, 2)
    path = os.path.join(pages_folder(), "vid", unique("clip") + ".mjv")
    write_atomic(path, write_mjv(jpegs, size, fps, loop, adpcm))
    card = {"views": [{"kind": "video", "path": vm_path(path)}]}
    if title:
        card["title"] = title
    if caption:
        card["subtitle"] = caption
    kb = os.path.getsize(path) // 1024
    secs = len(jpegs) / fps
    say = (f"Video{' ' + title if title else ''} on the screen: {secs:.1f} s, {len(jpegs)} frames at {fps:g} fps, "
           f"{size[0]}x{size[1]}, {kb} KB (JPEG quality {q}){', looping' if loop else ''}. "
           + ("It plays with its sound, once your reply is over." if adpcm
              else "It plays silently (muted)." if mute else "It plays silently (it has no sound)."))
    return card, say


# ---- Family messages (see family_messages.py for the store) ----
# A message page is a text card, shown 60 s so the recipient can read it.
# The Round rejects sound videos, so a Round message is shown, not played;
# the Stick message is shown and the assistant's spoken reply in the same
# turn is what the recipient hears. Never claim a message was played from this page
# alone: delivery is confirmed only by screen.show_file ok:true.
#
# Contacts come from contacts.py (METAOCHI_CONTACTS, contacts.json, or the
# built-in Alice/Bob example) — no names are hardcoded here.


def family_name(name):
    contacts = load_contacts()
    titled = aliases_map(contacts).get((name or "").strip().lower())
    if titled is None:
        titled = (name or "").strip().title()
        if titled not in contacts:
            known = ", ".join(sorted(contacts))
            raise SystemExit(f"unknown family member {name!r}: known contacts are {known}")
    return titled


def family_greeting(sender, recipient, text):
    names = "|".join(re.escape(n) for n in greeting_names(load_contacts()))
    body = re.sub(r"\s+", " ", (text or "").strip())
    if not body:
        raise SystemExit("a message needs some text")
    body = re.sub(rf"^(hey|hi|hola)\s+({names})\b[,\s]*"
                  rf"(this is|soy|es)\s+({names})\b[,\s]*",
                  "", body, flags=re.IGNORECASE).strip()
    body = re.sub(rf"^(hey|hi|hola)\s+({names})\b[,\s]*",
                  "", body, flags=re.IGNORECASE).strip()
    if not body:
        raise SystemExit("a message needs some text after its greeting")
    return f"Hey {recipient}, this is {sender}, {body}"


def message_card(sender, recipient, text):
    display = family_greeting(sender, recipient, text)
    card = {"title": f"Message from {sender}", "subtitle": f"For {recipient}",
            "views": [{"kind": "text", "label": "Voice message", "text": display}]}
    say = f"Message from {sender} for {recipient}: {display}"
    return card, say, display


# ---- Main ----

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("weather")
    w.add_argument("--place", default=os.environ.get("METAOCHI_DEFAULT_PLACE", "Paris"))
    w.add_argument("--units", choices=["f", "c"], default="f")
    s = sub.add_parser("stock")
    s.add_argument("symbol")
    d = sub.add_parser("dashboard")
    d.add_argument("--stock", action="append", default=[])
    d.add_argument("--place", action="append", default=[])
    d.add_argument("--units", choices=["f", "c"], default="f")
    sub.add_parser("demo")
    sub.add_parser("showcase")
    fm = sub.add_parser("message")
    fm.add_argument("--from", dest="sender", required=True, help="a contact from contacts.py")
    fm.add_argument("--to", dest="recipient", required=True, help="a contact from contacts.py")
    fm.add_argument("--text", required=True, help="the message body; the greeting is added once")
    fm.add_argument("--seconds", type=int, default=60, help="how long the page stays up (5-600)")
    im = sub.add_parser("image")
    im.add_argument("src", help="a picture's URL or file")
    im.add_argument("--title", default="")
    im.add_argument("--caption", default="")
    v = sub.add_parser("video")
    src = v.add_mutually_exclusive_group(required=True)
    src.add_argument("--input", action="append", help="a video (mp4, webm, mov, gif) file or URL; again for more")
    src.add_argument("--frames", help="a folder of frames (PNG/JPEG) in name order")
    src.add_argument("--demo", action="store_true", help="a made-up animation")
    v.add_argument("--title", default="")
    v.add_argument("--caption", default="")
    v.add_argument("--fps", type=float, default=0, help="frames a second (default: the gadget's)")
    v.add_argument("--seconds", type=float, default=0, help=f"at most this long (and {VIDEO_SECONDS_MAX})")
    v.add_argument("--loop", action="store_true", help="play it over and over (default: once, or loop as --default)")
    v.add_argument("--mute", action="store_true", help="no sound")
    v.add_argument("--audio", help="a soundtrack (an audio or video file or URL), for frames or a demo")
    v.add_argument("--size", choices=["small", "medium", "large"], default="medium",
                   help="smaller plays smoother, larger looks sharper (Round: 240, 320 or 400 px)")
    for p in (w, s, d, fm, im, v, sub.choices["demo"], sub.choices["showcase"]):
        p.add_argument("--default", action="store_true", help="make it the gadget's default page")
        p.add_argument("--for", dest="target", choices=sorted(PROFILES), default="round",
                       help="the gadget it's for: sizes pictures, names the default page")
    args = ap.parse_args()

    if args.cmd == "weather":
        card, say = weather_card(args.place, args.units)
        cards, name = [card], f"weather-{args.place}"
    elif args.cmd == "stock":
        card, say = stock_card(args.symbol)
        cards, name = [card], f"stock-{args.symbol.upper()}"
    elif args.cmd == "dashboard":
        jobs = [lambda s=sym: stock_card(s) for sym in args.stock] + \
               [lambda p=place: weather_card(p, args.units) for place in args.place]
        done = parallel(lambda job: job(), jobs)
        cards, says = [c for c, _ in done], [t for _, t in done]
        if not cards:
            raise SystemExit("dashboard needs --stock and/or --place")
        say, name = " ".join(says), "dashboard"
    elif args.cmd == "message":
        sender, recipient = family_name(args.sender), family_name(args.recipient)
        if sender == recipient:
            raise SystemExit("sender and recipient must be different people")
        card, say, display = message_card(sender, recipient, args.text)
        cards, name = [card], "message"
        seconds = max(5, min(600, args.seconds))
    elif args.cmd == "image":
        card, say = image_card(args.src, args.title, args.caption, args.target)
        cards, name = [card], "image"
    elif args.cmd == "video":
        card, say = video_card(args.input or [], args.frames, args.demo, args.title, args.caption,
                               args.fps, args.seconds, args.loop or args.default, args.target, args.size,
                               args.mute, args.audio)
        cards, name = [card], "video"
    elif args.cmd == "showcase":
        cards, say = showcase_cards(args.target)
        name = "showcase"
    else:
        cards, say = demo_cards()
        name = "demo"
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
    page = {"cards": cards[:6]}
    if args.cmd == "message":
        page["seconds"] = seconds
        page["message_text"] = display
    page_file = save(safe, page, args.default, args.target)
    out = {"page_file": page_file, "for": args.target, "default": args.default, "say": say}
    if args.cmd == "message":
        out["message_text"] = display
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
