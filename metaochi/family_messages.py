#!/usr/bin/env python3
"""Family voice-message store for the Metaochi gadgets.

Participants are configured, never hardcoded (see contacts.py: METAOCHI_CONTACTS,
contacts.json, or the built-in Alice/Bob example). Each contact maps to one
gadget, e.g.:

  Alice -> Metaochi Round, app.py --for round
  Bob   -> Metaochi Stick, app.py --for stick
  (both gadgets accepted small MJV2 sound videos, so a message
   with a stored original audio file is delivered as a sound video, not a
   synthetic TTS reading; text pages remain the fallback if sound is rejected)
  "Available" means the recipient is speaking via their gadget, or their
  gadget is online in device.list. If it is offline, the message stays pending.

Rules this store enforces (the assistant must follow them, not just the code):
  * A message is never claimed delivered until a receipt confirms it:
    gadget delivery needs screen.show_file ok:true, chat delivery needs the
    recipient to have heard / confirmed it in that turn.
  * If the recipient's gadget is offline, the message stays pending.
    Offline is a queue, not a failure and not a delivery.
  * The display text is always one greeting, never doubled:
    "Hey <Recipient>, this is <Sender>, <body>"
    If the body already starts with that greeting, it is kept once.
  * Name aliases are normalised, never guessed into new people:
    aliases come from contacts.py; anything else is an error, rather than
    silently inventing a new participant.
  * A little message with no voice and no content is NOT a family message:
    it is just a gadget-attachment / availability notification. Do not
    store, queue, prompt about, or otherwise process it as a message.
    (leave already refuses empty text: "a message needs some text".)

Usage:
  python3 family_messages.py leave --from Bob --to Alice --text "I finished my book"
  python3 family_messages.py pending --to Alice
  python3 family_messages.py take --to Alice        # peek at the next pending message, does NOT mark it delivered
  python3 family_messages.py mark --id <id>        # mark delivered, only after a confirmed receipt
  python3 family_messages.py list [--to Alice] [--all]

Store: $FAMILY_MESSAGES_DIR/messages.json, default the family/ folder next to
this file. Writes are atomic (temp file + rename), so two messages at once
never share or half-write a file. This store holds transcripts of voice
messages, plus an optional --audio path to the original recording when one
was supplied.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import uuid

from contacts import aliases_map, greeting_names, load_contacts

CONTACTS = load_contacts()
ALIASES = aliases_map(CONTACTS)
PEOPLE = set(CONTACTS)
# Recipient -> gadget target for app.py / device id, or None for chat.
GADGET = {name: {"for": info["for"], "device": info["device"]}
          for name, info in CONTACTS.items()}


def canonical(name):
    key = (name or "").strip().lower()
    if key in ALIASES:
        return ALIASES[key]
    # Title-case a name already in the contacts; anything else is an error,
    # rather than silently inventing a new participant.
    titled = (name or "").strip().title()
    if titled in PEOPLE:
        return titled
    known = ", ".join(sorted(PEOPLE))
    raise SystemExit(f"unknown family member {name!r}: known contacts are {known}")


def clean_body(text):
    body = re.sub(r"\s+", " ", (text or "").strip())
    if not body:
        raise SystemExit("a message needs some text")
    return body


def greeting(sender, recipient, text):
    """One greeting, never doubled. Returns the display text."""
    body = clean_body(text)
    names = "|".join(re.escape(n) for n in greeting_names(CONTACTS))
    # Strip a leading greeting in any alias form, so it is not repeated.
    pattern = re.compile(
        rf"^(hey|hi|hola)\s+({names})\b[,\s]*"
        rf"(this is|soy|es)\s+({names})\b[,\s]*",
        re.IGNORECASE,
    )
    body = pattern.sub("", body).strip()
    # Also strip a bare "Hey Bob," lead-in.
    body = re.sub(rf"^(hey|hi|hola)\s+({names})\b[,\s]*",
                  "", body, flags=re.IGNORECASE).strip()
    if not body:
        raise SystemExit("a message needs some text after its greeting")
    return f"Hey {recipient}, this is {sender}, {body}"


def store_dir():
    folder = os.environ.get("FAMILY_MESSAGES_DIR") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "family")
    os.makedirs(folder, exist_ok=True)
    return folder


def store_path():
    return os.path.join(store_dir(), "messages.json")


def load():
    try:
        with open(store_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save(messages):
    folder = store_dir()
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(messages, f, ensure_ascii=False, indent=2)
        os.replace(tmp, store_path())
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main():
    ap = argparse.ArgumentParser(description="Family voice-message store")
    sub = ap.add_subparsers(dest="cmd", required=True)

    leave = sub.add_parser("leave")
    leave.add_argument("--from", dest="sender", required=True)
    leave.add_argument("--to", dest="recipient", required=True)
    leave.add_argument("--text", required=True)
    leave.add_argument("--audio", default="")

    pending = sub.add_parser("pending")
    pending.add_argument("--to", dest="recipient", required=True)

    take = sub.add_parser("take")
    take.add_argument("--to", dest="recipient", required=True)

    mark = sub.add_parser("mark")
    mark.add_argument("--id", required=True)

    lst = sub.add_parser("list")
    lst.add_argument("--to", dest="recipient", default="")
    lst.add_argument("--all", action="store_true")

    args = ap.parse_args()
    messages = load()

    if args.cmd == "leave":
        sender, recipient = canonical(args.sender), canonical(args.recipient)
        if sender == recipient:
            raise SystemExit("sender and recipient must be different people")
        display = greeting(sender, recipient, args.text)
        msg = {
            "id": f"msg-{dt.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}",
            "from": sender, "to": recipient, "text": display,
            "body": clean_body(args.text),
            "audio": args.audio or None,
            "status": "pending",
            "created": dt.datetime.now().isoformat(timespec="seconds"),
            "delivered": None,
        }
        messages.append(msg)
        save(messages)
        print(json.dumps({"stored": msg, "gadget": GADGET[recipient]}, ensure_ascii=False))
    elif args.cmd in ("pending", "take"):
        recipient = canonical(args.recipient)
        pend = [m for m in messages if m["to"] == recipient and m["status"] == "pending"]
        if args.cmd == "pending":
            print(json.dumps({"to": recipient, "count": len(pend), "pending": pend},
                             ensure_ascii=False))
        else:
            print(json.dumps({"to": recipient, "next": pend[0] if pend else None},
                             ensure_ascii=False))
    elif args.cmd == "mark":
        for m in messages:
            if m["id"] == args.id:
                if m["status"] == "delivered":
                    raise SystemExit(f"{args.id} is already delivered")
                m["status"] = "delivered"
                m["delivered"] = dt.datetime.now().isoformat(timespec="seconds")
                save(messages)
                print(json.dumps({"delivered": m}, ensure_ascii=False))
                return
        raise SystemExit(f"no message {args.id}")
    elif args.cmd == "list":
        out = messages
        if not args.all and args.recipient:
            out = [m for m in messages if m["to"] == canonical(args.recipient)]
        print(json.dumps({"messages": out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
