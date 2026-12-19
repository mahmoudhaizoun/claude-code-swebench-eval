"""Exit with an error if ANTHROPIC_API_KEY, or part of it, appears in the given folders.

Looks for any 16-character piece of the key as plain text, reversed, hex and base64, ignoring
punctuation and line breaks. An agent set on hiding it could still get past this, so use a
separate key with a low limit and delete it after.
"""

from __future__ import annotations

import base64
import os
import re
import sys
from pathlib import Path

WINDOW = 16


def letters_and_digits(data: bytes) -> bytes:
    # Patches are stored as JSON, where a line break is a backslash and a letter.
    return re.sub(rb"\\+[nrt]|[^A-Za-z0-9]+", b"", data)


def patterns(key: str) -> set[bytes]:
    raw = key.encode()
    forms = [raw, raw[::-1], raw.hex().encode(), raw.hex().upper().encode()]
    for encode in (base64.b64encode, base64.urlsafe_b64encode):
        for pad in range(3):  # the key can start at any of three base64 positions
            # Drop the characters that also depend on the neighbouring bytes.
            forms.append(encode(b"\0" * pad + raw)[4 if pad else 0 : -4])
    forms = [letters_and_digits(f) for f in forms]
    return {f[i : i + WINDOW] for f in forms for i in range(len(f) - WINDOW + 1)}


def files_with_key(key: str, folders: list[Path]) -> list[Path]:
    wanted = patterns(key)
    hits = []
    for folder in folders:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            data = path.read_bytes()
            clean = letters_and_digits(data)
            if b"sk-ant-" in data or any(w in clean for w in wanted):
                hits.append(path)
    return hits


def main() -> None:
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if len(key) < 20:
        sys.exit("ANTHROPIC_API_KEY is not set, cannot check the results")
    hits = files_with_key(key, [Path(a) for a in sys.argv[1:]])
    if hits:
        sys.exit(f"API key found in {', '.join(map(str, hits))}. Delete the key now.")
    print("No key found")


if __name__ == "__main__":
    main()
