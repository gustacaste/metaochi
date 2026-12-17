# Demo runbook — Metaochi demo

Demo rule: be precise, ask NO questions, just do what the user asks as instructed.
Demo flow: (1) Q&A in text + audio, (2) stock prices (META / MSFT / NVDA / others),
(3) family message Alice → Bob, (4) play a short video clip.

Configure your gadgets and contacts first — see the README and
`metaochi/contacts.example.json`. In this runbook `YOUR_ROUND_DEVICE_ID` is the
Round's Home Link id and `YOUR_STICK_DEVICE_ID` the Stick's; Alice is the Round's
contact, Bob the Stick's (the built-in example contacts).

## The rule for every step

- "Show me X" = build the page, `screen.show_file` on the origin gadget
  (or the last-used gadget when it came from the phone), verify `ok:true`,
  THEN give the short answer. A link or a price in chat alone is a failed
  demo step.
- No clarifying questions, no options widgets. Act on the best reading and
  state it in one line while doing it, so the user can correct by speaking.
- If a gadget is offline, say so plainly at once — do not fall back to a
  chat link and pretend the step worked.
- `pages/tmp/` is cleaned after about a day. Rebuild every page live at
  demo time. Never reuse yesterday's page file.

## 0. Before the demo — gadget check (do this first)

- `device.list` — both gadgets must be **online**:
  Round `YOUR_ROUND_DEVICE_ID`, Stick `YOUR_STICK_DEVICE_ID`.
- If only one is online, demo on that one and say so — do not push to
  the offline one.

## 1. Q&A — text + audio

- Short text answer in chat.
- In a gadget voice session the reply is spoken by the gadget — that is
  the audio. From the phone, the text reply is the answer; do not also
  generate a voice-note file unless the user asks for one.
- Keep answers short: one fact + one line of context. No hedging
  paragraphs.

## 2. Stocks — META / MSFT / NVDA / any ticker

Live at demo time (prices move; a pre-built page is stale within hours):

```
python3 metaochi/app.py stock META --for round   # or --for stick
screen.show_file on YOUR_ROUND_DEVICE_ID (Round) / YOUR_STICK_DEVICE_ID (Stick)
```

- Verify `ok:true`, then say the price + change from the printed `say`.
- Garbled ticker in transcription: use the best reading and say the ticker
  you used.

## 3. Family message — Alice → Bob (demo direct-send, no prompt-first)

```
python3 metaochi/family_messages.py leave --from Alice --to Bob --text "Hey Bob, this is Alice, <message>"
# with a voice note, add --audio <wav> — original recording, never TTS
python3 metaochi/app.py message --from Alice --to Bob --text "Hey Bob, this is Alice, <message>" --for stick
screen.show_file on YOUR_STICK_DEVICE_ID (Stick)
python3 metaochi/family_messages.py mark --id <id>   # only after ok:true
```

- Sender hears exactly: "Message received!"
- Recipient announcement is exactly: "You have a message." + play.
- The prompt-first rule in the skill is for live, non-demo sessions.
  In a demo the user is ordering the send, so waiting for Bob to say yes
  stalls the demo.
- Family audio rule: original recording as soundtrack (small sound video
  to the Round is allowed for family messages); text on the page is the
  fallback.

## 4. Video — play, don't link

```
# a clip of your own (or one you have the rights to), first 20 s only
# (gadget cap is 20 s per page; longer = split into 20 s chunks):
ffmpeg -i <clip>.mp4 -t 20 -c copy <clip>-20s.mp4
python3 metaochi/app.py video --input <clip>-20s.mp4 --for round   # or stick
screen.show_file on that gadget
```

- One short sentence in the reply; a video with sound plays after it.
- Stage your clips before the demo and rebuild the pages live at demo
  time: page JSONs in `pages/tmp/` expire after ~a day. Keep demo clips
  somewhere durable (for example a git-ignored `demo-sources/` folder).
- Size risks: Round MJVs (~1.5 MB for a 20 s clip) are roughly double the
  size of a short proven clip; Stick MJVs (~850 KB) sit near the ~900 KB
  Stick budget. If a push fails on memory, rebuild that page with
  `--size small` and retry.

## What went wrong lately (diagnosis — real failures, not theory)

1. **Phone vs gadget origin.** Notes that came from the phone, not a
   gadget session, were answered as chat Q&A (links, text, clarifying
   questions) instead of treating "Show me…" as a gadget push to the
   last-used gadget. The skill always said to push; the assistant drifted
   to chat-only answers. Fixed by the Demo mode section in the skill:
   "Show me" is always a push.
2. **Questions instead of action.** Asking for confirmation instead of
   acting on the best reading. In a demo, a best-reading action beats a
   question.
3. **Stale tmp pages.** Pages built yesterday are cleaned after ~a day.
   Reusing them fails silently. Rebuild live.
4. **Gadgets offline.** Both went offline mid-demo once. Any push after
   that could not have worked, whatever the assistant did. Check online
   status before the demo.
5. **Stale skill text.** The family section once said the Round rejects
   sound videos; corrected to the actual-audio rule. The gadget code
   itself has not changed since — the drift was in assistant behavior,
   not in the code.

## If something fails on stage

- Say the failure plainly in one sentence, with the cause
  ("the Stick is offline", "the clip is too big").
- Fall back one step, not to chat: stock → rebuild the page once;
  video → play an already-staged clip; family →
  show the stored message text on screen.
- Never claim a page or video is on screen without `ok:true`.
