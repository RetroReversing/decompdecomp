"""Common mod specs: what people most often ask a mod to do (60 fps, widescreen, skipping the intro), written as the
spec a helper writes a mod from (app/mod_agents.py, docs/MODDING.md), for the user to start from and change.

A spec is a Markdown file: `# Title`, a one-line summary, a line of `---`, then the spec itself. The shared ones are
in `mods/specs/`; a console's own are in `consoles/<id>/mod_specs/`, found by its folder as its guides are. One with
the id (file name) of a shared spec adds a section to it, "On this console": how a frame is paced or a picture is
projected there, which is the console's to know. A console's file with nothing after its `---` says the spec isn't
offered there, and its summary says why (a handheld's screen has one shape).

A spec says what to reach and how to know it is reached, and what is known about where to look on that console. It
names no game's functions: finding them in the project is the helper's work, and the user's to correct.

A project keeps specs of its own too, in the same format, in `_specs/` of its mods folder (no mod's id starts with
"_"): one the user wrote for this game and wants again, or a common one they improved, which then takes the common
one's place in that project (its file has the same id). They may name the game's functions: they are this game's.
"""

from __future__ import annotations

import inspect
import re
from dataclasses import dataclass
from pathlib import Path

from ..network import NetworkError

SHARED = Path(__file__).parent / "specs"
FOLDER = "mod_specs"
PROJECT = "_specs"
PROJECT_SPECS = 100
TEXT_BYTES = 32 * 1024  # as a mod's own spec (store.SPEC_BYTES)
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


def spec_id(title: str) -> str:
    """The id a project's spec gets from its name, so saving under the same name again replaces it."""
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")
    if slug and not slug[0].isalpha():
        slug = f"spec_{slug}"
    slug = slug[:41].rstrip("_")
    if not _ID.fullmatch(slug):
        raise NetworkError("Give the spec a name with at least two letters or digits in it")
    return slug


def project(root: Path) -> dict[str, Spec]:
    """The specs a project keeps, by id; `root` is its mods folder."""
    return {spec_id: spec for spec_id, spec in load(Path(root) / PROJECT).items() if spec.text}


def keep(root: Path, title: str, summary: str, text: str) -> tuple[Spec, bool]:
    """Save a spec in the project under a name, replacing the one it kept under that name: (the spec, whether one
    was replaced)."""
    title = " ".join(str(title).lstrip("#").split())[:80]
    summary = " ".join(str(summary).split())[:200]
    text = str(text).strip()
    if not title:
        raise NetworkError("Give the spec a name, such as \"60 frames per second\"")
    if not text:
        raise NetworkError("There is no spec to save yet: say what the mod should do first")
    if len(text.encode("utf-8")) > TEXT_BYTES:
        raise NetworkError(f"A spec is at most {TEXT_BYTES // 1024} KB")
    spec = Spec(spec_id(title), title, summary, text)
    folder = Path(root) / PROJECT
    kept = project(root)
    if spec.id not in kept and len(kept) >= PROJECT_SPECS:
        raise NetworkError(f"A project keeps at most {PROJECT_SPECS} specs: remove one it no longer needs first")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{spec.id}.md"
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(f"# {title}\n\n{summary}\n\n---\n\n{text}\n", encoding="utf-8")
    temporary.replace(target)
    return spec, spec.id in kept


def forget(root: Path, spec_id: str) -> None:
    if not _ID.fullmatch(str(spec_id)) or not (target := Path(root) / PROJECT / f"{spec_id}.md").is_file():
        raise NetworkError("This project keeps no spec of that name")
    target.unlink()


def offered(console, root: Path) -> list[dict]:
    """What a project's New mod starts from: its own specs first, then the console's common ones it hasn't replaced.
    "own": the project keeps it; "common": the console offers one of that id (so removing an own one brings it back)."""
    common = {spec.id: spec for spec in for_console(console)}
    own = project(root)
    entry = lambda spec, kept: {"id": spec.id, "title": spec.title, "summary": spec.summary, "text": spec.text,  # noqa: E731
                                "own": kept, "common": spec.id in common}
    return ([entry(spec, True) for spec in sorted(own.values(), key=lambda spec: spec.title.lower())]
            + [entry(spec, False) for spec in common.values() if spec.id not in own])
