# Connect Xiaochi (M5Stack StickS3) to Muse — Quickstart

Goal: flash Meta's Muse Gadget SDK onto the StickS3 and pair it, so the stick becomes a physical body for Muse (Muse): push-to-talk in, captions + avatar on screen, spoken replies through its speaker (with the TTS hook, step 6).

Two steps only *you* can do: getting your SDK token (your account) and tapping Pair in your Muse app. Everything else, a coding agent on your computer can drive — the SDK repo ships an `AGENTS.md` written for exactly that.

## You need

- The StickS3 + a **USB-C data cable** (not charge-only)
- Your computer (Mac/Windows/Linux) with git; the ESP-IDF toolchain gets installed during the build (the repo's README/AGENTS.md walk it through — first build is the slow one)
- Your phone with the Muse app, signed in as you
- ~30–60 min for the first build; flashing itself is a minute

## Steps

1. **Get your SDK token.** Go to **gadgets.muse.ai**, sign in, and generate a gadget SDK token. Review the Gadget SDK Terms while you're there (personal, non-commercial, as-is). Keep the token private — treat it like a password; don't paste it into chats or repos. (If you use the community `muse-gadget-forge` skill flow, it asks you to drop the token in a file named `.gadget-token` and moves it out without reading it.)
2. **Clone the SDK.** `git clone https://github.com/facebookincubator/muse-gadget-sdk` — then point your coding agent at `esp32/README.md` and `esp32/AGENTS.md`, or follow them yourself.
3. **Build with the StickS3 profile.** The repo already contains the board config: `esp32/devices/sdkconfig.muse-m5stack-sticks3`. Build the ESP32 gadget firmware with that profile and your SDK token in the build config (per the README — never commit it).
4. **Flash.** Plug the stick into the computer. If it won't flash, put it in download mode: **hold the side button until the internal green LED flashes**, then flash.
5. **Pair with Muse.** On your phone: Muse app → **Settings → Devices** → turn on **Developer mode** → look for the device prefixed **"MuseGadget"** → pair. The stick joins your Wi-Fi during this flow and opens its encrypted session to Muse.
6. **Give it a voice (TTS hook).** The stock gadget shows captions but spoken replies ride on the SDK's `start_tts` hook. Working pattern from the community: the firmware POSTs each reply's text to a tiny server you run on your computer (edge-tts based), which streams MP3 back; the stick plays it through the ES8311 + speaker path. Set the speaker volume ≤ 75 % while on battery.
7. **Say hello.** Push-to-talk on the stick, ask Muse something, confirm: captions on the 135×240 screen, voice from the stick's speaker, and the conversation visible in your Muse app like any other chat with Muse.

## Troubleshooting

- **Not seen in the app:** Developer mode off, token wrong/expired, or the stick isn't in its pairing window — reflash and retry pairing promptly after boot.
- **Flash fails ("no serial data"):** charge-only cable, or not in download mode — hold the side button for the green LED (step 4).
- **Pairs but silent:** that's the known state before step 6 — captions work, voice needs the TTS hook.
- **Reboots when it speaks on battery:** speaker volume — cap at 75 % (M5Stack's own guidance for this board).

## After you're connected

- The stick is now a Muse endpoint: same assistant, same memory as your chats.
- Next layer (the full Tamagotchi — care loop, Motion/Sound labs, IR remote, field logger) is Track B in `Xiaochi-Spec-v2-StickS3-for-Claude.md`, built on this same hardware.

*Prepared 2026-10-20. SDK repo + StickS3 profile verified in-tree the same day; pairing steps per the repo README and Meta's gadgets site.*
