#!/usr/bin/env python3
"""Tests for the Alice <-> Bob family message system (the built-in example
contacts from contacts.py; real contacts come from contacts.json).

    python3 test_family_messages.py

Uses a temporary store dir, so no real family message is created by testing.
Covers: alias normalisation, greeting de-duplication, leave -> pending ->
take (no delivery) -> mark delivered -> pending empty, unknown member
rejection, and app.py message pages for both gadgets.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "app.py")
FAMILY = os.path.join(HERE, "family_messages.py")


def run_family(env, *args):
    proc = subprocess.run([sys.executable, FAMILY, *args], env=env,
                          capture_output=True, text=True)
    if proc.returncode:
        raise AssertionError(proc.stderr or proc.stdout)
    return json.loads(proc.stdout)


def run_app(folder, *args):
    env = dict(os.environ, METAOCHI_PAGES=folder)
    proc = subprocess.run([sys.executable, APP, *args], env=env,
                          capture_output=True, text=True)
    if proc.returncode:
        raise AssertionError(proc.stderr)
    return json.loads(proc.stdout)


class FamilyMessages(unittest.TestCase):
    def setUp(self):
        self.store = tempfile.TemporaryDirectory()
        self.pages = tempfile.TemporaryDirectory()
        self.env = dict(os.environ, FAMILY_MESSAGES_DIR=self.store.name)

    def tearDown(self):
        self.store.cleanup()
        self.pages.cleanup()

    def test_alice_to_bob_homework_queues_then_delivers(self):
        # Alice's homework message, as in the README example.
        stored = run_family(self.env, "leave", "--from", "Alice", "--to", "Bob",
                            "--text", "Hey Bob, please do your homework")
        self.assertEqual(stored["stored"]["text"],
                         "Hey Bob, this is Alice, please do your homework")
        self.assertEqual(stored["stored"]["status"], "pending")
        self.assertEqual(stored["gadget"], {"for": "stick", "device": "YOUR_STICK_DEVICE_ID"})
        # Pending, then take: taking does NOT deliver.
        self.assertEqual(run_family(self.env, "pending", "--to", "Bob")["count"], 1)
        nxt = run_family(self.env, "take", "--to", "Bob")["next"]
        self.assertEqual(nxt["id"], stored["stored"]["id"])
        self.assertEqual(run_family(self.env, "pending", "--to", "Bob")["count"], 1)
        # Only a confirmed receipt marks it delivered.
        run_family(self.env, "mark", "--id", stored["stored"]["id"])
        self.assertEqual(run_family(self.env, "pending", "--to", "Bob")["count"], 0)

    def test_bobby_alias_and_greeting_not_doubled(self):
        stored = run_family(self.env, "leave", "--from", "Bobby", "--to", "Alice",
                            "--text", "Hey Alice, this is Bob, I finished it")
        self.assertEqual(stored["stored"]["from"], "Bob")
        self.assertEqual(stored["stored"]["text"],
                         "Hey Alice, this is Bob, I finished it")
        self.assertEqual(stored["stored"]["text"].count("this is Bob"), 1)

    def test_unknown_person_is_not_a_participant(self):
        proc = subprocess.run([sys.executable, FAMILY, "leave", "--from", "Alice",
                               "--to", "Carol", "--text", "hi"], env=self.env,
                              capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("known contacts are Alice, Bob", proc.stderr)

    def test_message_pages_both_gadgets(self):
        for sender, recipient, target, text, want in [
            ("Alice", "Bob", "stick", "please do your homework",
             "Hey Bob, this is Alice, please do your homework"),
            ("Bob", "Alice", "round", "I finished it",
             "Hey Alice, this is Bob, I finished it"),
        ]:
            out = run_app(self.pages.name, "message", "--from", sender, "--to", recipient,
                          "--text", text, "--for", target)
            self.assertEqual(out["message_text"], want)
            self.assertEqual(out["for"], target)
            page_file = os.path.join(os.path.expanduser("~"), out["page_file"])
            with open(page_file, encoding="utf-8") as f:
                page = json.load(f)
            self.assertEqual(page["seconds"], 60)
            self.assertEqual(page["cards"][0]["title"], f"Message from {sender}")
            self.assertEqual(page["cards"][0]["views"][0]["text"], want)


if __name__ == "__main__":
    unittest.main()
