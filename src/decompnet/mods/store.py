"""A project's mods on disk: one folder per mod, named by its id, in the layout of N64Recomp's mod template
(`mod.toml`, `src/*.c`, `include/*.h`), so a folder copied out builds there and one copied in shows up here. Plain
files on purpose: they are the user's own work, to keep in git, edit in their own editor and share.

A mod may have a spec, `spec.md`: what it should do, in the user's words, which a helper writes the mod's C from
(app/mod_agents.py). `spec.json` beside it records the spec the C was last written from, so a spec changed since is
known to be waiting (`spec_waiting`); both travel with the mod.

`pack` and `unpack` are the zip people pass around. It holds only what a mod's author wrote (and, from `pack`'s
`extra`, what the console's recompiler needs to build it, such as reference symbols): no game code or data, which a
mod's C names but never contains.
"""

from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from pathlib import Path

from ..network import NetworkError
from . import manifest as manifests

MANIFEST = "mod.toml"
SPEC = "spec.md"
WRITTEN = "spec.json"
SPEC_BYTES = 32 * 1024
STATES = ("written", "gave_up")
FOLDERS = {"src": (".c",), "include": (".h",)}
FILE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]{0,63}")
FILE_BYTES = 512 * 1024
MOD_FILES = 200
ZIP_BYTES = 8 * 1024 * 1024
STARTER = """\
#include "modding.h"

/* A mod changes the game through N64Recomp's mod API (docs/MODDING.md):

   RECOMP_PATCH ret name(args) {{ ... }}            replaces the game's function `name`
   RECOMP_HOOK("name") void f(args) {{ ... }}       runs as `name` starts, with its arguments
   RECOMP_HOOK_RETURN("name") void f(void) {{ ... }} runs as `name` returns

   Include the game's own header for its types, then write the functions below. */

{example}
"""


def _file(folder: str, name: str) -> str:
    if folder not in FOLDERS:
        raise NetworkError("A mod's files are its C in src/ and its headers in include/")
    if not FILE.fullmatch(name) or not name.endswith(FOLDERS[folder]) or ".." in name:
        raise NetworkError(f"A file in {folder}/ is named with letters, digits, _ . and -, and ends in "
                           f"{' or '.join(FOLDERS[folder])}: {name!r} isn't")
    return name


def path(root: Path, mod_id: str) -> Path:
    """The mod's folder (whether or not it exists), never outside `root`."""
    if not manifests.ID.fullmatch(mod_id or ""):
        raise NetworkError(f"{mod_id!r} isn't a mod's id")
    return Path(root) / mod_id


def ids(root: Path) -> list[str]:
    root = Path(root)
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if manifests.ID.fullmatch(p.name) and (p / MANIFEST).is_file())


def read(root: Path, mod_id: str) -> dict:
    """{"manifest": Manifest, "files": {"src": {name: text}, "include": {name: text}}, "problem": why its manifest
    couldn't be read, or ""}. A mod whose mod.toml someone broke by hand is still listed, with the reason."""
    folder = path(root, mod_id)
    if not (folder / MANIFEST).is_file():
        raise NetworkError(f"This project has no mod called {mod_id}")
    problem = ""
    try:
        manifest = manifests.parse((folder / MANIFEST).read_text(encoding="utf-8", errors="replace"))
        if manifest.id != mod_id:
            problem = f"mod.toml says its id is {manifest.id}, and its folder is {mod_id}: make them the same"
    except NetworkError as error:
        manifest, problem = manifests.Manifest(id=mod_id), str(error)
    files = {}
    for sub, endings in FOLDERS.items():
        files[sub] = {p.name: p.read_text(encoding="utf-8", errors="replace")
                      for p in sorted((folder / sub).glob("*")) if p.is_file() and p.name.endswith(endings)
                      and FILE.fullmatch(p.name) and p.stat().st_size <= FILE_BYTES}
    return {"manifest": manifest, "files": files, "problem": problem, "spec": _spec(folder),
            "written": _written(folder)}


def _spec(folder: Path) -> str:
    target = folder / SPEC
    if not target.is_file() or target.stat().st_size > SPEC_BYTES:
        return ""
    return target.read_text(encoding="utf-8", errors="replace")


def _written(folder: Path) -> dict | None:
    """What a helper last did with the spec: {"spec": the spec it worked from, "state": "written" or "gave_up",
    "summary": what it did or why it stopped, "by", "at", "again": the user asked for another try at it}; None
    when nobody has (or the file isn't one)."""
    try:
        data = json.loads((folder / WRITTEN).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("spec"), str) or data.get("state") not in STATES:
        return None
    return {"spec": data["spec"], "state": data["state"], "summary": str(data.get("summary") or "")[:4000],
            "by": str(data.get("by") or "")[:80], "at": data["at"] if isinstance(data.get("at"), (int, float)) else 0,
            "again": data.get("again") is True}


def spec_waiting(record: dict) -> bool:
    """Whether the mod has a spec nobody has written it from yet (or that changed since somebody did)."""
    spec = record["spec"].strip()
    written = record["written"]
    return bool(spec) and (written is None or written["again"] or written["spec"].strip() != spec)


def write_spec(root: Path, mod_id: str, text: str) -> None:
    folder = path(root, mod_id)
    if not (folder / MANIFEST).is_file():
        raise NetworkError(f"This project has no mod called {mod_id}")
    if len(text.encode("utf-8")) > SPEC_BYTES:
        raise NetworkError(f"A mod's spec is at most {SPEC_BYTES // 1024} KB: say what the mod should do, not how "
                           "every line reads")
    if text.strip():
        _replace(folder / SPEC, text)
    else:
        (folder / SPEC).unlink(missing_ok=True)


def record_spec(root: Path, mod_id: str, state: str | None, summary: str = "", by: str = "", at: float = 0) -> None:
    """Record that a helper wrote the mod from its spec as it is now (or gave up on it). `state` None asks for
    another try: the spec waits again, and what the last helper said is kept for the next one."""
    folder = path(root, mod_id)
    if not (folder / MANIFEST).is_file():
        raise NetworkError(f"This project has no mod called {mod_id}")
    if state is None:
        if (last := _written(folder)) is not None:
            _replace(folder / WRITTEN, json.dumps(last | {"again": True}, indent=1))
        return
    if state not in STATES:
        raise NetworkError("A spec is written or given up on")
    _replace(folder / WRITTEN, json.dumps({"spec": _spec(folder), "state": state, "summary": summary[:4000],
                                           "by": by[:80], "at": at}, indent=1))


def create(root: Path, manifest: manifests.Manifest, example: str = "", spec: str = "") -> Path:
    folder = path(root, manifest.checked().id)
    if folder.exists():
        raise NetworkError(f"This project already has a mod called {manifest.id}: pick another id")
    if len(spec.encode("utf-8")) > SPEC_BYTES:
        raise NetworkError(f"A mod's spec is at most {SPEC_BYTES // 1024} KB")
    (folder / "src").mkdir(parents=True)
    (folder / "include").mkdir()
    (folder / MANIFEST).write_text(manifest.text(), encoding="utf-8")
    (folder / "src" / "main.c").write_text(STARTER.format(example=example.strip() or "/* ... */"), encoding="utf-8")
    if spec.strip():
        (folder / SPEC).write_text(spec, encoding="utf-8")
    return folder


def save_manifest(root: Path, mod_id: str, manifest: manifests.Manifest) -> None:
    if manifest.checked().id != mod_id:
        raise NetworkError("A mod keeps its id: other mods and players' installs know it by it. Make a new mod to rename one.")
    folder = path(root, mod_id)
    if not (folder / MANIFEST).is_file():
        raise NetworkError(f"This project has no mod called {mod_id}")
    _replace(folder / MANIFEST, manifest.text())


def _replace(target: Path, text: str) -> None:
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(target)


def write_file(root: Path, mod_id: str, folder: str, name: str, text: str) -> None:
    mod = path(root, mod_id)
    if not (mod / MANIFEST).is_file():
        raise NetworkError(f"This project has no mod called {mod_id}")
    if len(text.encode("utf-8")) > FILE_BYTES:
        raise NetworkError(f"A mod's file is at most {FILE_BYTES // 1024} KB: split this one")
    target = mod / folder / _file(folder, name)
    if not target.exists() and sum(1 for sub in FOLDERS for _ in (mod / sub).glob("*")) >= MOD_FILES:
        raise NetworkError(f"A mod has at most {MOD_FILES} files")
    target.parent.mkdir(exist_ok=True)
    _replace(target, text)


def delete_file(root: Path, mod_id: str, folder: str, name: str) -> None:
    target = path(root, mod_id) / folder / _file(folder, name)
    if not target.is_file():
        raise NetworkError(f"{mod_id} has no file {folder}/{name}")
    target.unlink()


def delete(root: Path, mod_id: str) -> None:
    folder = path(root, mod_id)
    if not (folder / MANIFEST).is_file():
        raise NetworkError(f"This project has no mod called {mod_id}")
    shutil.rmtree(folder)


def pack(root: Path, mod_id: str, extra: dict[str, str] | None = None) -> bytes:
    """The mod as a zip: its folder, and `extra` files ({path inside the mod: text}) such as a README and the
    reference symbols its recompiler build needs."""
    mod = read(root, mod_id)
    if mod["problem"]:
        raise NetworkError(f"{mod_id} can't be exported until its manifest is fixed: {mod['problem']}")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        extra = dict(extra or {})  # (the export's own manifest, naming the symbols it adds, stands for the folder's)
        archive.writestr(f"{mod_id}/{MANIFEST}",
                         extra.pop(MANIFEST, None) or (path(root, mod_id) / MANIFEST).read_text(encoding="utf-8"))
        for sub, files in mod["files"].items():
            for name, text in files.items():
                archive.writestr(f"{mod_id}/{sub}/{name}", text)
        for name in (SPEC, WRITTEN):  # the spec, and which spec the C was written from: a shared mod can be respecced
            if (path(root, mod_id) / name).is_file() and (name == SPEC or mod["written"] is not None):
                archive.writestr(f"{mod_id}/{name}", (path(root, mod_id) / name).read_text(encoding="utf-8"))
        for name, text in sorted(extra.items()):
            archive.writestr(f"{mod_id}/{name}", text)
    return out.getvalue()


def unpack(root: Path, data: bytes) -> str:
    """Add the mod in a shared zip to the project; returns its id. Only a manifest, C, headers and the spec are taken,
    as text: whatever else the zip holds (a build, symbols for another setup) is left in it."""
    if len(data) > ZIP_BYTES:
        raise NetworkError(f"A shared mod is a zip of at most {ZIP_BYTES // (1024 * 1024)} MB of source")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise NetworkError("That file isn't a zip: a shared mod is the zip Export makes") from None
    with archive:
        names = [i for i in archive.infolist() if not i.is_dir()]
        tomls = [i for i in names if i.filename.split("/")[-1] == MANIFEST and i.filename.count("/") <= 1]
        if len(tomls) != 1:
            raise NetworkError("A shared mod's zip has one mod.toml, at its top or in the mod's folder")
        prefix = tomls[0].filename[:-len(MANIFEST)]
        if tomls[0].file_size > FILE_BYTES:
            raise NetworkError("That zip's mod.toml is too large to be a manifest")
        manifest = manifests.parse(archive.read(tomls[0]).decode("utf-8", errors="replace"))
        folder = path(root, manifest.id)
        if folder.exists():
            raise NetworkError(f"This project already has a mod called {manifest.id}: delete or rename yours first")
        files, spec = [], {}
        for info in names:
            parts = info.filename[len(prefix):].split("/") if info.filename.startswith(prefix) else []
            if len(parts) == 1 and parts[0] in (SPEC, WRITTEN) and info.file_size <= 2 * SPEC_BYTES + 8192:
                spec[parts[0]] = archive.read(info).decode("utf-8", errors="replace")
            if len(parts) == 2 and parts[0] in FOLDERS and FILE.fullmatch(parts[1]) and parts[1].endswith(FOLDERS[parts[0]]):
                if info.file_size > FILE_BYTES or len(files) >= MOD_FILES:
                    raise NetworkError("That zip has more or larger files than a mod's source has")
                files.append((parts[0], parts[1], archive.read(info).decode("utf-8", errors="replace")))
    (folder / "src").mkdir(parents=True)
    (folder / "include").mkdir()
    (folder / MANIFEST).write_text(manifest.text(), encoding="utf-8")
    for sub, name, text in files:
        (folder / sub / name).write_text(text, encoding="utf-8")
    if len(spec.get(SPEC, "").encode("utf-8")) <= SPEC_BYTES and spec.get(SPEC, "").strip():
        (folder / SPEC).write_text(spec[SPEC], encoding="utf-8")
        if WRITTEN in spec:
            (folder / WRITTEN).write_text(spec[WRITTEN], encoding="utf-8")  # (read back checked: `_written`)
    return manifest.id
