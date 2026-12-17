#!/usr/bin/env python3
"""Contacts and gadget configuration for Metaochi.

Nothing personal lives in this repo: the people who message each other, and
the gadgets they use, are configured, never hardcoded.

Configuration, in order:
  1. ``METAOCHI_CONTACTS`` environment variable: a JSON object, e.g.
     {"Alice": {"for": "round", "device": "YOUR_ROUND_DEVICE_ID"},
      "Bob":   {"for": "stick", "device": "YOUR_STICK_DEVICE_ID"}}
  2. ``contacts.json`` next to this file (git-ignored; copy
     ``contacts.example.json`` and fill in your own people and device ids).
  3. The built-in example below (Alice on the Round, Bob on the Stick),
     with placeholder device ids — enough for ``demo`` / ``showcase`` and
     the tests, but not for pushing to real gadgets.

Each contact: {"for": "round"|"stick", "device": "<home-link id>",
"aliases": ["..."]} — aliases are extra names that mean the same person
(e.g. a nickname). ``device`` is the gadget's Home Link id, as shown by
``device.list`` / ``device.discover``.
"""

import json
import os

EXAMPLE_CONTACTS = {
    "Alice": {"for": "round", "device": "YOUR_ROUND_DEVICE_ID", "aliases": ["alice"]},
    "Bob": {"for": "stick", "device": "YOUR_STICK_DEVICE_ID", "aliases": ["bob", "bobby"]},
}


def load_contacts():
    """Contacts from env, contacts.json, or the built-in example, in order."""
    raw = os.environ.get("METAOCHI_CONTACTS")
    if raw:
        try:
            data = json.loads(raw)
        except ValueError as e:
            raise SystemExit(f"METAOCHI_CONTACTS is not valid JSON: {e}")
        return _normalise(data)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contacts.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return _normalise(json.load(f))
    return {name: dict(info) for name, info in EXAMPLE_CONTACTS.items()}


def _normalise(data):
    if not isinstance(data, dict) or not data:
        raise SystemExit("contacts must be a non-empty JSON object of name -> {for, device}")
    out = {}
    for name, info in data.items():
        if (not isinstance(info, dict) or info.get("for") not in ("round", "stick")
                or not info.get("device")):
            raise SystemExit(
                f"contact {name!r} needs {{'for': 'round'|'stick', 'device': '<home-link id>'}}")
        out[name] = {"for": info["for"], "device": info["device"],
                     "aliases": [a.lower() for a in info.get("aliases", [])]}
    return out


def aliases_map(contacts):
    """Lowercase name/alias -> canonical contact name, for every contact."""
    m = {}
    for name, info in contacts.items():
        m[name.lower()] = name
        for a in info.get("aliases", []):
            m[a.lower()] = name
    return m


def greeting_names(contacts):
    """Every name and alias, longest first, for stripping a leading greeting."""
    names = set()
    for name, info in contacts.items():
        names.add(name)
        names.update(info.get("aliases", []))
    return sorted(names, key=len, reverse=True)
