# Metaochi

<p align="center">
  <img src="docs/images/gadgets.png" width="460" alt="The two Metaochi gadgets: a round touch-screen gadget and a small rectangular stick with a button">
</p>

Two Muse gadgets on your desk — a round touch screen and a pocket stick —
that show you the weather, your stocks, your agenda, photos and short videos,
and let two people exchange voice messages through them. Plus **Xiaochi**, a
pocket companion built on an M5Stack StickS3 that talks to Muse.

Built on [Meta's open-source Muse Gadget SDK](https://github.com/facebookincubator/muse-gadget-sdk)
(Apache 2.0). The gadgets draw *pages* — JSON cards with a title, a value,
charts, lists, text, tiles, progress rings and pictures — and the app in this
repo fetches the data and builds those pages. Think of the gadget as a browser
and the app as the website.

> **A personal project.** I built Metaochi on my own time, with my personal
> Muse account, on top of the public open-source Muse Gadget SDK. It is not
> an official Meta product, and it uses no Meta proprietary information:
> these are my own ideas, shared to spark ideas in the Muse Gadgets
> community.

## Screens on demand

Ask "show me the stock" or "what's the weather this week?" and the
assistant builds a page for that gadget's screen: charts, tiles, rings,
lists, text, pictures or a short video.

**On the Round** (swipe through views and cards; touch a chart to read a value):

<p align="center">
  <img src="docs/images/round-pages.png" width="900" alt="Metaochi Round pages: a price chart, a 24-hour forecast, market tiles, activity rings and a picture">
</p>

**On the Stick** (the side button steps through them):

<p align="center">
  <img src="docs/images/stick-pages.png" width="760" alt="Metaochi Stick pages: a price chart, a forecast, market tiles, activity rings, a quote and a picture">
</p>

<sub>Screens rendered by the gadget firmware's simulator from `app.py demo` and
`app.py showcase` (made-up data). Gadget photo from
[muse-gadget-sdk](https://github.com/facebookincubator/muse-gadget-sdk) (Apache License 2.0).</sub>

## What's in here

```
metaochi/                  The app side: builds gadget pages
  app.py                   Weather, stocks, dashboards, pictures, videos,
                           showcase/demo pages, family message pages
  family_messages.py       Store-and-forward voice-message queue between
                           two contacts (prompt first, deliver on yes,
                           original audio — never a TTS re-reading)
  contacts.py              Who the contacts are and which gadget each uses
                           (env var, contacts.json, or the Alice/Bob example)
  contacts.example.json    Copy to contacts.json and fill in your own people
  test_app.py              Tests for app.py (offline: demo, showcase, pictures)
  test_family_messages.py  Tests for the message store + message pages
  pages/                   Sample pages (demo, showcase, stocks, US population)
  docs/
    demo-runbook.md        How to run a live demo, and what went wrong before
    round-image-fault-report.md
                           Archived diagnostic: images failing on the Round
  family/
    messages.json.example  The message store's shape, with fictional messages
xiaochi/                   The StickS3 pocket companion
  Xiaochi-Spec-v2-StickS3-for-Claude.md
                           The companion spec: firmware, voice, IR remote,
                           field logger, Tamagotchi care loop
  XIAO-Pocket-Companion-Spec-for-Claude.md
                           The earlier (superseded) XIAO-board spec, kept
                           for reference
  Xiaochi-Connect-to-Muse-Quickstart.md
                           Flash the Muse Gadget SDK firmware and pair the stick
  Xiaochi-TTS-Hook-Job-for-Claude.md
                           Wire the TTS hook so replies speak through the
                           stick's speaker (captions work out of the box;
                           spoken audio needs this job)
  img/                     A workshop illustration
skill/
  SKILL.md                 The assistant skill: how to drive the gadgets,
                           demo mode, family-message rules, page format
```

## Quickstart

```bash
git clone https://github.com/gustacaste/metaochi.git
cd metaochi/metaochi
python3 app.py demo --for round        # made-up data, no internet needed
python3 app.py showcase --for round    # every kind of view, made-up data
```

Pictures need Pillow (`pip install pillow`); videos need Pillow and `ffmpeg`.
Weather uses Open-Meteo (no key); stocks use Yahoo Finance with a Stooq
fallback (no key).

```bash
python3 app.py weather --place Paris --for round
python3 app.py stock META --for round
python3 app.py dashboard --stock META --place Paris --for round
python3 app.py image photo.jpg --title "Sunset" --for round
python3 app.py video --input clip.mp4 --for stick   # up to 20 s a page
```

Each command prints JSON with `page_file` and `say` (facts for the spoken
reply). Show the page with the gadget's `screen.show_file` on that gadget,
and check it answers `ok:true` before describing what is on screen.

## Configure your gadgets and contacts

1. Pair your gadgets in the Muse app (Developer mode on) and find their
   Home Link ids (`device.list` / `device.discover`).
2. Copy `metaochi/contacts.example.json` to `metaochi/contacts.json` and
   fill in your own people and device ids — or set `METAOCHI_CONTACTS` to
   a JSON object of the same shape. The built-in example is Alice on the
   Round and Bob on the Stick, with placeholder device ids.
3. Optional: `METAOCHI_PAGES` (where pages are written, default `pages/`
   next to the app), `METAOCHI_DEFAULT_PLACE` (default weather city,
   default Paris), `FAMILY_MESSAGES_DIR` (message store location).

`contacts.json` is git-ignored. Never commit device ids, tokens, or
credentials — see `.gitignore`.

## Family messages

Two contacts, one gadget each, one shared message store. A message is
stored first, then delivered only when the recipient is available *and*
says yes — offline is a queue, not a failure. Delivery is confirmed only
by a receipt (`screen.show_file` returning `ok:true`), and only then is
the message marked delivered. When a voice recording exists, the original
audio is delivered as the soundtrack — never a synthetic re-reading.

```bash
python3 family_messages.py leave --from Alice --to Bob --text "please do your homework"
python3 family_messages.py pending --to Bob
python3 app.py message --from Alice --to Bob --text "please do your homework" --for stick
python3 family_messages.py mark --id <id>   # only after ok:true
```

A note with no voice and no content is not a message — it is just the
gadget saying "I am active". Do not store, queue, or prompt about it.

## Xiaochi — the StickS3 pocket companion

An M5Stack StickS3 (ESP32-S3, speaker, IR TX+RX) flashed with the Muse
Gadget SDK firmware (`muse-m5stack-sticks3` profile) becomes a physical
body for Muse: push-to-talk in, captions on screen. Spoken replies need
the TTS hook wired — see `xiaochi/Xiaochi-TTS-Hook-Job-for-Claude.md`.
The full companion spec (IR remote, field logger, Tamagotchi care loop)
is `xiaochi/Xiaochi-Spec-v2-StickS3-for-Claude.md`.

## Video and sound

Videos are at most 20 s per page. The app cuts frames to the gadget's
size and memory budget (Round 320×320, Stick 136×240), encodes them as
MJVs, and — for the Stick — the clip's own sound, evened out and
band-limited to 200–6000 Hz, as 16 kHz mono IMA ADPCM. Longer videos
split into 20 s chunks, pushed one at a time.

## Tests

```bash
cd metaochi
python3 -m unittest test_app test_family_messages
```

11 tests, offline (demo, showcase and local pictures need no network;
weather/stocks are not covered by the tests).

## License

Apache License 2.0 — see [LICENSE](LICENSE). Same license as the Muse
Gadget SDK this project builds on.

