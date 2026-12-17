---
name: metaochi
description: Drive the user's Metaochi gadgets, "Metaochi Round" (466 px round touch screen) and "Metaochi Stick" (135 x 240 screen, buttons). Both show pages you or the Metaochi app on your computer build: values, charts, lists, text, tiles, progress rings, pictures and short videos, such as the weather, a stock, an agenda, a photo or a clip you generate. Both can list nearby Wi-Fi and save networks by voice.
---

# Metaochi

The user has two Muse gadgets they call Metaochi. Both draw *pages*: cards with a header (a
title, a big value, a green or red change, a subtitle) and views the user moves through: line
or bar charts, lists, text, tiles, progress rings and pictures.

| Gadget | Home Link id | Paired as | Screen | Moving through a page | `--for` |
|---|---|---|---|---|---|
| Metaochi Round | **`YOUR_ROUND_DEVICE_ID`** | MuseGadget-XXXXXX | 466 px round, touch | swipe; a finger on a chart reads it; long press puts it away | `round` |
| Metaochi Stick | **`YOUR_STICK_DEVICE_ID`** | MuseGadget-YYYYYY | 135 x 240, no touch | side button steps through views, pages, cards; held, puts it away | `stick` |

Commands on both: `screen.show_file`, `screen.show`, `screen.set_default`, `screen.clear`,
`wifi.list`, `wifi.add`, `wifi.forget`.

The gadget only draws. The app, `metaochi/app.py` in this repo, fetches the data and builds the page. Think of the gadget as a browser and the app as the website.

## Demo mode — do it, don't ask

When demoing the system, the rule is: **be precise, ask no questions, just do what the user asks as instructed.** This overrides the usual clarify-first habits for the demo flows below. It does not override safety, and it does not authorize sending money or contacting anyone outside the demo.

- **No clarifying questions, no options widgets, no "what do you mean?"** Act on the best reading, and state that reading in one line *while doing it* ("Showing Microsoft on the Round…"), so the user can correct you by speaking. A wrong-but-correctable action beats a question every time in a demo.
- **"Show me X" is always a gadget push, never a chat-only answer.** From any origin (phone, Round, Stick): build the page, call `screen.show_file` on the origin gadget — the last-used gadget is only a fallback when it came from the phone with no gadget named — check `ok:true`, then give the short spoken/text answer from the printed `say` facts. A link or a price in chat alone is a failed demo step. The last-used gadget is only a fallback when the request came from the phone with no gadget named.
- **Parallel, per-device handling:** the Stick and the Round are separate sessions, not one queue through a single last-used gadget. The rule is simple: an order from the Round plays on the Round, an order from the Stick plays on the Stick. Each request carries its own origin — never carry the previous request's origin forward to the next one. An order from one gadget was once played on the other because the origin was carried over; both were fixed by replaying on the correct origin device. Play on the other device only when the order explicitly says so ("play in Round" from the Stick, or vice versa). The last-used fallback must never override a known origin, and it must never be carried from one request to the next.
- **Source tag:** from now on every voice note from the user's gadgets starts with a source tag — `[Source: Rounded, YOUR_ROUND_DEVICE_ID]` means the Round (`--for round`), `[Source: StickS3, YOUR_STICK_DEVICE_ID]` means the Stick (`--for stick`) — and the recording's file name says the same. Read the tag FIRST: it wins over the last-used gadget. Only a note with no tag came from the user's phone, and only then does the last-used fallback apply. This fixes the detection gap: main-chat voice notes carried no origin marker and the fallback kept guessing wrong.
- **Q&A (text + audio):** answer in short text in chat. In a gadget voice session the reply is spoken by the gadget, which is the audio. From the phone, the text reply is the answer; do not also generate a voice-note file unless the user asks for one — the demo's audio is the gadget speaking, not a chat attachment.
- **Stocks (META, MSFT, NVDA, any ticker):** run `python3 metaochi/app.py stock SYMBOL --for G` live at demo time (prices move; a pre-built page is stale within hours), push it, verify `ok:true`, then say the price and change from `say`. If the ticker is garbled in transcription ("amelaxión" = "la acción"), use the best reading and say the ticker you used.
- **Family message, Alice → Bob (demo):** direct-send path, no prompt-first wait. Store it (`family_messages.py leave --from Alice --to Bob --text "…"`, with `--audio` when there is a voice note — the original recording, never a TTS re-reading), build the message page (`app.py message --from Alice --to Bob --text "…" --for stick`), push it to the Stick, and mark delivered only after `screen.show_file` returns `ok:true`. Sender hears exactly "Message received!" and the recipient announcement is exactly "You have a message." + play. The prompt-first rule in the Family section below is for live, non-demo sessions; in a demo the user is ordering the send, so waiting for Bob to say yes stalls the demo.
- **Pages in `pages/tmp/` are cleaned after about a day — never rely on a page file built yesterday.** Rebuild stock/video/message pages live at demo time; the build is one command and takes seconds for stocks, ~a minute for video.
- **If a gadget is offline, say so plainly at once** ("the Stick is offline, so nothing can go on screen until it's back on Wi-Fi") instead of falling back to a chat link and pretending the demo step worked. A failed push is a failed step, not a chat answer.

## Which gadget

**Always use the gadget the request came from.** Each voice note says which one sent it
("Enviado desde Metaochi Round …" or "… Metaochi Stick …"). Use that gadget's Home Link id
for every `screen.*` call, and its `--for` value for every app command. If the user asks
from the phone and doesn't say which gadget, use the one they used last — do not ask.

The Home Link doc lists only the Link's own commands (`device.health`, `device.ota`,
`device.discover`): describe the device itself to see all of them. Call them on that device
directly; don't search for a gadget by name first.

**Never ask which gadget for general content.** A question is rendered on the device it
came from — that is the rule, and asking breaks it. If a request came from the phone and
names no gadget, use the gadget they used last, still without asking. The only
cross-device exception is family messages, which are a store-and-forward system: they are
stored, then delivered to the other person's gadget.

**Parallel sessions:** the Stick and the Round are handled independently and in parallel.
The rule is simple: an order from the Round plays on the Round, an order from the Stick
plays on the Stick. Never serialize them through one shared last-used gadget, never carry
one request's origin forward to the next request, and never let a recent push to one
gadget redirect an answer that belongs to the other. Play on the other device only when
the order explicitly says so. The last-used fallback applies only when the
origin is genuinely unknown (phone, no gadget named).

**Source tag:** from now on every voice note from the user's
gadgets starts with a source tag — `[Source: Rounded, YOUR_ROUND_DEVICE_ID]` means the Round
(`--for round`), `[Source: StickS3, YOUR_STICK_DEVICE_ID]` means the Stick (`--for stick`) —
and the recording's file name says the same. Read the tag FIRST: it wins over the
last-used gadget. Only a note with no tag came from the user's phone, and only then does the
last-used fallback apply.

## Setup (once)

Clone this repo; the app is at `metaochi/app.py` (Python 3, standard library
only). Check it runs: `python3 metaochi/app.py demo` prints JSON with `page_file`.
For pictures, also `pip install pillow` (only `app.py image` and the showcase's picture need it).
Videos need Pillow and `ffmpeg`.

## Do not mix content across gadgets — general only

General content (stocks, weather, dashboards, videos, etc.) that comes
from the Stick is presented on the Stick only, and content that comes
from the Round is presented on the Round only. Do not duplicate or mix
it across the two gadgets. Family messages are the exception: they still go
cross to the other person's gadget
(Alice/Round → Bob/Stick, Bob/Stick → Alice/Round).

## Empty arrivals are not requests — all gadget interaction

A little message with no voice and no content, from any gadget, is just
a gadget-attachment / availability notification. Do not process it as a
request in general: do not run app commands, do not build a page, do not
store a family message, do not prompt anyone about it, do not guess what
was meant, and do not waste a turn trying to transcribe or interpret
noise. In particular, a quick voice note without content from a gadget
is NOT a failed voice note: do NOT reply asking the user to resend it
longer, and do NOT send the user a note about it at all. It means
"this gadget is active" — treat it as the availability trigger itself,
e.g. the trigger to send a pending test/message to that gadget, and
otherwise stay silent about it. Clarification: a note
with no duration is read as "device is connected" — no feedback, no
action, no note; just treat that device as active. (Audio note, not video note.) This applies to ALL gadget interaction,
not only to family messages, so false positives do not waste
processing. This rule overrides any general "short note, ask to resend"
handling for gadget-origin notes.

## Be quick when they ask by voice

The gadget waits about two minutes for your answer and then gives up: they hear nothing and
see no page. So:

- Run the one app command right away. Don't explore, list files or re-read this skill first.
- Call `screen.show_file` on that gadget as soon as it prints, then answer.
- Send a single reply message, two short sentences, from the `say` facts. Don't send an
  "on it" message first: the gadget speaks the first message and ends the turn.

## When the user asks to see something

For example "show me the weather", "show me the Meta stock", or "put META and the weather
on my screen". With `G` the gadget's `--for` value (`round` or `stick`):

1. Run the app, adding `--for G`:
   - Weather: `python3 metaochi/app.py weather --place "Paris" --for G` (the default place
     comes from METAOCHI_DEFAULT_PLACE; °F by default, `--units c` for Celsius).
   - A stock: `python3 metaochi/app.py stock META --for G`.
   - Several: `python3 metaochi/app.py dashboard --stock META --place "Paris" --for G`.
   - A picture (a URL or a file): `python3 metaochi/app.py image URL --title "..." --for G`.
     Without `--title` or `--caption` it fills the screen, cut to the gadget's shape.
   - Every kind of view, made-up data: `python3 metaochi/app.py showcase --for G`.
   - Anything else: build the page yourself (below).
2. Call `screen.show_file` **on that gadget** (`YOUR_ROUND_DEVICE_ID` for the Round,
   `YOUR_STICK_DEVICE_ID` for the Stick) with the printed `page_file`, before you start your
   spoken reply.
3. Check its answer before you say anything about the screen. It looks like
   `{"ok": true, "cards": 2, "bytes": 4333, "images": 1, "images_failed": 0, "notes": "..."}`.
   - `ok` false: nothing went up; its message says why. Say so, fix it (or skip the page), and
     don't describe a page that isn't there.
   - `images_failed` above 0: that many pictures couldn't be shown and that view says "Image
     unavailable" (`notes` says why, e.g. not a baseline JPEG, no such file). Don't say the
     picture is on screen; mention it, and fix it (run `app.py image` on the source) if you can.
     "memory is low (N KB free)" means the gadget is short of memory right now: a smaller file
     won't help, fewer pictures on the page will. Tell the user, with the message.
   - Other `notes`: what the gadget changed to fit (long text paged, points thinned). Fine.
4. In the reply, describe what is on the screen from the printed `say` facts: the value, whether
   the curve goes up or down, the high and low and when, and the trend over the week. Keep it
   short, and in the language the user speaks.

The page stays up while you speak and about 10 seconds after. Then the gadget goes back to its
default page, or to Muse. **Don't** make a page the default unless the user asks.

## When the user asks for a video

For example "hazme un video de 15 segundos de un perro surfeando". The VM makes the video; the
gadget only plays the file. With `G` the gadget's `--for` value:

1. Make the clip with your `media.generate_video` tool (text to video, up to 10 s a clip):
   - For the Round, ask for 1280x720 with the subject in the middle: it shows the centre square.
   - For the Stick, ask for 720x1280 (portrait).
   - For 15 to 20 s, make a second clip that carries on from the first (same subject, style and
     place) and give both to the app, which plays them one after the other. Keep to one 10 s
     clip unless they ask for longer: each clip takes half a minute or more to make.
2. `python3 metaochi/app.py video --input CLIP.mp4 [--input CLIP2.mp4] --for G`
   - It cuts and sizes the frames for that gadget (Round 320 x 320, Stick 136 x 240; with
     `--title "..."`, a smaller video under the title), fits the gadget's memory, and prints
     `page_file` and `say`. `--loop` plays it over and over (a default page loops anyway).
   - `--size small` (Round 240 px) plays smoother if the user says it stutters; `--size large`
     (Round 400 px) looks sharper.
   - **Sound:** the clip's own sound goes with it (the app evens out its loudness, then band-limits it to 200–6000 Hz — two-stage highpass/lowpass in `sound_of()` — before the 16 kHz mono IMA ADPCM encode, so the tiny speaker gets only what it can reproduce). `--mute`
     leaves it out, when the user asks for no sound. `say` tells you whether it has sound.
3. Call `screen.show_file` on that gadget with `page_file`, then reply in **one short
   sentence**: a video with sound starts as soon as your reply is over, so keep it brief and don't
   talk over it. Its answer looks like
   `{"ok": true, "videos": 1, "videos_failed": 0, "video_seconds": 15}`; `videos_failed` 1 means
   it can't play it and `notes` says why.
4. The gadget reads the clip while you talk and shows its first frame; with sound, it plays when
   you've finished speaking (silent ones start at once). The page stays until the video has
   played once. A talk press on the gadget stops it. If the speaker is off in the gadget's
   settings it plays silently.

If `media.generate_video` isn't there or says `policy_denied` (final: don't retry or reword),
offer a picture instead (`app.py image`), or draw an animation yourself: write frames with Pillow
(12 a second, any size; the app cuts them to the screen) into a folder, then
`app.py video --frames DIR --fps 12 --for G`, adding `--audio FILE` (any audio or video file or
URL) for a soundtrack. A video file or URL the user gives (mp4, webm, mov,
gif) works the same: `app.py video --input URL --for G`. `app.py video --demo --for G` plays a
made-up sunrise, to check the gadget.

One video a page, up to 20 s. Never use `display.draw_file` or `display.draw_url` for it.

## Family messages: Alice and Bob only

Alice is the Round (`YOUR_ROUND_DEVICE_ID`, `--for round`); Bob is the Stick
(`YOUR_STICK_DEVICE_ID`, `--for stick`). Each gadget has its own identity and
ownership: a message that arrives via the Round is Alice's, and a message
that arrives via the Stick is Bob's, whatever name is spoken inside it.
Do not reassign a message to the other person. This is still one
account and one context — Alice and Bob are just identities for
testing, not separate accounts or separate conversations. All messages
live in the same shared store and the same context. Only the contacts in
`contacts.json` exist — if someone names a person who is not configured,
say so plainly and do not invent a participant. Nicknames are configured per contact in `contacts.json` (see the `aliases` field).

As in the general "Empty arrivals are not requests" rule above, a little
message with no voice and no content is NOT a family message: it is just
a gadget-attachment / availability notification, not stored, queued, or
prompted about. Only a message with actual voice or content goes
through the steps below.

When one of them leaves a voice message for the other, do not deliver it
at once and do not claim it was heard. Store it first, then wait:

1. Store it: `python3 metaochi/family_messages.py leave --from SENDER --to RECIPIENT --text "the message"`.
   The stored text is always one greeting, never doubled:
   `Hey Bob, this is Alice, please do your homework` and
   `Hey Alice, this is Bob, I finished it` are the shapes. The store
   normalises `Bob` to Bob and strips a repeated greeting.
2. Check availability before delivering: `device.list` for the recipient's
   gadget, or the recipient speaking via that gadget. If it is offline,
   the message stays pending — offline is a queue, not a delivery and
   not a failure. Tell the sender it is waiting.
3. When the recipient is available, prompt first, do not auto-play:
   "You have a voice message from Alice. Play it?" Only on their yes,
   deliver it.
4. Deliver it with a message page, then confirm the receipt before
   marking it delivered:
   - Alice to Bob: `python3 metaochi/app.py message --from Alice --to Bob --text "..." --for stick`, then `screen.show_file` on `YOUR_STICK_DEVICE_ID`.
   - Bob to Alice: the same with `--from Bob --to Alice --for round`, then `screen.show_file` on `YOUR_ROUND_DEVICE_ID`.
   The page stays 60 seconds with the full greeting as text. **Family audio:** deliver the sender's ORIGINAL recording as the soundtrack, not a TTS re-reading — build a small sound video from it when one exists (small sound videos to the Round are allowed for family messages). Text on the page is the fallback when there is no recording. Only claim it was heard after `ok:true` or the recipient confirms hearing it.
5. Only after `screen.show_file` returns `ok: true` (gadget) or the
   recipient confirms hearing it, mark it delivered:
   `python3 metaochi/family_messages.py mark --id <id>`.
   `pending --to RECIPIENT` and `take --to RECIPIENT` only read the
   queue; `take` does not mark anything delivered.
6. At the start of a turn from Alice or Bob, check
   `pending --to <that person>` first. If there is one, say so and
   offer to play it before doing anything else with that turn.

Delivery announcement rule: when delivering a
family message, just say you have a message and play it — that is all.
No extra details, no receipts, no file information in the user-facing
reply. Verify internally, but keep the announcement to that alone.

Sender confirmation rule (family app only):
when a gadget leaves a family message, just confirm by saying
"message received!" — that is all. No extra details, no receipts,
no file information. This rule is scoped to the family app, not to
all gadget interaction.

Example flow: Alice says "Hey Bob, please do your homework" → store
`Hey Bob, this is Alice, please do your homework` → while the Stick is
offline it stays pending → when Bob is on the Stick, ask "You have a
voice message from Alice. Play it?" → on yes, push the Stick message
page, read it aloud, and only then mark it delivered.

## Default page

When the user says "make it default", "keep it on the screen" or similar:

- Run the app again with `--default` and the same arguments (`--for G` included), then
  `screen.show_file` on that gadget. The default shows whenever the gadget is idle, and comes
  back after a restart from the same file, `default-G-<name>.json`. Or, for the page that is
  up right now, call `screen.set_default` on that gadget.
- Pages shown in passing get files of their own (under `pages/tmp/`, kept a day), so they never
  change a default. To refresh the default, ask for it again with `--default` and the same
  arguments: that file is updated in place, then `screen.show_file` it.

"Clear the screen" or "show Muse": call `screen.clear` on that gadget. It removes its default
too.

## Refresh

Nothing refreshes by itself. When the user asks to refresh or update, run the app again with
the same arguments, then `screen.show_file` the new `page_file` on the same gadget.

## Building a page yourself

Anything the user wants to see that is numbers, short text or a picture can be a page: build
the JSON yourself from data you look up. Send it inline with `screen.show` (under 12 KB), or
write it to a new file of its own under `metaochi/pages/tmp/` (a name no other page
uses: add the time) and use `screen.show_file` (up to 96 KB). Write the file whole first
(to a temporary name, then rename it), so the gadget never reads half of it.

A page is `{"cards": [card, ...], "updated": "Oct 24, 4:05 PM", "default": false, "seconds": 30}`.
`seconds` (5 to 600) is how long a page stays after your reply; leave it out for 10 s. A card
has any of `title`, `value`, `change` (starting with `+` shows green, `-` red) and `subtitle`,
plus `views`, each one of:

| Kind | JSON | For |
|---|---|---|
| line, bar | `{"kind": "line", "label": "1W", "x": ["Mon", ...], "y": [598.2, ...], "y2": [...]}` | trends, prices, temperatures; `y2` is a second series (lows) |
| list | `{"kind": "list", "label": "Today", "items": [{"text": "Standup", "value": "9:30", "detail": "Room 2B", "color": "orange"}, ...]}` | agenda, to-dos, headlines, scores, top movers |
| text | `{"kind": "text", "label": "Summary", "text": "..."}` | a summary, a quote, a recipe step, a definition |
| stats | `{"kind": "stats", "items": [{"label": "AAPL", "value": "$231", "color": "red"}, ...]}` | up to 6 tiles: a watchlist, a box score, a day at a glance |
| ring | `{"kind": "ring", "value": 8240, "max": 10000, "text": "8,240", "detail": "steps"}` or `"rings": [{"value", "max", "label", "color"}]` | progress: goals, battery, budget (up to 3 rings) |
| image | `{"kind": "image", "path": "metaochi/pages/img/x.jpg"}` | a photo, a map, a chart you drew, a QR code |

Example:

```json
{"cards": [
  {"title": "Today", "subtitle": "Friday, October 24", "views": [
    {"kind": "list", "label": "Agenda", "items": [
      {"text": "Standup", "value": "9:30", "detail": "Room 2B"},
      {"text": "Lunch with Sam", "value": "12:30", "detail": "Downtown café"}]}]},
  {"title": "Warriors", "value": "112-104", "change": "+8", "subtitle": "Final · vs Lakers", "views": [
    {"kind": "stats", "items": [{"label": "Curry", "value": "34"}, {"label": "Green", "value": "11"}]},
    {"kind": "text", "label": "Recap", "text": "Curry hit seven threes as the Warriors..."}]},
  {"title": "Move goal", "views": [{"kind": "ring", "value": 420, "max": 600, "text": "70%", "detail": "420 of 600 kcal"}]}
]}
```

Good to know:

- The gadget fits everything to its screen and forgives a lot: type shrinks to fit, long text
  and long lists page, charts over 120 points are thinned (send 60), numbers may be strings
  ("$1,234.5", "−2.4%"), `null` is a gap in a chart, and a view it can't draw is left out.
  The answer's `notes` says what it changed; fix the page if a note matters. If nothing on a
  page can be drawn (a page of only pictures, none of which could be shown, included), `ok`
  is false and the message says why.
- Keep it glanceable: a title of a few words, a value of a few characters, 10 characters per
  chart label, list rows of a few words with the detail in `detail`. Up to 6 cards of 6 views.
  On the Stick, keep it shorter still: one to three cards, a value of 7 characters or so, and
  text views of a few sentences (longer text pages, one press per page).
- Colours: `green`, `red`, `blue`, `orange`, `yellow`, `purple`, `pink`, `teal`, `gray`,
  `white` or `#RRGGBB`. A card's `color` tints its chart and its first ring.
- A card with only one view may put the view's fields in the card itself instead of `views`.
- **Pictures** must be baseline RGB JPEG files on your computer (not URLs, not PNG, not progressive
  or CMYK JPEG). `app.py image URL-or-FILE --for G` converts anything to that, the right shape
  for the gadget (466 x 466 for the Round, 135 x 240 for the Stick), in a file of its own
  (needs Pillow; pictures up to 20 MB and 40 Mpx). A card with only an image and no title,
  value, change or subtitle fills the screen; with a title, the picture shows whole under it.
  Up to 6 pictures a page. To show something the gadget can't draw natively (a map, a
  diagram, a styled chart), draw it as a picture of that size with Pillow or matplotlib.
  Show pictures only in pages, never with `display.draw_file` or `display.draw_url`: that
  older full-screen path needs memory the gadgets don't have while voice is on, and fails
  with "failed to allocate". When memory is short, the gadget shows a big picture at half or
  a quarter size (a note says so) instead of refusing it.

## Wi-Fi in a new place

The gadgets only use 2.4 GHz networks and need some connection to reach you (a phone's
hotspot works). When the user wants a gadget on a new network:

1. Call `wifi.list` on that gadget and read the nearby names out.
2. Get the exact name and password. Spell both back, since passwords are case-sensitive, and
   get a yes.
3. Call `wifi.add` with `ssid` and `password`. The gadget keeps its current connection and joins
   the new network once that is the strongest saved one in range, for example when the user
   turns the hotspot off.

`wifi.forget` removes a saved network. Networks built into the firmware come back at the next
restart.
