"""The judge an exported build.py uses on a machine without decompdecomp: decompdecomp's own modules, word for word.

build.json records their source (export.standalone_tools), so a matching-only function is rejudged on every build by
the code that accepted it, never by a copy that could drift. Only what those modules import but the judge never runs
(the app, other consoles' architectures, the instruction diff) is replaced, by the short stand-ins below.
"""
from pathlib import Path

NAME = "judge"

_MODULES = ("candidate_work.py", "elfobj.py", "arch/mips_debug.py", "arch/mips_indirect.py",
            "rom/__init__.py", "rom/link.py", "rom/match.py", "rom/split.py")

_STAND_INS = {
    "__init__.py": "",
    "scoring.py": "",  # (only rom.match.diff, which a build never shows)
    "fastelf.py": "def factory(reader):\n    return reader\n",
    "hostenv.py": "NO_WINDOW = 0\nconsole_python = stop_process_tree = None\n",
    "consoles/__init__.py": ("class _Console:\n    rust_desktop_judge = False\n\n\n"
                             "def get(platform):\n    return _Console\n"),
}

_ARCH = '''from . import mips_debug


class _Mips:
    object_functions = staticmethod(mips_debug.functions)
    object_placeholders = staticmethod(mips_debug.placeholders)


class _Other:
    object_functions = object_placeholders = None


def get(arch):
    return _Mips if arch == "mips" else _Other


def reloc_masks():
    return {masks!r}
'''


_EXPORT = """from __future__ import annotations

from elftools.elf.elffile import ELFFile

from ..candidate_work import elf as candidate_elf
"""


def _export_rules() -> str:
    """The rules `build.py check` records a match by, from export.py."""
    import inspect

    from . import export

    return "\n\n".join([_EXPORT, *(inspect.getsource(rule) for rule in (
        export._needs_entry_only, export._single_definition, export._section_bases))])


def files() -> dict[str, str]:
    """The package's files (path -> source), under the name its modules and export_entry.py import it by."""
    from decomprepair import symbols

    from ..arch import mips

    package = Path(__file__).parents[1]
    out = {name: (package / name).read_text(encoding="utf-8") for name in _MODULES}
    out["rom/symbols.py"] = Path(symbols.__file__).read_text(encoding="utf-8")
    out["rom/export.py"] = _export_rules()
    out["arch/__init__.py"] = _ARCH.replace("{masks!r}", repr({("mips", kind): mask for kind, mask in
                                                             sorted(mips.RELOC_MASKS.items())}))
    return {f"decompnet/{name}": text for name, text in sorted({**out, **_STAND_INS}.items())}


RECIPES = "recipes"
# part["build"] -> the toolchains.py function that makes it. Their Intel releases aren't enough on Apple Silicon:
# GCC 2.7.2's crashes on some C that its native build compiles.
_RECIPES = {"gcc-2.7.2-kmc": "_build_gcc_kmc", "binutils-2.6-kmc": "_build_binutils_kmc",
            "gcc-papermario": "_build_gcc_papermario"}

_RECIPE_STAND_INS = '''"""decompdecomp's own recipes (toolchains.py) for compilers built from their pinned source, word for word."""
from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path


class ToolchainError(RuntimeError):
    pass


class limits:
    @staticmethod
    def capped(argv, *_, **__):
        return argv


_extract = None  # build.py's checked unpacking
'''


def recipe_files() -> dict[str, str]:
    """A module of those recipes and everything of toolchains.py's own that they use."""
    import ast

    from .. import toolchains

    text = Path(toolchains.__file__).read_text(encoding="utf-8")
    defined: dict[str, ast.stmt] = {}
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defined[node.name] = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name):
                    defined[target.id] = node
    wanted, todo = set(), list(_RECIPES.values())
    while todo:
        name = todo.pop()
        if name in wanted or name in ("ToolchainError", "_extract"):
            continue
        wanted.add(name)
        node = defined[name]
        own = {n.arg for n in ast.walk(node) if isinstance(n, ast.arg)}  # a local may share a module name (`binary`)
        if isinstance(node, ast.FunctionDef):
            own |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        todo += [n.id for n in ast.walk(node) if isinstance(n, ast.Name) and n.id in defined and n.id not in own]
    nodes = sorted({id(defined[name]): defined[name] for name in wanted}.values(), key=lambda node: node.lineno)
    parts = [ast.get_source_segment(text, node) for node in nodes]
    builds = "BUILDS = {" + ", ".join(f"{kind!r}: {name}" for kind, name in _RECIPES.items()) + "}\n"
    return {"decompdecomp_recipes.py": "\n\n\n".join([_RECIPE_STAND_INS.rstrip(), *parts, builds])}
