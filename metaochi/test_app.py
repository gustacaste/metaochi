#!/usr/bin/env python3
"""Tests for app.py's files: a default page survives pages shown in passing
(and a restart reads it back whole), requests at once never overwrite each
other, pictures are made the right shape for each gadget as baseline RGB JPEGs,
oversized ones are refused, and cleanup keeps what a page still uses.

    python3 test_app.py        (no network: demo, showcase and local pictures)
"""

import glob
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")

try:
    from PIL import Image
except ImportError:
    Image = None


def run(folder, *args, check=True):
    env = dict(os.environ, METAOCHI_PAGES=folder)
    proc = subprocess.run([sys.executable, APP, *args], env=env, capture_output=True, text=True)
    if check and proc.returncode:
        raise AssertionError(proc.stderr)
    return json.loads(proc.stdout) if proc.returncode == 0 else proc


def pictures_of(page_file):
    with open(page_file, encoding="utf-8") as f:
        page = json.load(f)
    return [v["path"] for c in page["cards"] for v in c.get("views", []) if v.get("kind") == "image"]


class AppFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = self.tmp.name
        self.pics = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()
        self.pics.cleanup()

    def picture(self, name, size=(800, 600), color=(200, 40, 40), **save):
        path = os.path.join(self.pics.name, name)
        Image.new("RGB", size, color).save(path, "JPEG", **save)
        return path

    def test_default_survives_pages_in_passing(self):
        a = run(self.folder, "showcase", "--default")["page_file"]
        with open(a, "rb") as f:
            before = f.read()
        pictures = pictures_of(a)
        for args in (["demo"], ["showcase"], ["demo", "--for", "stick"]):
            b = run(self.folder, *args)["page_file"]
            self.assertNotEqual(a, b)
        # "Restart": the gadget reads the default's file again; it and its pictures are as they were.
        with open(a, "rb") as f:
            self.assertEqual(f.read(), before)
        for p in pictures:
            self.assertTrue(os.path.exists(p), p)

    def test_default_refresh_is_explicit(self):
        first = run(self.folder, "demo", "--default")["page_file"]
        again = run(self.folder, "demo", "--default")["page_file"]
        self.assertEqual(first, again)   # the same file, refreshed in place
        stick = run(self.folder, "demo", "--default", "--for", "stick")["page_file"]
        self.assertNotEqual(first, stick)   # each gadget its own default
        self.assertEqual(len(glob.glob(os.path.join(self.folder, "default-*.json"))), 2)

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_requests_at_once_never_overwrite(self):
        sources = [self.picture(f"src{i}.jpg", color=(i * 20, 255 - i * 20, 90)) for i in range(10)]
        env = dict(os.environ, METAOCHI_PAGES=self.folder)
        procs = [subprocess.Popen([sys.executable, APP, "image", src], env=env, stdout=subprocess.PIPE, text=True)
                 for src in sources]
        outs = [json.loads(p.communicate()[0]) for p in procs]
        pages = [o["page_file"] for o in outs]
        self.assertEqual(len(set(pages)), 10)
        pictures = [pictures_of(p)[0] for p in pages]
        self.assertEqual(len(set(pictures)), 10)
        for i, pic in enumerate(pictures):   # each page shows its own picture
            with Image.open(pic) as im:
                r, g, b = im.convert("RGB").getpixel((5, 5))
            self.assertLess(abs(r - i * 20) + abs(g - (255 - i * 20)), 30, (i, r, g, b))
        self.assertEqual(glob.glob(os.path.join(self.folder, "**", ".*.tmp"), recursive=True), [])

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_picture_profiles(self):
        src = self.picture("wide.jpg", size=(1600, 900))
        cases = [([], (466, 466)), (["--for", "stick"], (135, 240))]
        for extra, size in cases:
            pic = pictures_of(run(self.folder, "image", src, *extra)["page_file"])[0]
            with Image.open(pic) as im:
                self.assertEqual(im.size, size)
                self.assertEqual(im.mode, "RGB")
                self.assertFalse(im.info.get("progressive") or im.info.get("progression"), "baseline")
        titled = pictures_of(run(self.folder, "image", src, "--title", "T", "--for", "stick")["page_file"])[0]
        with Image.open(titled) as im:
            w, h = im.size
        self.assertLessEqual(max(w, h), 240)
        self.assertAlmostEqual(w / h, 16 / 9, delta=0.05)   # whole, not cropped

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_odd_inputs_become_baseline_rgb(self):
        for name, kwargs in [("prog.jpg", {"progressive": True}), ("gray.jpg", {})]:
            path = os.path.join(self.pics.name, name)
            im = Image.new("L" if name == "gray.jpg" else "RGB", (300, 200), 128)
            im.save(path, "JPEG", **kwargs)
            pic = pictures_of(run(self.folder, "image", path)["page_file"])[0]
            with Image.open(pic) as out:
                self.assertEqual(out.mode, "RGB")
                self.assertFalse(out.info.get("progressive") or out.info.get("progression"))

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_oversized_pictures_refused(self):
        big = os.path.join(self.pics.name, "huge.jpg")
        with open(big, "wb") as f:
            f.truncate(21 * 1024 * 1024)
        proc = run(self.folder, "image", big, check=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("over 20 MB", proc.stderr)
        bomb = os.path.join(self.pics.name, "bomb.png")
        Image.new("1", (9000, 9000)).save(bomb)   # 81 Mpx: tiny file, too many pixels
        proc = run(self.folder, "image", bomb, check=False)
        self.assertNotEqual(proc.returncode, 0)
        proc = run(self.folder, "image", os.path.join(self.pics.name, "missing.jpg"), check=False)
        self.assertIn("can't use the picture", proc.stderr)

    def test_cleanup_keeps_what_pages_use(self):
        a = run(self.folder, "showcase", "--default")["page_file"]
        b = run(self.folder, "showcase")["page_file"]
        a_pics, b_pics = pictures_of(a), pictures_of(b)
        old = time.time() - 3 * 24 * 3600
        for f in [b] + a_pics + b_pics:
            os.utime(f, (old, old))
        stray = os.path.join(self.folder, "img", "stray-old.jpg")
        open(stray, "wb").close()
        os.utime(stray, (old, old))
        fresh = os.path.join(self.folder, "img", "being-written.jpg")
        open(fresh, "wb").close()
        run(self.folder, "demo")   # any save cleans up
        self.assertTrue(os.path.exists(a))
        for p in a_pics:
            self.assertTrue(os.path.exists(p), "a default's picture is kept, however old")
        self.assertFalse(os.path.exists(b), "a day-old page in passing goes")
        for p in b_pics:
            self.assertFalse(os.path.exists(p), "and the pictures only it used")
        self.assertFalse(os.path.exists(stray))
        self.assertTrue(os.path.exists(fresh), "a picture a request is still writing stays")


if __name__ == "__main__":
    unittest.main()
