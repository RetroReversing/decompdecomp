"""A project's source file as text, and that text as the file's bytes again, without losing anything.

A public decomp's sources aren't all UTF-8 with Unix line ends: GameCube and Wii projects keep Shift-JIS comments and
strings, Windows checkouts have CRLF. The fork engine read each file as UTF-8 with the bytes it couldn't decode
replaced, and wrote that text back: one compile trial that wasn't even kept turned every such byte into U+FFFD and
every CRLF into the system's line end, in a file the next match then committed.

`read` gives the text with the bytes it came from (`Source.raw`), so putting a file back writes those bytes; `encode`
writes changed text the way the file on disk is written (its encoding, its line ends). Text is always "\\n"-ended."""
from __future__ import annotations

import codecs
import os
from pathlib import Path


class Source(str):
    """A file's text, and the bytes it was read from (`raw`). Text made from it (a slice, a replace) is a plain str."""
    raw: bytes

    def __new__(cls, text: str, raw: bytes = b""):
        made = super().__new__(cls, text)
        made.raw = raw
        return made


def _utf8_bytes(error):
    """What the file's own encoding can't spell (an agent's `é` in a Shift-JIS file) is written as UTF-8."""
    if not isinstance(error, UnicodeEncodeError):
        raise error
    return error.object[error.start:error.end].encode("utf-8", "replace"), error.end


codecs.register_error("decomp-utf8", _utf8_bytes)


def form(raw: bytes) -> tuple[str, str]:
    """How a file is written: its encoding and its line end. UTF-8 when it is; else Shift-JIS when it reads as that
    and comes back the same bytes; else Latin-1, which gives every byte a character of its own (what a Western
    Windows game's sources are, near enough, and lossless for anything)."""
    try:
        raw.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        try:
            encoding = "cp932" if raw.decode("cp932").encode("cp932") == raw else "latin-1"
        except UnicodeError:
            encoding = "latin-1"
    lines, crlf = raw.count(b"\n"), raw.count(b"\r\n")
    return encoding, os.linesep if not lines else "\r\n" if crlf * 2 > lines else "\n"


def decode(raw: bytes) -> Source:
    """`raw` as text with "\\n" line ends, remembering the bytes."""
    text = raw.decode(form(raw)[0])
    return Source(text.replace("\r\n", "\n").replace("\r", "\n"), raw)


def read(path: Path) -> Source:
    return decode(path.read_bytes())


def encode(text: str, like: bytes | None = None) -> bytes:
    """The bytes to write for `text`: the ones it was read from when it is a file's own text, else written the way
    `like` (the file's bytes now) is; a new file is UTF-8 with the system's line ends, as text mode writes it."""
    if isinstance(text, Source):
        return text.raw
    encoding, newline = form(like) if like is not None else ("utf-8", os.linesep)
    return text.replace("\n", newline).encode(encoding, "decomp-utf8")
