"""Never run the engine that came with the `decomprepair` package.

The package is pinned at an old release, kept for its data classes and the Python the app still imports from it; the
Rust the app runs is the one repair_library.toml names (app/native_library.py builds it and copies it over the
package's own). Until that copy happens (a worktree or checkout just synced, a pin that moved, the minutes a fresh
install spends building) the package loaded its own engine instead, without a word: two builders' `prove_chain` runs
panicked in code the pinned library no longer has, and the families that hit it gave no children. So the package's
loader is told to take the pinned library from wherever it is, and nothing when it isn't built: the package then runs
its Python, which answers the same and panics nowhere.

Standard library only, and it imports neither decomprepair nor anything of the app at import: every process of the app
runs it (decompnet/__init__.py)."""
from __future__ import annotations

import importlib.abc
import sys
from pathlib import Path

MODULE = "decomprepair._rust_core"


def pinned_engine(packaged) -> Path | None:
    """The engine `decomprepair` may load: the pinned library, or the user's own build (DECOMP_REPAIR_ENGINE_LIB), or
    None. `packaged`: the package's own `_find_library`, answered only when there is no pin to compare with."""
    from .app import native_library
    pin = native_library.repair_library_pin()
    if pin is None:
        return packaged()
    installed = native_library.engine_library()  # the override, or the package's copy marked with the pin
    if installed is not None:
        return installed
    built = native_library._repair_library_cache(pin) / native_library._rust_lib_name()
    return built if built.is_file() else None


def patch(module) -> None:
    packaged = module._find_library
    if getattr(packaged, "pinned", False):
        return

    def find():
        return pinned_engine(packaged)
    find.pinned = True
    module._find_library = find


class _Loader(importlib.abc.Loader):
    def __init__(self, loader):
        self.loader = loader

    def create_module(self, spec):
        return self.loader.create_module(spec)

    def exec_module(self, module):
        self.loader.exec_module(module)
        patch(module)

    def __getattr__(self, name):  # get_source and the rest, for whoever asks the module's loader
        return getattr(self.loader, name)


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname != MODULE:
            return None
        for finder in sys.meta_path:
            if finder is self or not hasattr(finder, "find_spec"):
                continue
            spec = finder.find_spec(fullname, path, target)
            if spec is not None and spec.loader is not None:
                spec.loader = _Loader(spec.loader)
                return spec
        return None


def install() -> None:
    if MODULE in sys.modules:
        patch(sys.modules[MODULE])
    elif not any(isinstance(finder, _Finder) for finder in sys.meta_path):
        sys.meta_path.insert(0, _Finder())
