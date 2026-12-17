# Job for Claude (on your computer): give Xiaochi a voice — wire the Muse Gadget TTS hook

## Situation
- Hardware: M5Stack StickS3 (SKU K150), already flashed with Meta's Muse Gadget SDK firmware using the repo's first-party profile `esp32/devices/sdkconfig.muse-m5stack-sticks3`, already paired with the Muse app (device shows as "MuseGadget…").
- Current state (verified by the owner): push-to-talk works, Muse's replies appear as **captions on the stick's screen, but there is NO spoken audio**. This is the known stock state: the SDK's `start_tts` hook is not wired to any speech output.

## Goal
When Muse replies to the paired StickS3, the reply text is spoken **through the stick's own speaker** (ES8311 codec + AW8737 amp), in sync with the captions.

## Known working pattern (from the SDK's own issue tracker, issue #14)
A contributor implemented local TTS for a gadget: the firmware's `start_tts` hook POSTs each reply's text to a small TTS server; the server synthesizes speech (edge-tts) and returns MP3; the gadget streams/plays it through its speaker path. Follow that pattern — read issue #14 and any linked branch/PR in `facebookincubator/muse-gadget-sdk` before writing code.

## Tasks
1. **Research first:** read the SDK repo's `esp32/README.md`, `esp32/AGENTS.md`, the gadget audio/TTS hook code, and issue #14 (+ linked implementations). Confirm how `start_tts` is invoked, what audio format the playback path expects, and how the hook is configured (URL/config) for the `muse-m5stack-sticks3` profile.
2. **Build the TTS server:** a tiny local server (Python + edge-tts is the proven combo) that accepts reply text and returns MP3 (or the format step 1 says the gadget wants). It must run on this computer, listen on the LAN, and log each request. Keep it dependency-light and startable with one command.
3. **Wire the firmware:** enable/implement the `start_tts` hook in the sticks3 build so reply text is POSTed to the server on this computer (LAN IP + port) and the returned audio plays on the stick's speaker. Rebuild with the same `sdkconfig.muse-m5stack-sticks3` profile and your existing SDK token config — **never commit the token, never print it**.
4. **Reflash** the stick over USB-C (download mode if needed: hold the side button until the green LED flashes). Re-pair only if the app asks.
5. **Respect the board:** cap speaker volume at **75 % while on battery** (M5Stack's guidance — higher can brown-out/reboot the stick). Do not break captions; voice is additive.

## Acceptance test (all must pass)
1. Owner holds the talk button on the stick and asks: "Muse, what time is it in Paris?"
2. Captions appear on the stick's screen as before.
3. **The answer is spoken aloud through the stick's speaker**, intelligibly, within a few seconds of the captions.
4. A second question on a different topic also speaks (proves it's the live reply text, not a canned clip).
5. The server log shows both requests with the correct reply text.

## Report back
- What you changed (files, config keys — no token values), the server start command, the LAN address the stick now calls, and the acceptance-test result for both questions.
- If the hook can't be wired as designed, report exactly where it blocked (with the error) instead of substituting a different architecture silently.
