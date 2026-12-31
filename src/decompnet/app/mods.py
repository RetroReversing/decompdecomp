"""A project's mods (the Modding tab): `mods/` joined to a project. What the tab shows, the edits it makes, a mod's
export as a zip to share, and the mods built into a native build (docs/MODDING.md).

Works the same in both modes and on every console: a mod names game functions, and every project has those. What
differs is asked of the console, never compared here: whether its recompiler has a mod loader of its own
(`Console.recomp_mods`) and whether its port can play (`Console.port_kit`).

Mods are the user's files in the project's folder (`mods/` of a ROM project, `.decomp-wtf/mods/` of a project in its
own checkout, beside the app's other state there, so a public decomp's tree is left as it was). Which of them a
native build takes is a project setting.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from ..mods import api, common_specs, native, options, store
from ..mods import manifest as manifests
from ..network import IN_BUILD, NetworkError

KEY = "mods-enabled:{}"
EXPORTS = ("recomp", "native")
BUILD = "Build mod"  # the job that builds a mod for the console's recompiler (routes/projects.py p_mods)
building: dict[str, str] = {}  # project -> the Play job that builds it with its mods (routes/projects.py p_play)
_ABOUT = {
    "patch": "replaces", "hook": "runs before", "hook_return": "runs after", "export": "exports",
    "import": "imports", "event": "declares the event", "callback": "listens to",
}


def root(net, proj) -> Path:
    """Where the project's mods are kept."""
    base = Path(proj["root"])
    return base / "mods" if net.is_rom(proj) else base / ".decomp-wtf" / "mods"


def _project(net, slug: str):
    with net.progress.view():  # (reading and editing a mod never waits for a project's synchronization)
        return net.project_row(slug, sync=False)


def enabled(net, proj) -> list[str]:
    """The mods a native build takes, in the order they were turned on (an event calls its callbacks in it)."""
    row = net.project_store(proj["id"]).one("SELECT value FROM settings WHERE key=?", KEY.format(proj["id"]))
    try:
        chosen = json.loads(row["value"]) if row else []
    except ValueError:
        chosen = []
    here = set(store.ids(root(net, proj)))
    return [m for m in chosen if isinstance(m, str) and m in here]


def _set_enabled(net, proj, chosen: list[str]) -> None:
    with net.project_store(proj["id"]).tx() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (KEY.format(proj["id"]), json.dumps(chosen)))


class Game:
    """The project's functions and their C, as native.apply asks for them: read one function at a time."""

    def __init__(self, net, proj):
        from .saves import _source_file

        self.net, self.proj, self.rom = net, proj, net.is_rom(proj)
        rows = net.project_store(proj["id"]).all(
            "SELECT name, unit, status, inline_asm, matched_source IS NOT NULL AS has FROM functions "
            f"WHERE project_id=? AND {IN_BUILD}", proj["id"])
        self.names = {r["name"] for r in rows}
        exact = [r for r in rows if r["status"] == "matched"]
        self.inline_asm = sum(1 for r in exact if r["inline_asm"] > 0)
        self.matched = len(exact) - self.inline_asm  # in C (asm_type.py)
        self.files: dict[str, str] = {}  # function -> the file that would define it
        self.functions: dict[str, str] = {}  # (ROM mode) file -> its function
        if self.rom:
            for r in rows:
                if r["status"] == "matched" and r["has"]:
                    self.files[r["name"]] = _source_file(r["name"])
                    self.functions[self.files[r["name"]]] = r["name"]
        else:
            self.root = Path(proj["root"]).resolve()
            sources = self._unit_sources()
            for r in rows:
                if source := sources.get(r["unit"]):
                    self.files[r["name"]] = source

    def _unit_sources(self) -> dict[str, str]:
        from ..forks.project import ForkError, ForkProject

        try:
            return {u.name: Path(u.source).as_posix() for u in ForkProject(self.root, create_state=False).units() if u.source}
        except (ForkError, OSError, ValueError, TypeError, KeyError, AttributeError):
            return {}  # (a project whose unit list can't be read: its functions are known, their C isn't found)

    def file_of(self, name: str) -> str | None:
        return self.files.get(name)

    def text_of(self, file: str) -> str | None:
        if self.rom:
            row = self.net.project_store(self.proj["id"]).one(
                "SELECT matched_source FROM functions WHERE project_id=? AND name=?", self.proj["id"],
                self.functions.get(file, ""))
            return row["matched_source"] if row and row["matched_source"] else None
        path = (self.root / file).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            return None
        return path.read_text(encoding="utf-8", errors="replace")

    def has_code(self, name: str) -> bool:
        return name in self.names

    def apply(self, mods: list[native.Mod]) -> native.Applied:
        return native.apply(mods, file_of=self.file_of, text_of=self.text_of, has_code=self.has_code)


def _mod(folder: Path, mod_id: str) -> tuple[dict, native.Mod]:
    record = store.read(folder, mod_id)
    return record, native.Mod(mod_id, record["files"]["src"], record["files"]["include"], record["manifest"].options)


def capabilities(net, proj) -> dict:
    """What this project's console and mode offer beyond the checks every project has."""
    console = net.console(proj)
    recomp = console.recomp_mods
    plays = bool(net.is_rom(proj) and console.port_kit is not None and getattr(console.port_kit, "wasm", None))
    return {"recomp": recomp.NAME if recomp is not None and net.is_rom(proj) else None, "play": plays,
            "console": console.name, "build": _builder(net, proj) is not None}


def _builder(net, proj):
    """The console's recompiler's mod build (`Console.recomp_mods` with a `build` and the pinned `TOOLS` it needs),
    or None: no recompiler with a mod loader, a project in its own checkout (its symbols aren't the split's), or a
    computer the tools aren't made for."""
    from .. import toolchains

    recomp = net.console(proj).recomp_mods
    if recomp is None or not net.is_rom(proj) or not callable(getattr(recomp, "build", None)):
        return None
    return recomp if all(toolchains.get(tool).supported for tool in recomp.TOOLS) else None


def status(net, slug: str) -> dict:
    """The tab: every mod with what it does to the game and what stops it, and what this project can do with them."""
    proj = _project(net, slug)
    folder, on = root(net, proj), enabled(net, proj)
    game = Game(net, proj)
    records = {mod_id: _mod(folder, mod_id) for mod_id in store.ids(folder)}
    # One build's worth of checking for the mods that are on (they see each other: conflicts, imports, events), and
    # each of the others checked as if it were turned on beside them.
    checks = {"on": game.apply([records[m][1] for m in on if not records[m][0]["problem"]])}
    out = []
    for mod_id, (record, mod) in records.items():
        manifest = record["manifest"]
        if record["problem"]:
            problems = [record["problem"]]
        elif mod_id in on:
            problems = checks["on"].problems.get(mod_id, [])
        else:
            alone = game.apply([records[m][1] for m in on if not records[m][0]["problem"]] + [mod])
            problems = alone.problems.get(mod_id, [])
        uses = []
        for file, text in sorted(mod.sources.items()):
            for use in api.scan(text)[0]:
                target = use.target or use.function
                uses.append({"kind": use.kind, "about": _ABOUT[use.kind], "function": use.function, "target": target,
                             "mod": use.mod, "file": file, "line": use.line,
                             # a game function the project knows: the tab links it to its function view
                             "known": use.kind in ("patch", "hook", "hook_return") and target in game.names,
                             "has_c": use.kind in ("patch", "hook", "hook_return") and game.file_of(target) is not None})
        written = record["written"]
        out.append({"id": mod_id, "display_name": manifest.display_name or mod_id, "version": manifest.version,
                    # its spec: whether it has one, whether a helper has yet to write the mod from it, and what the
                    # last one to try said
                    "spec": {"has": bool(record["spec"].strip()), "waiting": store.spec_waiting(record),
                             "state": written["state"] if written and not store.spec_waiting(record) else None,
                             "summary": written["summary"] if written else "", "by": written["by"] if written else "",
                             "at": written["at"] if written else 0},
                    "short_description": manifest.short_description, "authors": manifest.authors,
                    "enabled": mod_id in on, "problems": problems, "uses": uses,
                    "options": _options(folder, mod_id, manifest),
                    "files": sum(len(v) for v in record["files"].values())})
    return {"mods": out, "folder": str(folder), "notes": checks["on"].notes,
            "functions": len(game.names), "matched": game.matched, "inline_asm": game.inline_asm,
            **capabilities(net, proj),
            "writing": sorted(_being_written(net, proj)),
            "specs": common_specs.offered(net.console(proj), folder),
            "specs_not_offered": [{"title": s.title, "why": s.summary}
                                  for s in common_specs.not_offered(net.console(proj))]}


def _options(folder: Path, mod_id: str, manifest) -> list[dict]:
    """The mod's options for the page, each with the value a player has now."""
    now = options.values(folder, mod_id, manifest.options)
    return [o.view() | {"value": now[o.id]} for o in manifest.options]


def set_option(net, slug: str, data: dict) -> dict:
    """Keep the player's value of one option ({"id", "option", "value"}; None: the mod's default again). A game that
    is running with its mods reads it within a moment: nothing is built."""
    proj = _project(net, slug)
    folder, mod_id = root(net, proj), str(data.get("id") or "")
    manifest = store.read(folder, mod_id)["manifest"]
    option = next((o for o in manifest.options if o.id == data.get("option")), None)
    if option is None:
        raise NetworkError(f"{mod_id} has no option called {data.get('option')!r}: open the tab again to see the ones it has")
    options.choose(folder, mod_id, option, data.get("value"))
    return {"id": mod_id, "options": _options(folder, mod_id, manifest)}


def option_environment(net, slug: str, out: Path) -> dict[str, str]:
    """What tells the running game its mods' options (mod_options.c): what they declare, written beside the build,
    and the project's file of the player's values, which the game writes too when they change in its menu."""
    proj = _project(net, slug)
    folder = root(net, proj)
    declared = out / "mod-options.txt"
    manifests_ = [(m, store.read(folder, m)["manifest"]) for m in enabled(net, proj)]
    declared.write_text(options.rows([(m, manifest.display_name or m, manifest.options) for m, manifest in manifests_]),
                        encoding="utf-8")
    return {"PORT_MOD_OPTIONS": str(declared), "PORT_MOD_VALUES": str(folder / options.VALUES)}


def _being_written(net, proj) -> set[str]:
    from . import mod_agents

    return mod_agents.being_written(net, proj)


def detail(net, slug: str, mod_id: str) -> dict:
    proj = _project(net, slug)
    record = store.read(root(net, proj), mod_id)
    m = record["manifest"]
    return {"id": mod_id, "problem": record["problem"], "files": record["files"], "enabled": mod_id in enabled(net, proj),
            "spec": record["spec"], "spec_waiting": store.spec_waiting(record), "written": record["written"],
            "options": "\n".join(o.toml() for o in m.options),  # as mod.toml has them, for the tab's box
            "manifest": {"version": m.version, "display_name": m.display_name, "description": m.description,
                         "short_description": m.short_description, "authors": m.authors, "game_id": m.game_id,
                         "minimum_recomp_version": m.minimum_recomp_version, "dependencies": m.dependencies}}


def _texts(value) -> list[str]:
    if isinstance(value, str):
        value = [v.strip() for v in re.split(r"[,\n]", value)]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise NetworkError("Authors and dependencies are lists of names")
    return [v for v in value if v]


def _manifest(mod_id: str, data: dict, game_id: str) -> manifests.Manifest:
    text = lambda key, default="": str(data.get(key) or default).strip()  # noqa: E731
    return manifests.Manifest(
        id=mod_id, version=text("version", "1.0.0"), display_name=text("display_name"), description=text("description"),
        short_description=text("short_description"), authors=_texts(data.get("authors") or []),
        game_id=text("game_id", game_id), minimum_recomp_version=text("minimum_recomp_version", manifests.MINIMUM_RECOMP),
        dependencies=_texts(data.get("dependencies") or []))


def _example(net, proj) -> str:
    """A first hook for a new mod, on a function this project has C for, so its first check and build pass."""
    row = net.project_store(proj["id"]).one(
        f"SELECT name, matched_source FROM functions WHERE project_id=? AND {IN_BUILD} AND status='matched' "
        "AND matched_source IS NOT NULL ORDER BY size DESC LIMIT 1", proj["id"]) if net.is_rom(proj) else None
    if row is None:
        return ""
    from ..forks import csource

    span = csource.find(row["matched_source"], row["name"])
    sig = api.signature(native._head(row["matched_source"], *span)[0]) if span else None
    if sig is None or sig.names is None or sig.variadic:
        return ""
    return (f"/* An example to start from: runs each time the game calls {row['name']}. */\n"
            f'RECOMP_HOOK("{row["name"]}") void on_{row["name"]}({sig.params}) {{\n}}\n')


def create(net, slug: str, data: dict) -> dict:
    proj = _project(net, slug)
    mod_id = str(data.get("id") or "").strip()
    spec = data.get("spec") or ""
    if not isinstance(spec, str):
        raise NetworkError("A mod's spec is text: what the mod should do")
    # (a mod that starts from a spec gets no example hook: a helper writes its C)
    store.create(root(net, proj), _manifest(mod_id, data, slug.replace("-", "_")),
                 "" if spec.strip() else _example(net, proj), spec)
    return {"id": mod_id, "spec_waiting": bool(spec.strip())}


def save(net, slug: str, data: dict) -> dict:
    """Save a mod's details ({"manifest": {...}}), one of its files ({"folder", "name", "text"}) or its spec
    ({"spec": text}; {"again": true} has a helper write the mod from the spec once more)."""
    proj = _project(net, slug)
    folder, mod_id = root(net, proj), str(data.get("id") or "")
    if isinstance(data.get("manifest"), dict):
        store.save_manifest(folder, mod_id, replace(_manifest(mod_id, data["manifest"], ""),
                                                    options=store.read(folder, mod_id)["manifest"].options))
    if "options" in data:
        declare(net, proj, mod_id, data["options"])
    if "spec" in data:
        if not isinstance(data["spec"], str):
            raise NetworkError("A mod's spec is text: what the mod should do")
        store.write_spec(folder, mod_id, data["spec"])
    if data.get("again"):  # a spec a helper gave up on (or finished) waits again as it is
        store.record_spec(folder, mod_id, None)
    if "name" in data:
        if not isinstance(data.get("text"), str):
            raise NetworkError("A file is saved with its text")
        store.write_file(folder, mod_id, str(data.get("folder") or "src"), str(data["name"]), data["text"])
    return {"id": mod_id}


def declare(net, proj, mod_id: str, text) -> None:
    """Set which options the mod has, from their `[[manifest.config_options]]` tables."""
    if not isinstance(text, str):
        raise NetworkError("A mod's options are saved as the text of their [[manifest.config_options]] tables")
    folder = root(net, proj)
    record = store.read(folder, mod_id)
    if record["problem"]:
        raise NetworkError(f"{mod_id}'s options can't be saved until its manifest is fixed: {record['problem']}")
    store.save_manifest(folder, mod_id, replace(record["manifest"], options=manifests.parse_options(text)))


def keep_spec(net, slug: str, data: dict) -> dict:
    """Keep a spec in the project to start mods from again ({"title", "summary", "text"}): the Start from list has
    it from then on. One kept under the same name is replaced, which is how a kept spec is improved."""
    proj = _project(net, slug)
    if not all(isinstance(data.get(key, ""), str) for key in ("title", "summary", "text")):
        raise NetworkError("A spec is kept with its name, a one-line summary and its text")
    spec, replaced = common_specs.keep(root(net, proj), data.get("title", ""), data.get("summary", ""), data.get("text", ""))
    return {"spec": spec.id, "title": spec.title, "replaced": replaced}


def forget_spec(net, slug: str, data: dict) -> dict:
    proj = _project(net, slug)
    common_specs.forget(root(net, proj), str(data.get("spec") or ""))
    return {"spec": str(data["spec"])}


def remove(net, slug: str, data: dict) -> dict:
    proj = _project(net, slug)
    folder, mod_id = root(net, proj), str(data.get("id") or "")
    if "name" in data:
        store.delete_file(folder, mod_id, str(data.get("folder") or "src"), str(data["name"]))
    else:
        store.delete(folder, mod_id)
        _set_enabled(net, proj, [m for m in enabled(net, proj) if m != mod_id])
    return {"id": mod_id}


def enable(net, slug: str, mod_id: str, on: bool) -> dict:
    proj = _project(net, slug)
    store.read(root(net, proj), mod_id)  # (it exists)
    chosen = [m for m in enabled(net, proj) if m != mod_id]
    _set_enabled(net, proj, chosen + [mod_id] if on else chosen)
    return {"id": mod_id, "enabled": on}


def _downloads(name: str, data: bytes, suffix: str = ".zip") -> Path:
    """Exports go to Downloads, as the app's other exports do: the window's page can't save a file itself."""
    directory = Path.home() / "Downloads"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path, n = directory / f"{name}{suffix}", 1
        while path.exists():
            n += 1
            path = directory / f"{name} ({n}){suffix}"
        path.write_bytes(data)
    except OSError as error:
        raise NetworkError(f"Could not save the export in {directory}: {error}. Check that Downloads is writable.") from error
    return path


def _recomp_files(net, proj, manifest) -> tuple[object, dict[str, str]]:
    console = net.console(proj)
    if console.recomp_mods is None or not net.is_rom(proj):
        return manifest, {}
    store_ = net.project_store(proj["id"])
    functions = [{"name": r["name"], "vram": r["vram"], "rom": r["rom_offset"], "size": r["size"] or 0}
                 for r in store_.all(f"SELECT name, vram, rom_offset, size FROM functions WHERE project_id=? AND {IN_BUILD} "
                                     "AND vram IS NOT NULL AND rom_offset IS NOT NULL", proj["id"])]
    data = [{"name": r["name"], "vram": r["address"]} for r in store_.all(
        "SELECT name, address FROM symbols WHERE project_id=? AND kind<>'func'", proj["id"])]
    return console.recomp_mods.files(manifest, net.cfg(proj).get("segments") or [], functions, data)


NATIVE_README = """\
# {name}, built into the decomp

The game's own source with this project's mods applied by decompdecomp (docs/MODDING.md): {mods}.

- `changed/` holds the game's source files the mods change, at their own paths: each function a mod replaces or hooks
  is renamed `mod_original_<name>` there, and a hooked one gets a new function of its old name that calls the hooks.
  Copy them over a checkout of the decomp.
- `mods/` holds the mods' own C, `modding.h` (N64Recomp's mod API as plain C) and, when a mod reads a hooked
  function's result, `mods_runtime.c`, or its own options, `mods_options.c` (each option has its default there; your
  build changes one with `decomp_mod_option_set`). Add the folder's `.c` files to the build and its folder to the include path.

Built this way the game no longer matches its original bytes, and a console build needs code that can move
(decompdecomp's Check shiftability says whether this one's can). Nothing here is the game's original code or data
beyond the decompiled functions listed in `changed/`.
"""


def export(net, slug: str, mod_id: str, kind: str) -> dict:
    """Write a zip to Downloads. "recomp": the mod's source, with what the console's recompiler needs to build it
    (the zip people share, and Import reads). "native": the game's changed source files with every enabled mod, or
    this one alone, applied, for a decomp's own build."""
    if kind not in EXPORTS:
        raise NetworkError("Export a mod as its source (recomp) or as modded game source (native)")
    proj = _project(net, slug)
    folder = root(net, proj)
    record, mod = _mod(folder, mod_id)
    if record["problem"]:
        raise NetworkError(f"{mod_id} can't be exported until its manifest is fixed: {record['problem']}")
    manifest = record["manifest"]
    if kind == "recomp":
        manifest, extra = _recomp_files(net, proj, manifest)
        if extra:
            extra[store.MANIFEST] = manifest.text()
        path = _downloads(f"{mod_id}-{manifest.version}", store.pack(folder, mod_id, extra))
        return {"path": str(path), "kind": kind, "symbols": bool(extra)}
    on = [m for m in enabled(net, proj) if m != mod_id]
    mods = [_mod(folder, m)[1] for m in on] + [mod]
    applied = Game(net, proj).apply(mods)
    if applied.problems:
        first = next(iter(applied.problems.items()))
        raise NetworkError(f"{first[0]} can't be built into the game yet: {first[1][0]}")
    import io
    import zipfile

    out = io.BytesIO()
    mod_files = {native.file_name(m.id, f) for m in mods for f in m.sources} | {native.RUNTIME, native.OPTIONS}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        top = f"{mod_id}-native"
        for name, text in sorted(applied.sources.items()):
            archive.writestr(f"{top}/{'mods' if name in mod_files else 'changed'}/{name}", text)
        for name, text in sorted(applied.headers.items()):
            archive.writestr(f"{top}/mods/{name}", text)
        archive.writestr(f"{top}/README.md", NATIVE_README.format(name=manifest.display_name or mod_id,
                                                                  mods=", ".join(m.id for m in mods)))
    path = _downloads(f"{mod_id}-{manifest.version}-native", out.getvalue())
    return {"path": str(path), "kind": kind, "changed": sorted(n for n in applied.sources if n not in mod_files),
            "notes": applied.notes}


def buildable(net, slug: str, mod_id: str) -> None:
    """Refuse, before a job is started, a build that can't be made: the click gets the sentence at once."""
    proj = _project(net, slug)
    if _builder(net, proj) is None:
        console = net.console(proj)
        raise NetworkError(f"{console.name} mods can't be built for a recompiler's mod loader on this computer yet: "
                           "export the mod's source instead")
    record = store.read(root(net, proj), mod_id)
    if record["problem"]:
        raise NetworkError(f"{mod_id} can't be built until its manifest is fixed: {record['problem']}")
    if not record["files"]["src"]:
        raise NetworkError(f"{mod_id} has no C to build yet: add a file to its src/")


def build(net, slug: str, mod_id: str, log=print) -> dict:
    """Build the mod for the console's recompiler's mod loader (the N64: N64Recomp's `.nrm`) and save it in
    Downloads. The compiler and the recompiler's mod tool are pinned tools, installed here the first time."""
    from .. import toolchains

    buildable(net, slug, mod_id)
    proj = _project(net, slug)
    recomp = _builder(net, proj)
    record, mod = _mod(root(net, proj), mod_id)
    manifest, symbols = _recomp_files(net, proj, record["manifest"])
    tools = {}
    for tool in recomp.TOOLS:
        toolchains.ensure(tool, log)
        tools[tool] = toolchains.binary(tool)
    context = net._context(proj["id"])
    try:
        name, data = recomp.build(manifest, mod.sources, mod.headers, symbols=symbols, tools=tools, log=log,
                                  game_header=context["header"] if context and context["header"] else None)
    except RuntimeError as error:  # (the console's own error for its tools: said to the user as it is)
        raise NetworkError(str(error)) from error
    path = _downloads(Path(name).stem, data, Path(name).suffix)
    log(f"saved {path}")
    return {"path": str(path), "id": mod_id, "recomp": recomp.NAME, "bytes": len(data)}


def checks(net, proj, mod_id: str) -> list[str]:
    """What stops this mod being built into the game beside the mods that are on (the tab's own check)."""
    folder, on = root(net, proj), [m for m in enabled(net, proj) if m != mod_id]
    record, mod = _mod(folder, mod_id)
    if record["problem"]:
        return [record["problem"]]
    others = [_mod(folder, m) for m in on]
    applied = Game(net, proj).apply([m for r, m in others if not r["problem"]] + [mod])
    return applied.problems.get(mod_id, [])


def compiles(net, proj, mod_id: str) -> str | None:
    """Whether the mod's C compiles, as far as this computer can tell without installing anything: "" when it does,
    what the compiler or the recompiler's mod tool said when it doesn't, None when nothing here can compile it (no
    recompiler build for the console, or its tools not installed yet: the tab's Build installs them)."""
    from .. import toolchains

    recomp = _builder(net, proj)
    if recomp is None or any(toolchains.installed(tool) is None for tool in recomp.TOOLS):
        return None
    record, mod = _mod(root(net, proj), mod_id)
    if record["problem"] or not mod.sources:
        return None
    manifest, symbols = _recomp_files(net, proj, record["manifest"])
    context = net._context(proj["id"])
    try:
        recomp.build(manifest, mod.sources, mod.headers, symbols=symbols, log=lambda line: None,
                     tools={tool: toolchains.binary(tool) for tool in recomp.TOOLS},
                     game_header=context["header"] if context and context["header"] else None)
    except RuntimeError as error:
        return str(error)
    return ""


def import_zip(net, slug: str, path: str) -> dict:
    """Add a mod someone shared (the zip Export makes, or a zip of an N64Recomp mod's source folder)."""
    proj = _project(net, slug)
    source = Path(path).expanduser()
    if not source.is_file():
        raise NetworkError(f"There is no file at {source}: choose the mod's zip")
    if source.stat().st_size > store.ZIP_BYTES:
        raise NetworkError(f"A shared mod is a zip of at most {store.ZIP_BYTES // (1024 * 1024)} MB of source")
    return {"id": store.unpack(root(net, proj), source.read_bytes())}


def build_plan(net, slug: str):
    """What the port's build calls to take the project's enabled mods in (port/wasm/build.gather's `mods`): given the
    gathered {file name: C} (and the build's `log`), the files they change and add. Refuses here, before a build is
    started, when no mod is on or one can't be applied: a build is minutes, and a game silently missing a mod is
    worse than a sentence now."""
    from .saves import _source_file

    proj = _project(net, slug)
    folder, on = root(net, proj), enabled(net, proj)
    if not on:
        raise NetworkError("No mod is turned on: turn on the mods to play with in the Modding tab")
    game = Game(net, proj)
    mods = [_mod(folder, m)[1] for m in on]
    if problems := game.apply(mods).problems:
        first = next(iter(problems.items()))
        raise NetworkError(f"{first[0]} can't be built into the game yet: {first[1][0]}")

    def plan(texts: dict[str, str], log=print) -> native.Applied:
        # Against what the build really compiles (the save's files, less what the host provides): a function the
        # database has matched C for may be left out of the port, and then a hook has nothing to wrap.
        applied = native.apply(mods, file_of=lambda name: _source_file(name) if _source_file(name) in texts else None,
                               text_of=texts.get, has_code=game.has_code, host=True)
        if applied.problems:
            first = next(iter(applied.problems.items()))
            raise NetworkError(f"{first[0]} can't be built into this port: {first[1][0]}")
        log(f"building in {len(mods)} mod{'s' if len(mods) != 1 else ''} ({', '.join(m.id for m in mods)}): "
            f"{len(applied.patched)} functions replaced, {len(applied.hooked)} hooked")
        for note in applied.notes:
            log(note)
        return applied

    return plan
