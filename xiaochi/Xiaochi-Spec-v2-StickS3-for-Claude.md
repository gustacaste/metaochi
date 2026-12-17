# Xiaochi — Development Specification v2.0 (M5Stack StickS3)

**Supersedes v1.0** ("XIAO Pocket Companion", written for a Seeed XIAO board the owner did not buy). **The hardware in hand is the M5Stack StickS3 (SKU K150)** — everything below targets it. Hand this file to Claude (or any coding agent) to build the project end-to-end.

**What changed vs v1 and why it matters:** the StickS3 has a **speaker** (the XIAO had none — replies can now play *on the device*), a **built-in 250 mAh battery**, an **IR transmitter + receiver** (a whole extra interface to play with), and — decisive — a **first-party board profile in Meta's Muse Gadget SDK**, so a talking Muse gadget is a flash-and-pair job, not a port. It loses two things the XIAO had: **no touch screen** (buttons only) and **no microSD slot** (field logging uses internal flash).

---

## 0. Instructions to the developing agent

1. Two build tracks, in order: **Track A first** (§3) — flash the Muse Gadget SDK with its StickS3 profile and pair it; this is the same-day "it talks" milestone. Then **Track B** (§4–§13) — the custom Xiaochi firmware + host app that uses *every* interface on the device.
2. Obey §11 (gotchas) — they come from M5Stack's official docs for this exact board.
3. Every interface and sensor must be exercised; §12 is the coverage matrix and the definition of done for Track B.
4. No credentials in code or repo. Muse SDK token, Wi-Fi credentials, and API keys live in git-ignored host files / device NVS only.
5. Keep firmware and host versioned together; the wire protocol (§6) is the contract and carries `"v":1`.

## 1. The product

**Xiaochi** — a Tamagotchi-style pocket companion that lives in the StickS3. You talk to it (push-to-talk, it answers *out loud through its own speaker* with captions on its screen), you play with its motion sensor (tilt, shake, gestures), it learns your TV remote and fires it back, and unplugged it rides its little battery (magnet on the back — it sticks to the fridge) recording voice notes and motion logs that sync to your computer later.

Five experiences (all must ship in Track B):

| # | Experience | One-liner |
|---|---|---|
| E1 | **Talk** | Hold KEY1, speak; captions + avatar face on screen; reply spoken on-device (TTS streamed from host or Muse cloud, per track). |
| E2 | **Motion Lab** | BMI270 bubble level, orientation, step count, gestures (shake / tap / flip / tilt) triggering host actions. |
| E3 | **Sound Lab** | Live level meter from the MEMS mic, clap detection, host-side voice/silence/music/noise gate. |
| E4 | **Remote** | IR learning (point any remote, it captures the code) + IR blasting (replay to TV/AC); shake = mute button, tilt = volume. |
| E5 | **Field Logger + System** | Untethered voice notes + motion logs to internal flash, sync-on-plug; boot self-test; battery/link/storage status screens. |

## 2. Hardware inventory (verified from M5Stack official docs)

| Part | Detail |
|---|---|
| SoC | **ESP32-S3-PICO-1-N8R8**, Xtensa LX7 dual-core @ 240 MHz |
| Memory | **8 MB flash, 8 MB octal PSRAM** |
| Radios | Wi-Fi 4 (2.4 GHz) + Bluetooth 5 LE + Mesh |
| Display | **1.14″ ST7789P3 LCD, 135 × 240**, SPI. **No touch.** |
| Audio codec | **ES8311** mono codec, 24-bit, I2S (I2C addr 0x18) |
| Microphone | MEMS, SNR 65 dB (via ES8311) |
| Speaker | **AW8737 amp + 8 Ω 1 W cavity speaker** |
| IMU | **BMI270** 6-axis accel + gyro (I2C addr 0x68), interrupt routed via PMIC |
| Power chip | **M5PM1** PMIC (I2C addr 0x6E): charging, battery gauge, power states, button handling |
| Battery | **250 mAh LiPo, built in** |
| IR | **Transmitter + receiver** (remote control + learning) |
| Buttons | KEY1 + KEY2 (programmable) + side power button (click = on/reset, double-click = off, long-press = download mode) |
| Expansion | Grove **HY2.0-4P** (Port A) + **Hat2-Bus** 16-pin on top |
| USB | USB-C (power, flashing, CDC serial, OTG) |
| Other | Magnetic back; internal green status LED; 48 × 24 × 15 mm, 20 g |
| Storage | **No microSD.** Internal flash only (LittleFS partition from the 8 MB). |

Power states (M5Stack, at 4.2 V): off 14 µA · L1 52 µA · L2 102 µA · L3A (active idle) 36.7 mA · full load 519 mA peak. Reality check on the 250 mAh cell: expect roughly **1.5–5 h untethered** depending on screen/audio duty — Xiaochi is a desk companion that *visits* the untethered world, not a multi-day logger. On a USB power bank it runs for days (a 10,000 mAh bank at active-idle draw is a multi-day supply; watch for bank auto-shut-off at the L1/L2 µA states, §10).

### 2.1 Pin map (official)

| Function | Pins |
|---|---|
| LCD (SPI) | MOSI **G39**, SCK **G40**, DC **G45**, CS **G41**, RST **G21**, BL **G38** |
| I2C bus (IMU + PMIC + codec ctrl) | SCL **G48**, SDA **G47** |
| BMI270 IMU | I2C 0x68; INT via M5PM1 pin PYG4 |
| M5PM1 PMIC | I2C 0x6E; charge-stat PYG0, speaker pulse PYG3 |
| ES8311 codec | I2S: MCLK **G18**, DOUT **G14**, BCLK **G17**, LRCK **G15**, DIN **G16**; I2C 0x18 |
| Buttons | KEY1 **G11**, KEY2 **G12** |
| IR | TX **G46**, RX **G42** |
| Grove Port A | G9, G10 (+ 5V, GND) |
| Hat2-Bus | G1–G8, G43, G44, BAT, EXT_5V, 3V3_L2, 5V_IN (see M5Stack pin table) |

Use **M5Unified + M5GFX + M5PM1** libraries (M5Stack's own stack) — do not hand-roll drivers for the codec, PMIC, or display. All pins still go in one `board_config.h`.

## 3. Track A — the Muse Gadget fast path (do this first)

The Muse Gadget SDK (github.com/facebookincubator/muse-gadget-sdk) ships a first-party StickS3 profile: `esp32/devices/sdkconfig.muse-m5stack-sticks3` (verified in the repo 2026-10-20).

1. Clone the SDK, follow its `esp32/README.md` + `AGENTS.md` (they are written for coding agents — Claude can drive this directly).
2. Get an **SDK token from gadgets.muse.ai**; review the Gadget SDK Terms (personal, non-commercial, as-is).
3. Build with the `muse-m5stack-sticks3` profile, flash over USB-C (download mode: hold the side button until the green LED flashes).
4. Pair in the Muse app: Settings → Devices, Developer mode on; the stick appears as "MuseGadget…".
5. Known SDK gap (from its own issue tracker): spoken replies need DIY TTS at the `start_tts` hook; a community implementation POSTs reply text to a small local server (e.g. edge-tts) and streams MP3 back through the speaker path. Implement that hook so Xiaochi actually talks in Track A.
6. **Track A acceptance:** the stick pairs, shows the Muse avatar/captions, push-to-talk round-trips a spoken question to a spoken answer through its own speaker.

Track A gives Xiaochi a brain (Muse) with zero custom protocol work. Track B below is the standalone product for everything the gadget firmware doesn't do (motion lab, IR remote, field logging, the Tamagotchi care loop).

## 4. Track B — firmware stack

- **PlatformIO**, Arduino framework, M5Stack's published env as the base (`board = esp32-s3-devkitc-1`, `default_8MB.csv` partitions, `qio_opi`, `ARDUINO_USB_CDC_ON_BOOT=1`, `ARDUINO_USB_MODE=1`, `-DBOARD_HAS_PSRAM`), libs: **M5Unified, M5GFX, M5PM1**.
- FreeRTOS tasks: `task_comms`, `task_ui` (M5GFX canvas → push once per frame; target ≥ 20 fps in Motion Lab), `task_audio` (I2S duplex via ES8311), `task_imu` (BMI270 @ 100 Hz + gesture primitives), `task_ir`, `task_power` (M5PM1 states, battery, sleep).
- The Tamagotchi loop lives here: a face (M5GFX-drawn, blink/happy/sleepy/surprised states), mood driven by interactions (talked-to, shaken, steps, hours ignored), and a sleep cycle tied to the PMIC power states.

## 5. Track B — host stack

Python 3.12 package `host/` (`python -m xiaochi_host`): pyserial / websockets / bleak transports, faster-whisper STT (local default), a pluggable `Brain` (`EchoBrain` dev default, `ClaudeBrain` via API key in `.env`), TTS (Piper local or OS voice → streamed to the device speaker as audio), sound gate, gesture actions, sync service. The device screen is the product UI; the host UI stays a CLI + small status window.

## 6. Track B — wire protocol (v1, unchanged in spirit from v1.0)

One message model on three transports, priority **USB-CDC > Wi-Fi WebSocket > BLE GATT**:

- **Control:** NDJSON (UTF-8 JSON lines, ≤ 4 KB), every message `{"v":1,"type":"...","id":<int for requests>}`.
- **Audio:** binary frames both directions — header `'XA'`, kind byte (0x01 mic PCM up, 0x03 TTS audio down), flags (first/last), uint16 seq, uint16 length (≤ 640 B = 20 ms @ 16 kHz mono PCM16), payload, CRC16-CCITT. On BLE, no audio streaming (control + IMU + level only).
- **Catalog (minimum):** `sys.hello` (fw version, capabilities, battery, storage free), `sys.ping/pong` heartbeat, `sys.time_sync`, `sys.selftest`; `ui.show_screen`, `ui.caption`, `ui.face` {mood}, `ui.toast`; `audio.start/stop` {mode: ptt|vad}, `audio.level` events, `audio.play` (down-stream for TTS); `imu.start/stop`, `imu.sample` (batched), `imu.gesture`, `imu.steps`; `input.button`; `ir.learn_start`, `ir.learned` {protocol, code, raw timings}, `ir.send` {learned_id}; `fs.list/get/delete` (internal flash store); `power.battery` events, `power.sleep`; `wifi.scan/connect/status`, `ble.status`.
- **Wi-Fi transport:** WebSocket server on port 8765, mDNS `_xiaochi._tcp`, pairing-token auth as first message (token shown on the System screen).
- **BLE:** name `Xiaochi`, custom control/IMU/level characteristics + standard Battery Service 0x180F; also the Wi-Fi provisioning path.

## 7. Screens & behaviour (Track B)

Navigation is buttons only (no touch): KEY1 = next/confirm, KEY2 = back; long-press KEY1 = Talk from anywhere. Face is the home screen — Xiaochi is a creature first, a dashboard second.

- **Home (the creature):** animated face, name, mood, clock (host/NTP synced), battery + link icons. Idle → face dozes (screen dim, PMIC L-states). Pickup or button wakes it, face startles then smiles.
- **Talk:** hold KEY1 = push-to-talk (waveform from its own metering); captions scroll under the face; reply plays on the speaker, face "speaks" (mouth animates with audio level). VAD hands-free toggle: triple-click KEY1. Shake = cancel reply. Flip face-down = mic muted.
- **Motion Lab:** bubble level (sprite, pitch/roll), raw accel/gyro + BMI270 die temp, step counter (persists in NVS), gesture trainer readouts.
- **Sound Lab:** dB meter + peak hold + history graph; clap flashes the border; host adds the voice/silence/music/noise verdict when connected.
- **Remote:** list of learned remotes/codes; point-and-learn flow (receiver uses the RMT peripheral, amp off, §11); send on KEY1; motion shortcuts — shake = mute, tilt-L/R = volume −/+, flip = power.
- **Field Logger:** KEY1 toggles a voice note (I2S → WAV 16 kHz mono → LittleFS `/notes/`), KEY2 toggles a motion log (CSV `/motion/`, 50 Hz). Shows elapsed, space free, battery. On next host connection: list, pull, verify, transcribe notes, delete only after verify.
- **System:** self-test results, per-transport link state, Wi-Fi scan/connect, BLE state, battery mV/% + charge state (from M5PM1 — real charge detection, unlike a bare ADC read), flash usage, pairing token, buttons for *Self-test*, *Reboot*, *Sleep*.

## 8. The care loop (what makes it a Tamagotchi)

- **Needs:** *Attention* (decays over hours; restored by talking/playing), *Energy* (the real battery — Xiaochi gets visibly sleepy as it drains and must be "fed" USB), *Stimulation* (steps + gestures + new sounds count as play).
- **States:** happy / content / bored / sleepy / hungry-for-charge, drawn as face + posture; state changes are events the host logs, and the daily summary ("Xiaochi was shaken 14 times and learned the TV remote") is part of the fun.
- **Rules:** needs are computed on-device from real sensors only — no fake timers detached from the hardware. Neglect never "kills" Xiaochi; it just gets dramatically bored.

## 9. Data layout (internal flash, LittleFS)

```
/notes/    note-YYYYMMDD-HHMMSS.wav     (16 kHz mono 16-bit)
/motion/   motion-YYYYMMDD-HHMMSS.csv   (t_ms,ax,ay,az,gx,gy,gz)
/ir/       remotes.json                 (learned codes + names)
/logs/     boot-*.jsonl                 (self-test + events)
config.json                             (device name, token hash, needs state)
```

Capacity discipline: 8 MB flash total — cap notes at ~20 min of audio, ring-buffer the logs, warn at 80 % full on the System screen. Subfolders only, never root clutter.

## 10. Power behaviour

- PMIC states map to product states: screen-on active → dim after 60 s idle → light sleep (L2-ish) after 5 min untethered idle, wake on BMI270 motion interrupt (via M5PM1 PYG4), KEY press, or USB plug → off only by double-click (user's explicit act).
- Speaker on battery: cap volume at 75 % (§11) — Xiaochi speaks a bit quieter unplugged, by design.
- Power-bank note: at L1/L2 the draw is µA-class and many banks auto-cut; if the last power source was USB-without-battery-charging, prefer dim-idle over deep light sleep. Document the choice in code.

## 11. Gotchas — official, board-specific, obey all

1. **IR reception requires the ESP32 RMT peripheral** — GPIO-polling decode does not work on this board (M5Stack docs).
2. **The speaker amplifier must be OFF while receiving IR**, or reception fails. Sequence every learn operation: amp off → RMT capture → amp on.
3. **EXT_5V is off by default in M5Unified** — that rail powers Grove, Hat EXT_5V, *and IR TX/RX*. Call `M5.Power.setExtOutput(true)` or the IR hardware is dead and you'll debug ghosts.
4. **Speaker above ~75 % volume on battery can brown-out and reboot the device.** Cap it in the audio task.
5. **Download mode:** hold the side reset button until the internal green LED flashes, then flash. A plain click is power/reset, double-click is power-off — don't fight it.
6. **Early batches** may emit slight abnormal noise after startup; M5Stack says it's harmless. Don't chase it.
7. **Don't disassemble** the enclosure — it can damage the antenna PFC circuit.
8. **No SD card exists.** Any code path copied from SD-based examples must target LittleFS (§9) with the capacity caps.
9. **Hat incompatibility:** Hat Mini JoyC / EncoderC / 18650C do not fit the StickS3 mechanically. Expansion plans use Grove Port A or Hat2-Bus-native hats only.

## 12. Coverage matrix — every interface & sensor

| Hardware | Used by | Test |
|---|---|---|
| LCD + backlight | All screens, face, dimming | Boot bars; dim cycle |
| Speaker + ES8311 out | Talk replies, chirps, alarms | Track A TTS hook; B audio.play |
| MEMS mic + ES8311 in | Talk, Sound Lab, voice notes, clap | Meter + E2E talk |
| BMI270 accel/gyro/temp | Level, gestures, steps, wake, motion logs | Gesture script 9/10 |
| BMI270 INT (via PMIC) | Wake from light sleep | Sleep/wake test |
| KEY1 / KEY2 | Navigation, PTT, logger | Self-test manual checks |
| Side power button | On/reset/off/download (documented) | §11.5 procedure |
| IR TX | Remote blasting | TV/AC replay test |
| IR RX | Remote learning | Learn ≥ 3 real remotes |
| Wi-Fi | WS transport, NTP, mDNS | Protocol suite over WS |
| BLE | Provisioning, GATT control, Battery Service | Out-of-box provisioning |
| USB-CDC | Primary transport, flashing | Protocol suite over serial |
| M5PM1 (charge, gauge, states) | Battery UI, care-loop Energy, sleep | Charge-cycle log |
| Built-in battery | Untethered modes | 1 h field-log soak |
| Internal flash (LittleFS) | Notes, motion, IR codes, logs, config | Sync + capacity test |
| Grove Port A | One external sensor demo (e.g. ENV unit) on the System screen | Read + display value |
| Hat2-Bus | Documented as expansion; not required for v1 features | — (explicit non-goal) |
| Magnetic back | Mounting (fridge/desk stand) — README photo | — |

## 13. Milestones

- **M0 (Track A):** Gadget SDK flashed with the sticks3 profile, paired, TTS hook working — Xiaochi talks with Muse's brain through its own speaker.
- **M1:** Track B bring-up — M5Unified self-test firmware (display, codec loopback, IMU, buttons, IR loopback test, PMIC readout) all PASS on screen.
- **M2:** USB link + §6 protocol suite green; host discovers the stick unaided.
- **M3:** Talk + Sound Lab end-to-end on Track B (EchoBrain, then ClaudeBrain).
- **M4:** Motion Lab + care loop (needs/states from real sensors).
- **M5:** Remote (learn + blast ≥ 3 household remotes), Field Logger + sync, Wi-Fi/BLE transports pass the M2 suite (BLE at reduced set).
- **M6:** Power polish — sleep/wake soak, battery-volume cap, README with photos of every screen + the fridge-magnet shot.

## 14. Repo layout

```
xiaochi/
├─ SPEC.md (this file)
├─ track-a-gadget/    (SDK clone notes, sticks3 build config, tts-hook server)
├─ firmware/          (Track B: platformio.ini, src/ — main, board_config.h,
│                      ui_face, audio_es8311, imu_gestures, ir_remote,
│                      fs_store, power_pm1, protocol, transports/)
├─ host/              (xiaochi_host/: discovery, transports, protocol, stt,
│                      brain, tts, sound_gate, actions, sync, ui)
└─ docs/              (README, photos)
```

## 15. Owner questions (defaults chosen — answer only to override)

1. **Brain for Track B Talk:** default `EchoBrain` in dev, `ClaudeBrain` (API key) for real use; Track A already covers the "talk to Muse" experience.
2. **Name/face:** the creature is **Xiaochi**; default face is a simple M5GFX-drawn round face. A custom avatar is a graphics task, not a spec change.
3. **Grove sensor for the coverage demo:** default any M5Stack ENV-series unit; skip if none on hand (row degrades to N/A, everything else unaffected).

## 16. Sources (verified 2026-10-20)

- M5Stack official StickS3 documentation (specs, pin map, power states, IR/audio notes, PlatformIO env): https://docs.m5stack.com/en/core/StickS3
- M5Stack store launch article (StickS3 features): https://shop.m5stack.com/blogs/news/m5stack-launches-sticks3-an-enhanced-compact-controller-for-iot-projects
- Muse Gadget SDK repo — StickS3 profile `esp32/devices/sdkconfig.muse-m5stack-sticks3` verified in-tree: https://github.com/facebookincubator/muse-gadget-sdk
- CNX Software StickS3 coverage (context cross-check): https://www.cnx-software.com/news/smart-speaker/page/5/

*Spec v2.0 — prepared 2026-10-20. Hardware facts are M5Stack's published specs/pin map for SKU K150; the Gadget SDK profile presence was verified directly in the repo tree. Runtime figures in §2 are estimates from the published power states, labelled as such.*
