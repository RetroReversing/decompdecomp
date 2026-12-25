"""Which `#include`s untrusted C may have, and which attributes: the check the judge (compiler.check_source), the
project's forks (forkengine) and, mirrored, the gateway (gateway/src/source_rules.rs) share.

A compiler reads whatever file it is told to and quotes it in its diagnostics and its objects, so an include of an
outside file hands that file to whoever sent the C: `#define H "/abs/path"` then `#include H` did, past a check that
only read `#include "..."`. So the rule is the other way round: an include directive is refused unless its operand is
a plain relative name, written out. The cases both implementations must agree on are tests/fixtures/source_rules.json.
"""

from __future__ import annotations

import posixpath
import re
from functools import lru_cache

from . import inline_asm

_SPACE = r"[ \t\f\v\x00]*"
_DIRECTIVE = re.compile(rf"(?m)^\ufeff?{_SPACE}#{_SPACE}(?:include_next|include|import|embed)(?![\w$]){_SPACE}([^\n]*)")
_PROBE = re.compile(r"(?<![\w$])__has_(?:include|include_next|embed)(?![\w$])")
_QUOTED = re.compile(r'"([^"\n]*)"')
_ANGLED = re.compile(r"<([^>\n]*)>")
# Attributes that place or strip a function, however they are spelled or listed: `__attribute__((used, __section__(x)))`
PLACEMENT = re.compile(r"\b(?:__attribute__|__attribute|__declspec)\s*\(\s*\(?(?:[^()]|\((?:[^()]|\([^()]*\))*\))*?"
                       r"\b(?:__)?(?:naked|section|allocate)(?:__)?\b|\[\[[^\]]*?\b(?:__)?(?:naked|section)(?:__)?\b")

NOT_LITERAL = "an include must name a file in quotes, written out (no macro)"
SYSTEM = "system includes are not allowed; everything you need is in context.h"
PROBE = "__has_include is not allowed"


def _outside(path: str, folder: str | None) -> bool:
    """Whether `path` leaves where it may be read from: absolute, or up past the top. `folder`: where the including
    file is inside its project, for a project's own sources, which include each other with `..`."""
    path = path.replace("\\", "/")
    if path.startswith(("/", "~")) or re.match(r"[A-Za-z]:", path):
        return True
    if ".." not in path.split("/"):
        return False
    if folder is None:
        return True
    return posixpath.normpath(posixpath.join(folder, path)).split("/")[0] == ".."


@lru_cache(maxsize=64)  # (a shared header is checked at every compile)
def problems(source: str, *, angled: bool = False, folder: str | None = None) -> tuple[tuple[str, str], ...]:
    """(why, what) for each include in `source` that may not be there. `angled`: `<...>` names are fine (a header, or
    a project's own source), else refused as they are for a submitted function."""
    if not any(mark in source for mark in ("include", "import", "embed", "\\", "??")):
        return ()
    found: dict[tuple[str, str], None] = {}
    # Each way a compiler may read it, and the text as it stands: a line that starts with a directive is checked
    # even where we take it to be inside a comment, so no difference in how quotes are read can hide one.
    for text in (source.replace("\r", "\n"), *inline_asm.readings(source.replace("\r\n", "\n").replace("\r", "\n"))):
        for match in _DIRECTIVE.finditer(text):
            operand = match[1].strip()
            if quoted := _QUOTED.match(operand):
                if _outside(quoted[1], folder):
                    found[f"include path not allowed: {quoted[1]}", quoted[1]] = None
            elif angle := _ANGLED.match(operand):
                if not angled:
                    found[SYSTEM, angle[1]] = None
                elif _outside(angle[1], None):
                    found[f"include path not allowed: {angle[1]}", angle[1]] = None
            else:
                found[NOT_LITERAL, operand] = None
        if _PROBE.search(text) and not angled:
            found[PROBE, ""] = None
    return tuple(found)
