# XIAO Pocket Companion — Development Specification v1.0

> **⚠️ SUPERSEDED 2026-10-20 — do not build from this file.** The owner bought an **M5Stack StickS3**, not a XIAO board. The current spec is **Xiaochi-Spec-v2-StickS3-for-Claude.md** (same folder). This v1 is kept only as the origin of the protocol/host design that v2 carries over.

**Purpose of this document:** A complete, self-contained build spec. Hand this file to Claude (or any coding agent) and it has everything needed to build the project end-to-end without asking hardware questions first. Defaults are already chosen for every open decision; §18 lists the only owner questions, and work can start without their answers.

**Target hardware (primary):** Seeed Studio XIAO IPS Display board, **1.47″ Touch variant**, built on the XIAO ESP32-S3 Plus.
**Why this variant is primary:** it is the only one with *all* the hardware — capacitive touch + microSD + 2 buttons on top of the parts every variant shares. The firmware must keep the other two variants (1.14″, 0.96″) buildable behind a hardware-abstraction layer (§3.3).

---

## 0. Instructions to the developing agent

1. Build in the milestone order in §15. Do not skip ahead: M0 (self-test firmware) must pass on real hardware before M1 starts.
2. Respect every rule in §14 (Known gotchas). They are measured on real hardware, not theory — each one cost someone hours.
3. Every interface and sensor on the board must be exercised by the finished app. §16 is a coverage matrix: if a row has no feature and no test, the build is not done.
4. Keep all code in one repo with the layout in §17. Firmware and host app version together; the wire protocol (§7) is the contract between them and is versioned (`"v":1`).
5. No credentials in code or in the repo. Wi-Fi credentials and API keys live in a host-side `.env` / device NVS only.
6. The board has **no speaker**. All audio output (TTS replies) plays on the computer. The board is ears + eyes + motion sense; the computer is the brain and the voice.

---

## 1. The product in one paragraph

**Pocket Companion** turns the little XIAO display board into a desk/pocket companion you can *talk to* and *play with*. Plug it into a computer over USB-C (or pair it over Wi-Fi / BLE) and it becomes: a push-to-talk microphone with live captions on its own screen (you talk, the computer transcribes, thinks, answers out loud, and the answer scrolls on the device), a motion controller (tilt, shake, tap, flip — a bubble level, an air-mouse, gesture shortcuts), a sound meter and voice-note recorder, and — unplugged on a battery — a field logger that records voice notes and motion data to its microSD card and syncs everything to the computer when you plug it back in.

### 1.1 The five experiences (all must ship)

| # | Experience | One-line description |
|---|---|---|
| E1 | **Talk** | Hold a button (or the screen), speak; live waveform + captions on device; the computer answers by voice (TTS) and the reply text scrolls on the device. |
| E2 | **Motion Lab** | Bubble level, orientation readout, step counter, and trainable gestures (shake / double-tap / flip / tilt-L / tilt-R) that trigger actions on the computer. |
| E3 | **Sound Lab** | Live dBFS meter with peak-hold, rolling level history, and a 4-way sound gate on the host: voice / silence / music / noise. |
| E4 | **Field Logger** | Untethered mode: record voice notes (WAV) and motion logs (CSV) to microSD; auto-sync to the computer on next connection. |
| E5 | **System & Self-Test** | Boot self-test of every peripheral, plus a System screen: link status, Wi-Fi scan/connect, BLE status, battery voltage/%, SD usage, firmware version. |

---

## 2. Hardware inventory (verified)

Shared by all three display variants (ESP32-S3 versions):

| Part | Detail |
|---|---|
| SoC | Espressif **ESP32-S3R8** (XIAO ESP32-S3 Plus module), Xtensa LX7 dual-core @ up to 240 MHz, vector instructions |
| Memory | **8 MB PSRAM** (octal), **16 MB SPI flash**, 512 KB SRAM |
| Radios | **Wi-Fi 4** (2.4 GHz 802.11 b/g/n) + **Bluetooth 5.0 LE + Mesh**, via I-PEX/U.FL antenna connector — **the flex antenna must be attached** (§14.3) |
| Display | SPI IPS LCD (variant table §3.1), backlight on a GPIO, RGB565 |
| Microphone | **PDM digital microphone** (mono) |
| IMU | **LSM6DS3TR-C 6-axis** (3-axis accel + 3-axis gyro), I2C **0x6A**, interrupt pin, wake-on-motion capable |
| Power | USB-C 5 V; **3.7 V LiPo via 2-pin JST** with on-board charging; battery-voltage sensing via divider; physical ON/OFF slide switch |
| USB | USB 2.0 Type-C, native USB (CDC serial + flashing, no UART bridge chip) |
| Debug | JTAG pads (not used by this project beyond optional debugging) |
| Buttons | BOOT + RESET (marked B / R by the USB port) plus user buttons per variant |

Variant differences:

| | **1.47″ Touch (PRIMARY)** | 1.14″ | 0.96″ |
|---|---|---|---|
| Resolution | 172 × 320 | 135 × 240 | 80 × 160 |
| Driver | JD9853A | ST7789 | ST7789 |
| Touch | **Yes** — capacitive, AXS5106L @ I2C 0x63 | No | No |
| microSD | **Yes** — SPI, shared bus with display | No | No |
| Grove I2C port | No | **Yes** | No |
| User buttons | 2 | 3 | 2 |
| Active current (measured, Seeed) | ~130 mA | ~160 mA | ~160 mA |

Power notes (from earlier bench estimates): screen-on draw ≈ 0.7–0.8 W → a 10,000 mAh USB power bank runs it ~35–45 h. **Power-bank caveat:** many banks auto-shut-off at very low draw; if the firmware deep-sleeps, add a keep-alive current pulse strategy or require an always-on/low-current bank mode (§11).

---

## 3. Pin map and hardware abstraction

### 3.1 Pin map — 1.47″ Touch variant (measured/verified)

| Function | Pins |
|---|---|
| Display (SPI) | CS = **D2**, DC = **D3**, SCK = **D8**, MOSI = **D10**, RST = **GPIO13**, Backlight = **GPIO12** |
| Touch (I2C, AXS5106L @ 0x63) | SDA = **D4**, SCL = **D5**, INT = **D7**; reset **shared with display** (pass `-1` as touch reset — resetting again blanks the screen) |
| IMU (I2C, same bus, 0x6A) | Interrupt = **D14** |
| Microphone (PDM) | CLK = **D0**, DATA = **D1** |
| microSD (SPI, **shared bus with display**) | CS = **D6**, SCK = D8, MISO = **D9**, MOSI = D10 |
| User buttons | USR1 = **D19**, USR2 = **D15** (active-low) |
| Battery sense | **D16**, divider 316 kΩ / 160 kΩ → multiply ADC reading by **2.975** |

XIAO pin → GPIO reference (module): D0=GPIO1, D1=GPIO2, D2=GPIO3, D3=GPIO4, D4=GPIO5 (SDA), D5=GPIO6 (SCL), D6=GPIO43 (TX), D7=GPIO44 (RX), D8=GPIO7 (SCK), D9=GPIO8 (MISO), D10=GPIO9 (MOSI). User LED = GPIO21. Note the display-board D-labels above are the *board's* silk labels as used by the bring-up sketches — in code, use the board definition from the `XIAO_ESP32S3_Plus` Arduino board package and the constants exactly as in the reference bring-up repo (§19), and put every one of them in a single `board_config.h`. **Do not scatter pin numbers through the code.**

### 3.2 Orientation fact

At rest, screen facing up: the IMU reads `az ≈ −0.994 g` (screen side is −Z), gyro bias ≈ 1 dps, accel noise ≈ 0.001–0.002 g. Calibrate gyro bias at boot when still.

### 3.3 HAL requirement

All variant differences (resolution, driver, touch present, SD present, button count, Grove port) sit behind `hal_board.h` with three compile-time profiles: `BOARD_147_TOUCH`, `BOARD_114`, `BOARD_096`. Features degrade gracefully: no touch → buttons navigate; no SD → Field Logger disabled with an on-screen notice. Only `BOARD_147_TOUCH` is required to pass all acceptance tests in v1.0.

---

## 4. System architecture

```
┌──────────────────────── DEVICE (ESP32-S3) ────────────────────────┐
│  UI (sprite-rendered screens)   Gestures   VAD/level   Recorder   │
│  ───────────────────────────────────────────────────────────────  │
│  HAL: display · touch · IMU · PDM mic · buttons · SD · battery    │
│  Comms task: protocol engine (one message model, 3 transports)    │
└──────┬──────────────────┬──────────────────┬──────────────────────┘
   USB-CDC serial      Wi-Fi WebSocket      BLE GATT
   (primary)           (same LAN)           (fallback + provisioning)
       │                   │                    │
┌──────┴──────────────────┴──────────────────┴──────────────────────┐
│  HOST APP (Python, on the computer)                               │
│  discovery → transport → session manager                          │
│  STT (faster-whisper, local) → Brain (LLM hook) → TTS (host voice) │
│  sound gate (voice/silence/music/noise) · gesture actions         │
│  sync service (pulls SD logs/notes) · local session store         │
└───────────────────────────────────────────────────────────────────┘
```

**Division of labour.** The device does: capture (mic, IMU, touch, buttons), display, on-device level/VAD metering, gesture *detection primitives*, recording to SD, and self-test. The host does: speech-to-text, the LLM conversation, text-to-speech, sound classification beyond level, gesture *actions* (open app, run shortcut, media keys), and long-term storage. Nothing intelligent needs the cloud except the optional LLM call.

## 5. Firmware stack (chosen defaults — do not re-litigate)

- **PlatformIO**, framework **Arduino-ESP32 core 3.3.x**, board `XIAO_ESP32S3_Plus` (FQBN equivalent `esp32:esp32:XIAO_ESP32S3_Plus`), **PSRAM = OPI enabled** (it is OFF by default in the board definition — set it, framebuffers and audio ring buffers live in PSRAM).
- Graphics: **Seeed_GFX2** with the speed patch (§14.1) vendored into `firmware/libs/`, or LVGL 9 on the same driver — pick one in M0 and keep it. Rendering rule is mandatory either way: **draw into an off-screen sprite/framebuffer, push once per frame** (§14.1).
- Audio in: ESP-IDF 5 **PDM RX driver** (not the legacy `I2S.h`), 16 kHz mono 16-bit.
- IMU: Seeed LSM6DS3 Arduino library or raw I2C; **set ranges explicitly to ±2 g and ±245 dps** (§14.7).
- SD: Arduino `SD` library on the display's shared SPI object (§14.2).
- Structure: FreeRTOS tasks — `task_comms` (protocol), `task_ui` (render loop, target ≥ 20 fps for Motion Lab), `task_audio` (PDM capture + metering), `task_imu` (100 Hz sampling + gesture primitives), `task_power` (battery, sleep). Inter-task via queues; no shared-mutable-globals without a lock.

## 6. Host stack (chosen defaults)

- **Python 3.12**, single package `host/`, run as `python -m companion_host`.
- Serial: `pyserial`. Wi-Fi: `websockets`. BLE: `bleak`. Audio playback of TTS: OS player / `sounddevice`.
- STT default: **faster-whisper** (local, `small` model default, configurable). TTS default: OS voice (macOS `say` / Windows SAPI / Linux `espeak-ng`) behind a `TtsEngine` interface, Piper optional.
- Brain: a `Brain` interface with two implementations — `EchoBrain` (dev default: repeats + canned answers, so the whole loop works with zero API keys) and `ClaudeBrain` (Anthropic API, key from `.env`). The device protocol never changes between brains.
- GUI: keep v1.0 host UI minimal — a CLI + a small status window (Tkinter or a local web page served by the host) showing link state, live transcript, and sensor readouts. The *device screen* is the product UI.

## 7. Wire protocol — the contract (v1)

One message model on all three transports.

### 7.1 Control channel: NDJSON

- UTF-8 JSON objects, one per line, terminated by `\n`. Max line 4 KB (longer payloads go as binary frames or chunked `display.caption` messages).
- Every message: `{"v":1, "type":"...", "id":<int, requests only>, ...}`. Requests get a response with the same `id` and `"ok":true|false`.
- Events (device→host, no `id`): imu samples (throttled, §7.3), touch, button, gesture, audio level, battery, log sync.

### 7.2 Binary channel: audio frames

Audio never travels as JSON. Frame format (all transports; on serial it is interleaved between NDJSON lines):

```
Byte 0-1 : magic 'X' 'A'
Byte 2   : kind  (0x01 = PCM16 mic audio, 16 kHz mono)
Byte 3   : flags (bit0 = first frame of an utterance, bit1 = last)
Byte 4-5 : sequence number, uint16 LE, wraps
Byte 6-7 : payload length N, uint16 LE (max 640 = 20 ms of audio)
Byte 8.. : payload (PCM16 LE samples)
Last 2   : CRC16-CCITT over bytes 2..end-of-payload, LE
```

Receiver rules: resync on magic, drop frame on CRC mismatch (count drops; audio is loss-tolerant, control is not). On WebSocket, binary frames map 1:1 to WS binary messages with the same layout. On BLE, audio is **not** streamed (bandwidth) — BLE carries control + IMU + level only.

### 7.3 Message catalog (minimum set — implement all)

**System / link**
`sys.hello` (device→host on connect: firmware version, board profile, capabilities bitmask, SD present/free, battery mV) · `sys.ping`/`sys.pong` (1 s heartbeat; 3 missed = link down) · `sys.time_sync` (host→device, epoch + tz offset; device clock drives Home screen + log timestamps) · `sys.selftest` → per-peripheral PASS/FAIL/N-A report.

**Display / UI (host→device)**
`ui.show_screen` {screen: home|talk|motion|sound|system|logger} · `ui.caption` {text, role: user|assistant|system, append:bool} (Talk screen scrolling transcript) · `ui.status` {stt_state, brain_state} · `ui.toast` {text, ms}.

**Audio**
`audio.start` {mode: ptt|vad|stream} · `audio.stop` · device→host binary PCM frames · device→host `audio.level` {dbfs, peak_dbfs, vad:bool} @ 10 Hz · host→device nothing for speaker (none exists).

**Motion**
`imu.start` {hz: 25|50|100} · `imu.stop` · device→host `imu.sample` {ax,ay,az,gx,gy,gz,temp_c} (batched ×5 per message at 100 Hz) · device→host `imu.gesture` {name: shake|tap|double_tap|flip|tilt_left|tilt_right|pickup|still, confidence} · device→host `imu.steps` {count}.

**Input**
device→host `input.touch` {x,y,phase:down|up|move} · `input.button` {which: usr1|usr2, event: click|long|double}.

**Storage / sync**
`sd.list` → file entries {path,size,mtime} · `sd.get` {path} → chunked binary transfer (reuse §7.2 framing, kind 0x02, with a JSON header frame first) · `sd.delete` {path} · `sd.format` is **not** exposed (data-loss guard).

**Power**
device→host `power.battery` {mv, pct, usb_present} @ 0.2 Hz and on 5 % change · host→device `power.sleep` (request light-sleep demo) · device→host `power.wake` {reason: motion|button|usb}.

**Radios**
host→device `wifi.scan` → results · `wifi.connect` {ssid, pass} (also accepted over BLE for provisioning) · `wifi.status` → {connected, ip, rssi} · `ble.status`.

### 7.4 Transports & discovery (priority order)

1. **USB-CDC serial — primary.** Host auto-detects the port by USB VID/PID of the native ESP32-S3 (and by answering `sys.hello`). Baud: USB-CDC is not baud-bound; open at 921600. Call `Serial.setTxTimeoutMs(0)` on device so writes never block when no host is listening (§14.6).
2. **Wi-Fi WebSocket — same protocol.** Device runs a WS server on port **8765** after joining Wi-Fi; advertise via **mDNS** as `_xiao-companion._tcp`. Requires a per-device pairing token: generated on first boot, shown on the System screen, entered once in the host; sent as the first WS message `{"type":"auth","token":"..."}`. Reject everything before auth.
3. **BLE GATT — fallback + provisioning.** Device name `XIAO-Companion`. One custom service: control characteristic (write/notify, NDJSON), IMU characteristic (notify), level characteristic (notify). Used for: provisioning Wi-Fi credentials to an unconfigured device, gesture events, and basic control when USB/Wi-Fi are unavailable. Also expose a standard **Battery Service (0x180F)**.

Transport switching must be invisible above the protocol layer: the host Session object binds to whichever transport connected first in priority order and fails over downward.

---

## 8. The app — screens and behaviour

Navigation: USR1 = next screen, USR2 = back/select (long-press USR2 = Talk from anywhere). On the touch variant, swipe left/right changes screen and on-screen buttons mirror the physical ones. Current screen also settable from the host (`ui.show_screen`).

### 8.1 Boot / Self-Test screen (E5)

On every boot: I2C scan (expect touch 0x63 + IMU 0x6A on the 1.47″), display colour bars, mic level sanity (discard first PDM blocks while the filter settles), SD mount + write/read-verify of a self-owned test file, Wi-Fi scan count, battery read (report N/A for "battery present" — a voltage alone can't prove a battery is connected). Result list PASS/FAIL/N-A stays on screen 3 s, is sent to the host as `sys.selftest`, and is written to the SD log. This screen *is* milestone M0.

### 8.2 Home screen

Clock (from `sys.time_sync`, re-synced on every connect; NTP when on Wi-Fi), date, battery % + USB icon, link icon (USB / Wi-Fi / BLE / none), one-line last event ("Gesture: shake", "Note saved 0:42"). Idle 60 s → backlight dims to 20 %; any input or motion wakes it.

### 8.3 Talk screen (E1)

- **Push-to-talk:** hold USR1 (or press-and-hold the on-screen mic button) → device streams PCM (§7.2) + a live waveform/level bar drawn from its own metering; release → host runs STT, shows interim text via `ui.caption` (role `user`), Brain answers, host speaks the reply (TTS) and streams it as `ui.caption` (role `assistant`).
- **Hands-free mode:** triple-click USR1 toggles VAD mode — device-side energy VAD opens/closes utterances (frames flagged first/last), host behaves identically after that.
- Target feel: end-of-speech → first audible reply < 2.5 s on a local Whisper `small` setup. Show state on device: LISTENING → THINKING → SPEAKING (from `ui.status`).
- Shake gesture during Talk = cancel the current reply. Flip face-down = mute mic (show MUTED until flipped back).

### 8.4 Motion Lab screen (E2)

- **Bubble level:** full-screen sprite, bubble from accel, pitch/roll in degrees, target ≥ 20 fps (the reference bring-up measured ~22 fps patched — that is the bar).
- **Orientation + raw readout:** ax/ay/az, gx/gy/gz, temperature from the IMU die sensor.
- **Step counter:** peak-detection on accel magnitude; count persists in NVS, shown here and on Home.
- **Gesture engine (device-side primitives, host-side actions):** shake, tap, double-tap, flip, tilt-left hold, tilt-right hold, pickup, still-5 s. Each fires `imu.gesture`; the host maps them (defaults): shake → cancel/dismiss, double-tap → push-to-talk toggle, tilt-L/R → previous/next track (media keys), flip → mute, pickup → wake + show Home.
- **Air-mouse (stretch, M5):** over BLE HID, gyro+accel fusion moves the host cursor; USR1 = click. Ship only if M1–M4 are green.

### 8.5 Sound Lab screen (E3)

Live dBFS numeric + bar with peak-hold + scrolling history graph (device-side metering only — cheap and always available). When connected, the host adds its 4-way gate verdict — **voice / silence / music / noise** — computed from the streamed audio (energy + spectral features; a small classifier is fine) and shows it via `ui.status`. This screen is also the mic test page: clap detection (transient > threshold) flashes the screen border.

### 8.6 Field Logger screen (E4) — the untethered mode

Works with **no host connected** (this is the battery-bank use case):

- USR1 starts/stops a **voice note**: PDM → WAV 16 kHz mono written to SD (`/notes/note-YYYYMMDD-HHMMSS.wav`).
- USR2 starts/stops a **motion log**: IMU at 50 Hz → CSV (`/motion/motion-YYYYMMDD-HHMMSS.csv`, header `t_ms,ax,ay,az,gx,gy,gz`).
- Screen shows recording state, elapsed time, SD free space, battery.
- On next host connection, the host's sync service lists `/notes` + `/motion`, pulls new files (`sd.get`), verifies sizes, files them under `~/XIAO-Companion/inbox/`, transcribes voice notes automatically, and only then sends `sd.delete` for the synced copies (delete-after-verify, never before).

### 8.7 System screen (E5)

Firmware version, board profile, uptime; link state per transport; Wi-Fi: scan list (SSID + RSSI, strongest first), connect UI (credentials arrive from host or BLE provisioning — never typed on the 172-px screen beyond a confirm), IP + RSSI when connected; BLE name + connection state; SD total/free + file counts; battery mV/% + a note that % is a rough linear estimate; buttons: *Run self-test*, *Reboot*, *Sleep now*.

## 9. Gesture & input map (summary — single source of truth)

| Input | Context | Action |
|---|---|---|
| Hold USR1 | Talk | Push-to-talk |
| Click USR1 | Any | Next screen |
| Click USR2 | Any | Select / confirm |
| Long-press USR2 | Any | Jump to Talk |
| Triple-click USR1 | Any | Toggle VAD hands-free |
| Touch tap / swipe | Touch variant | Buttons / screen change |
| Shake | Talk | Cancel reply |
| Flip face-down | Any | Mute mic |
| Double-tap body | Any | PTT toggle |
| Tilt-L / Tilt-R hold | Connected | Prev / next track |
| Pickup | Idle | Wake, show Home |
| Wake-on-motion (IMU INT) | Asleep | Wake from light sleep |

## 10. Data formats & SD layout

```
SD root
├─ /notes/    note-*.wav          (16 kHz, mono, 16-bit PCM WAV)
├─ /motion/   motion-*.csv        (50 Hz IMU log)
├─ /logs/     boot-*.jsonl        (self-test + event log, one JSON per line)
└─ /config.json                   (device name, pairing token hash, defaults)
```

Rules: **always subfolders, never many files in root** (small FAT16 cards cap root entries — §14.8). WAV header must be finalized on stop even if stopped by low battery. Host inbox mirrors the same names; transcripts land next to the WAV as `.txt` + `.json` (Whisper segments).

## 11. Power behaviour

- States: **Active** (screen on, ~130 mA on the 1.47″) → **Dim** (backlight 20 %, radios stay) after 60 s idle → **Light sleep** after 5 min untethered idle (wake: IMU motion interrupt on D14, any button, USB plug) → deep sleep is *not* used in v1.0 (it loses the link and the clock; revisit in M5).
- Battery %: voltage via D16 × 2.975, averaged over 16 ADC samples (`analogReadMilliVolts()` for calibration), mapped linearly 3.30 V = 0 % → 4.20 V = 100 %, labelled "estimate" in UI and protocol.
- Power-bank note (host README + System screen hint): if running untethered from a USB power bank, light sleep may let the bank auto-cut power; the Dim state keeps draw above typical cut-off thresholds — prefer Dim over Light sleep when `usb_present` was the last power source and no LiPo is fitted. (Design decision, document it in code.)

## 12. Build, flash, and recover

```bash
# Firmware (PlatformIO)
cd firmware
pio run -e xiao_esp32s3_plus_147        # build (PSRAM OPI on)
pio run -e xiao_esp32s3_plus_147 -t upload   # flash over USB-C
pio device monitor -b 921600            # logs (NDJSON protocol is on the same port;
                                        # host app owns the port while running)

# Arduino-CLI equivalent (reference bring-up used core esp32:esp32 3.3.12)
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3_Plus:PSRAM=opi .
```

- USB-C cable must be a **data** cable. Antenna attached before any Wi-Fi test.
- Recovery: if an upload fails with "No serial data received", hold **BOOT**, tap **RESET**, release **BOOT**, upload again.
- Host: `pip install -r host/requirements.txt` then `python -m companion_host` (auto-discovers the device).

## 13. Security & privacy rules

- The microphone is **never** streaming silently: whenever audio capture is on, the Talk/Sound screen is visible and the user LED blinks. Flip-to-mute (§9) is a hardware-truth state, not a UI suggestion.
- Wi-Fi credentials: entered on the host or via BLE provisioning, stored only in device NVS and the host's git-ignored `.env`/keychain — never in the repo, logs, or SD `config.json` (which stores only a *hash* of the pairing token).
- WebSocket transport requires the pairing-token auth (§7.4) before any other message; BLE provisioning writes are accepted only while the user holds USR2 during the first 60 s after boot (physical-presence proof).
- Voice notes and transcripts are the user's data: they sync to the user's computer only. No cloud upload exists in this design except the optional LLM call in `ClaudeBrain`, which sends *transcribed text*, never raw audio, and is off in `EchoBrain`.

## 14. Known gotchas — measured on this hardware, obey all

1. **Seeed_GFX2 1.0.0 is slow** (per-pixel SPI writes, no DMA): direct panel drawing took **740 ms/frame**; sprite + push took **43 ms**. Rule: *always* render into a sprite/framebuffer and push once. Vendor or patch the library (`writePixels`/`writePattern` fast paths) in `firmware/libs/`.
2. **Never create a second SPI object for the SD card** — on core 3.3.12 it stops the display's bus and `SD.begin()` hangs forever. Reuse the display's `SPIClass`, attach MISO (D9) to it, then `SD.begin(D6, *spi, 20000000)`. SD measured: write ~370–400 KB/s, read ~1.4 MB/s @ 20 MHz.
3. **Antenna or nothing:** without the flex antenna a scan found 2 networks @ ≈ −80 dBm; with it, 7–8 networks, strongest −39 dBm. Any "Wi-Fi is broken" report → check the antenna first.
4. **SD card must be FAT/FAT32.** A card with a non-FAT volume answers SPI commands but fails mount (`f_mount failed: (13)`). Format the card FAT32 before first use.
5. **Gray has a blue cast** on the 1.47″ JD9853A panel (measured, likely backlight). Primaries are correct. Don't chase it in gamma registers (GAMSET accepted, no visible change); if exact greys matter, pre-tint in software and note it as cosmetic.
6. **Serial writes can block** when no host is listening: call `Serial.setTxTimeoutMs(0)` right after `Serial.begin()`. Consequence: prints made while disconnected are lost — firmware must re-send `sys.hello` and self-test summary when a host connects, not only at boot.
7. **LSM6DS3 library defaults are ±16 g / ±2000 dps** (the book examples assume ±2 g / ±250 dps). Set **±2 g / ±245 dps explicitly** everywhere (logger + live), so scales match.
8. **FAT16 root-directory limit:** small cards refuse new root files after ~165 long-named files while showing 99 % free. Subfolders only (§10).
9. **PDM settle time:** discard the first audio blocks after `audio.start` before metering/VAD decisions, or the level reading lies.
10. **Touch reset is shared with the display** — construct the touch driver with reset `-1` (§3.1).
11. **PSRAM is off by default** in the board definition; sketches that "work" without it will OOM once framebuffers + audio rings grow. Enable OPI PSRAM from day one.
12. **Button bounce** measured ≤ ~114 µs — a 20 ms software debounce is generous and sufficient.

## 15. Milestones & acceptance tests

**M0 — Bring-up & self-test firmware.** All §8.1 checks on the 1.47″ board: I2C finds 0x63 + 0x6A; display bars correct in all 4 rotations; touch reports within ~10 px at corners; IMU bubble level ≥ 20 fps; mic meter reacts to speech and claps; both buttons register; SD write/read-verify passes; Wi-Fi scan lists networks (antenna on); battery reads a sane voltage (N/A logic correct). *Exit: self-test screen shows all PASS (battery N/A allowed).*

**M1 — USB link & protocol.** Host discovers the device unaided, `sys.hello` + heartbeat stable 10 min, full §7.3 catalog over serial, binary audio frames arrive CRC-clean while NDJSON control flows concurrently. *Exit: host CLI can show every screen, stream 60 s of audio with < 0.1 % frame drops, and log IMU at 100 Hz.*

**M2 — Talk (E1 + E3).** PTT and VAD modes end-to-end with `EchoBrain`, then `ClaudeBrain`; captions scroll on device; Sound Lab meter + host 4-way gate live. *Exit: a spoken question gets a spoken + on-screen answer; shake cancels; flip mutes.*

**M3 — Motion (E2).** Bubble level, steps, all §9 gestures detected with a simple hand test (9/10 per gesture), host actions fire. *Exit: gesture demo script passes.*

**M4 — Untethered + other transports (E4).** Field Logger records ≥ 30 min of notes/motion on battery, sync-on-plug moves and transcribes them, delete-after-verify only. Wi-Fi WebSocket transport passes the M1 test suite unchanged; BLE provisioning takes an unconfigured device from out-of-box to Wi-Fi-connected. *Exit: same acceptance suite green on all three transports (BLE at reduced feature set per §7.2).*

**M5 — Polish & power.** Dim/light-sleep cycle with motion wake, power-bank behaviour per §11, air-mouse if attempted, README with photos of every screen. *Exit: 8 h untethered soak on a 10,000 mAh bank with hourly wake + note record, no data loss.*

## 16. Coverage matrix — every interface & sensor (the definition of "used")

| Hardware | Used by | Test |
|---|---|---|
| Display + backlight | All screens, dimming | M0 bars/rotations; M5 dim |
| Touch (AXS5106L) | Navigation, PTT hold, buttons on screen | M0 corners; M2 PTT |
| PDM microphone | Talk, Sound Lab, Field Logger notes, clap test | M0 meter; M2 E2E; M4 WAV |
| IMU accel + gyro + temp | Bubble level, gestures, steps, wake-on-motion, motion logs, air-mouse | M0; M3 script; M4 CSV |
| IMU interrupt (D14) | Wake from light sleep | M5 soak |
| Buttons USR1/USR2 | Navigation, PTT, logger control | M0; M2; M4 |
| BOOT/RESET | Flashing recovery (documented) | §12 procedure |
| microSD | Notes, motion logs, boot logs, config | M0 verify; M4 sync |
| Wi-Fi | WS transport, NTP, mDNS discovery | M1 suite on WS (M4) |
| BLE | Provisioning, GATT control/IMU, Battery Service, (HID air-mouse) | M4 provisioning |
| USB-CDC | Primary transport, flashing, power | M1 suite |
| Battery sense (D16) | Home/System screens, `power.battery`, low-batt WAV finalize | M0; M4 |
| LiPo charging / JST | Untethered operation | M4/M5 soak |
| Power switch | Hard on/off (document behaviour in README) | M0 checklist |
| User LED (GPIO21) | Link/activity indicator: solid = linked, blink = recording, off = asleep | M1; M4 |
| I2C bus | Touch + IMU (and Grove port on the 1.14″ profile) | M0 scan |
| SPI bus | Display + SD shared-bus handling | M0 + §14.2 |
| JTAG pads | Not used — explicitly out of scope | — |
| PSRAM / Flash | Framebuffers, audio rings, NVS (steps, config) | M0 config check |

## 17. Repo layout

```
xiao-pocket-companion/
├─ SPEC.md                  (this document)
├─ firmware/
│  ├─ platformio.ini        (envs: 147 primary; 114/096 profiles)
│  ├─ src/  main.cpp, board_config.h, hal_*, ui_screens.*, audio_pdm.*,
│  │        imu_gestures.*, sd_store.*, power.*, protocol.*, transports/
│  └─ libs/ Seeed_GFX2_fast (vendored, patched, with PATCHES.md)
├─ host/
│  ├─ companion_host/  __main__.py, discovery.py, transport_*.py,
│  │                   protocol.py, stt.py, brain.py, tts.py,
│  │                   sound_gate.py, actions.py, sync.py, ui.py
│  ├─ requirements.txt  └─ .env.example
├─ protocol/  message-catalog.md (generated from §7.3), test_vectors/
└─ docs/  README.md (build/flash/use, §12 + §14 summaries), photos/
```

## 18. Owner questions (defaults already chosen — answer only to override)

1. **Which physical variant is in hand?** Default assumed: 1.47″ Touch. (If it's the 1.14″/0.96″, the HAL profile changes and touch/SD features degrade per §3.3.)
2. **Host OS?** Default: host code is cross-platform Python; TTS picks the OS voice.
3. **Brain?** Default: `EchoBrain` for development; `ClaudeBrain` (Anthropic API key in `.env`) for the real conversation. A local LLM (Ollama) brain is a drop-in later — the `Brain` interface is the only change.
4. **Muse Gadget SDK integration?** Out of scope for v1.0 — this spec builds a direct USB/Wi-Fi/BLE link, which is simpler and fully under our control. Revisit as a separate phase if wanted.

## 19. Sources (hardware facts verified 2026-10-20)

- Seeed Studio wiki — XIAO ESP32-S3 getting started (pin map, module specs): https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/
- CNX Software — XIAO IPS Display series launch specs (variants, drivers, power): https://www.cnx-software.com/2026/10/17/seeed-studio-xiao-ips-display-series-features-esp32-s3-or-nrf52840-soc-with-0-96-inch-to-1-47-inch-lcd-options/
- M. J. R. de Oliveira — *Testing the Seeed XIAO IPS Display (ESP32-S3) Series* (measured pin map for the 1.47″, bring-up tests, gotchas, reference code): https://mjrovai.github.io/TinyML_Made_Easy_XIAO_ESP32S3_ebook/content/xiao_ips_display/xiao_ips_display.html

*Spec v1.0 — prepared 2026-10-20. Hardware claims are from the sources above; items marked "measured" come from the bring-up report. Where sources disagreed (e.g. IMU default ranges), the measured behaviour is what the spec encodes.*
