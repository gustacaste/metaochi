# Round image-rendering fault — diagnostic report

Date of latest repro: 2026-10-28, ~08:22 PDT
Prepared for: the debugging agent

> Archived diagnostic report from the original project, sanitized for publication: device ids replaced with placeholders, and the test image (a copyrighted cartoon character) is not included — use any picture of your own to retest.
Status: RESOLVED (2026-10-28). The firmware's image gate counted the speech MP3 buffer,
already allocated at boot, a second time, so every picture was refused as "memory is low".
The fix lowered the reserve to 1 MB of free PSRAM and decodes big pictures at a smaller
size when memory is short. Kept below as a worked example of how the fault was diagnosed.

## 1. Summary

Every attempt to show a picture on the Metaochi Round fails with a memory/allocation
error, even for a tiny 4.5 KB thumbnail. The failure is therefore not explained by
image file size, pixel count, JPEG format, or page size. The working hypothesis to
test (not yet proven) is a device-side heap/decoder-buffer problem: the Round runs
out of contiguous memory when it tries to decode or hold an image, possibly because
of fragmentation, a leak, or memory already held by the running page/animation.

## 2. Device under test

- Name: Metaochi Round
- Home Link id: `YOUR_ROUND_DEVICE_ID`
- Paired as: `MuseGadget-XXXXXX`
- Platform: ESP32
- Screen: 466 x 466, round, touch, colour, 16 bits per pixel (RGB565)
  - Per the device's own command description, a full 466-wide RGB565 frame is
    932 bytes per row, i.e. ~434 KB for a full-height frame.
- Connection at latest repro: online at 08:21–08:22 PDT on 2026-10-28.
  At 09:49 PDT the same day it again showed as offline, last seen 2026-10-28
  15:21:50 UTC (08:21:50 PDT). The offline/online flapping is a separate
  observation, not yet linked to the image fault.

## 3. What works on this device (control cases)

- Text pages: OK
- Chart pages (line/bar): OK — e.g. US-population histograms pushed 2026-10-27
  (2 cards, 615 bytes, receipt `{"bytes":615,"cards":2,"ok":true}`) and stock
  pages (e.g. MSFT, 2026-10-27, 4,321 bytes, `ok:true`).
- So the screen pipeline, page transport, and page rendering are alive. Only
  the image path fails.

## 4. Latest repro, step by step (2026-10-28 ~08:20–08:22 PDT)

### 4.1 Source image

- Original: a 932 x 1294 RGBA PNG test image (628 KB)
- Thumbnail built for this test with Pillow:
  - Output: `metaochi/pages/img/sample-thumb-lowres.jpg`
  - Format: JPEG, baseline (not progressive — verified: no 0xFFC2 marker),
    RGB, quality 60, progressive=False
  - Dimensions: 115 x 160 px
  - File size: 4,450 bytes
  - RGB565 equivalent at this size: 115 x 160 x 2 bytes = ~36.8 KB
  - Conversion: RGBA composited onto white, then thumbnail-resized.

### 4.2 Page sent

- File: `metaochi/pages/tmp/sample-thumb-lowres.json`
- Exact content (228 bytes):

```json
{"cards":[{"subtitle":"Miniatura · baja resolución · 115×160 · 4,5 KB","title":"Test image","views":[{"kind":"image","path":"metaochi/pages/img/sample-thumb-lowres.jpg"}]}],"seconds":60,"updated":"Oct 28, 2026"}
```

### 4.3 Attempt 1 — page route

- Command: `screen.show_file` on `YOUR_ROUND_DEVICE_ID`
- Argument: `{"path": "metaochi/pages/tmp/sample-thumb-lowres.json"}`
- Result: ERROR, verbatim:
  - `device_error: no image on the page could be shown: memory is low`
- No `ok:true` receipt. Nothing was shown; do not treat this as a partial success.

### 4.4 Attempt 2 — direct draw route (same thumbnail, same session)

- Command: `display.draw_file` on `YOUR_ROUND_DEVICE_ID`
- Argument: `{"path": "metaochi/pages/img/sample-thumb-lowres.jpg"}`
- Result: ERROR, verbatim:
  - `device_error: failed to allocate`
- This is a different code path from the page route and it also fails at
  allocation, which strengthens the device-memory hypothesis over a
  page-format hypothesis.

## 5. Earlier repro history (2026-10-25 ~21:46 PDT)

All of the following failed on the Round with the same class of error:

- 466 x 466 JPEG, ~29 KB
- 233 x 233 JPEG, ~12 KB
- `display.draw_file` (direct draw)
- After `screen.clear`
- After an apparent device restart

Text/chart pages worked throughout that session as well. No image page has
ever been observed succeeding on this Round in this workspace's history.

## 6. What this rules out

- File size: 29 KB, 12 KB, and 4.5 KB all fail.
- Pixel count: 466x466, 233x233, and 115x160 all fail.
- JPEG flavour: baseline RGB JPEG, non-progressive, quality 60 — fails.
  (Progressive/CMYK JPEGs were never used; the spec requires baseline RGB.)
- Page wrapper: both the `screen.show_file` page route and the raw
  `display.draw_file` route fail.
- Page size: a 228-byte page fails; 4,321-byte text/chart pages succeed.
- Transport: the device was online and reachable for both 2026-10-28 attempts,
  and it returns a device-side error, not a transport timeout.

## 7. What to investigate (for the debugging agent)

These are leads, not findings. Verify each on the device/firmware side:

1. Heap state at image time: log free heap, largest free block, and PSRAM
   free before decoding, during decode, and after a failed attempt. If the
   largest free block is smaller than the decode buffer even when total free
   looks adequate, it is fragmentation, not total shortage.
2. Decode buffer sizing: what buffer does the JPEG decoder request for a
   115x160 image, and does it also allocate a full 466x466 RGB565 frame
   (~434 KB) regardless of source size? If so, small thumbnails cannot help.
3. What else holds memory during the attempt: the current default page,
   the avatar animation, and any previous image buffer. Test an image-only
   card with no title/subtitle, after a clean boot, with no default page set.
4. Leak across attempts: does free heap fall after each failed attempt
   (buffer never freed on the error path)?
5. Firmware path: confirm which firmware build is actually flashed on this
   Round, and whether its image path differs from the Stick's (the Stick is
   a different screen/controller path and is not a control for this fault
   until an image is actually shown on it).
6. Alternative encodings as a probe (not a fix): raw RGB565 at 115x160
   (~36.8 KB) via the raw-data path, and a 1-bit/very small test pattern,
   to separate "JPEG decoder allocation" from "framebuffer allocation".
7. Real power cycle: the 2026-10-25 "apparent restart" did not clear the
   fault. A full power-off/power-on cycle, followed immediately by the
   4.5 KB thumbnail above (same files, same commands), is the cleanest
   retest — if it still fails, the fault is persistent state or firmware,
   not a transient heap squeeze.

## 8. Files to reuse for the retest (no rebuild needed)

- Page: `metaochi/pages/tmp/sample-thumb-lowres.json`
- Image: `metaochi/pages/img/sample-thumb-lowres.jpg`
- Source: `a PNG test image of your own`
- Local app (page builder, image conversion at quality 85 baseline):
  `metaochi/app.py` — see `image_card()` and the image section
  around line 386; note the retest thumbnail was built separately at
  quality 60, not through `app.py image` (which targets 466 px).

## 9. Open questions

- Exact firmware version/build on the Round: unknown from this side.
- Free heap / largest block at failure time: not yet measured.
- Whether the Stick shows images: not yet tested as a control.
- Whether a full power cycle changes anything: not yet confirmed by the user.
