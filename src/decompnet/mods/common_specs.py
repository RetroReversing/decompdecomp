"""Common mod specs: what people most often ask a mod to do (60 fps, widescreen, skipping the intro), written as the
spec a helper writes a mod from (app/mod_agents.py, docs/MODDING.md), for the user to start from and change.

A spec is a Markdown file: `# Title`, a one-line summary, a line of `---`, then the spec itself. The shared ones are
in `mods/specs/`; a console's own are in `consoles/<id>/mod_specs/`, found by its folder as its guides are. One with
the id (file name) of a shared spec adds a section to it, "On this console": how a frame is paced or a picture is
projected there, which is the console's to know. A console's file with nothing after its `---` says the spec isn't
offered there, and its summary says why (a handheld's screen has one shape).

A spec says what to reach and how to know it is reached, and what is known about where to look on that console. It
names no game's functions: finding them in the project is the helper's work, and the user's to correct.
"""

from __future__ import annotations

import inspect
import re
from dataclasses import dataclass
from pathlib import Path

SHARED = Path(__file__).parent / "specs"
FOLDER = "mod_specs"
_ID = re.compile(r"[a-z][a-z0-9_]{1,40}")


@dataclass(frozen=True)
class Spec:
    id: str  # also the id a mod made from it starts with
    title: str
    summary: str
    text: str  # "" when the console's file says the spec isn't offered there


def parse(spec_id: str, text: str) -> Spec | None:
    head, rule, body = text.partition("\n---\n")
    lines = [line.strip() for line in head.strip().splitlines() if line.strip()]
    if not rule or not lines or not lines[0].startswith("# ") or not _ID.fullmatch(spec_id):
        return None
    return Spec(spec_id, lines[0][2:].strip(), " ".join(lines[1:]), body.strip())


def load(folder: Path) -> dict[str, Spec]:
    if not folder.is_dir():
        return {}
    found = (parse(p.stem, p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.md")))
    return {spec.id: spec for spec in found if spec is not None}


def _own(console) -> dict[str, Spec]:
    return load(Path(inspect.getfile(type(console))).parent / FOLDER)


def for_console(console) -> list[Spec]:
    """The specs offered for a console's games: the shared ones, each with what the console adds, and its own."""
    shared, own = load(SHARED), _own(console)
    out = []
    for spec_id in shared.keys() | own.keys():
        base, more = shared.get(spec_id), own.get(spec_id)
        if more is not None and not more.text:
            continue  # (not offered here)
        if base is None:
            out.append(more)
        elif more is None:
            out.append(base)
        else:
            out.append(Spec(spec_id, base.title, base.summary, f"{base.text}\n\n## On the {console.name}\n\n{more.text}"))
    return sorted(out, key=lambda spec: spec.title.lower())


def not_offered(console) -> list[Spec]:
    """The shared specs a console says it has no use for, each with the reason as its summary."""
    return [spec for spec in _own(console).values() if not spec.text]
