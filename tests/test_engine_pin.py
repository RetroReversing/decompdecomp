"""engine_pin.py: `decomprepair` never loads the engine its own (old) package came with."""
import subprocess
import sys
import types

import pytest

from decompnet import engine_pin
from decompnet.app import native_library


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A package with an engine of its own and no mark, and an empty cache of built pins."""
    package, cache = tmp_path / "decomprepair", tmp_path / "cache"
    (package / "bin").mkdir(parents=True)
    (package / "bin" / native_library._rust_lib_name()).write_bytes(b"the package's own")
    cache.mkdir()
    monkeypatch.delenv("DECOMP_REPAIR_ENGINE_LIB", raising=False)
    monkeypatch.setattr(native_library, "use_shipped_rules", lambda: None)
    monkeypatch.setattr(native_library, "package_folder", lambda: package)
    monkeypatch.setattr(native_library, "_repair_library_cache", lambda pin: cache)
    monkeypatch.setattr(native_library, "repair_library_pin", lambda: {"ref": "abc", "url": "u", "sha256": "s"})
    own = package / "bin" / native_library._rust_lib_name()
    module = types.SimpleNamespace(_find_library=lambda: own)
    engine_pin.patch(module)
    return types.SimpleNamespace(package=package, cache=cache, own=own, find=module._find_library)


def test_the_package_engine_is_never_loaded_in_place_of_the_pin(machine):
    assert machine.find() is None  # not built: the package runs its Python


def test_a_built_pin_is_loaded_before_it_is_copied_into_the_package(machine):
    built = machine.cache / native_library._rust_lib_name()
    built.write_bytes(b"pinned")
    assert machine.find() == built


def test_the_installed_pin_is_the_package_file(machine):
    (machine.package / "bin" / native_library.REPAIR_LIBRARY_MARK).write_text("abc\n", encoding="ascii")
    assert machine.find() == machine.own


def test_a_mark_of_another_pin_is_not_the_pin(machine):
    (machine.package / "bin" / native_library.REPAIR_LIBRARY_MARK).write_text("older\n", encoding="ascii")
    assert machine.find() is None


def test_every_process_of_the_app_has_the_package_loader_patched():
    code = ("import decompnet, decomprepair._rust_core as core; "
            "raise SystemExit(0 if getattr(core._find_library, 'pinned', False) else 1)")
    assert subprocess.run([sys.executable, "-c", code], timeout=60).returncode == 0
