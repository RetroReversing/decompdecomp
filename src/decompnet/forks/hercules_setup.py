"""Ready Hercules' build (forks/herculeskit.py runs this in the project folder): the compilers ultralib's makefile
reads, and libmus, which the repository may not include, from another project that has it."""

import shutil
import sys
from pathlib import Path

PLACES = ("src/libmus/{}", "src/*/libmus/{}", "lib/libmus/src/{}", "lib/*/{}", "src/lib/*/{}")


def libmus(root: Path) -> None:
    out = root / "lib/libmus/src"
    if (out / "player.c").is_file():
        return
    sys.path.insert(0, str(root / "tools/setup"))
    import setup_libmus as repo

    found = {}
    for name, wanted in repo.LIBS["libmus"]["files"].items():
        included = f"{name[:-2]}.inc{name[-2:]}"  # (how some projects name a file another one includes)
        candidates = [p for place in PLACES for file in (name, included)
                      for p in root.parent.glob(f"*/{place.format(file)}")]
        for path in candidates:
            text = path.read_bytes().replace(b"\r\n", b"\n")
            for undo in (lambda t, _n: t, lambda t, n: repo.undo_sdkmod(n, t)):
                try:
                    plain = undo(text, name)
                except Exception:
                    continue
                if repo.digest(plain) == wanted:
                    found[name] = repo.game_edits(name, plain)
                    break
            if name in found:
                break
    missing = [n for n in repo.LIBS["libmus"]["files"] if n not in found]
    if missing:
        raise SystemExit(f"libmus is not in the repository and no project of yours has {missing[0]} "
                         f"({len(missing)} files missing): put libmus 3.14 in {out} with the repository's "
                         "tools/setup/setup_libmus.py, then set up again.")
    out.mkdir(parents=True, exist_ok=True)
    for name, text in found.items():
        (out / name).write_bytes(text)
    print(f"libmus: {len(found)} files from your other projects")


def ultralib(root: Path) -> None:
    """ultralib's makefile takes its compilers from tools/gcc and tools/ido (its own setup downloads them)."""
    toolchains = (root / ".decomp-wtf/toolchain/wibo").resolve().parent
    gcc = root / "ultralib/tools/gcc"
    gcc.mkdir(parents=True, exist_ok=True)
    for name, source in [*((n, n) for n in ("gcc", "cc1", "cccp", "cpp", "as", "ar", "strip", "objcopy")),
                         ("strip-2.7", "strip")]:
        at = gcc / name
        at.unlink(missing_ok=True)
        at.symlink_to(toolchains / "gcc-2.7.2-kmc" / source)
    ido = root / "ultralib/tools/ido"
    if ido.is_symlink():
        ido.unlink()
    elif ido.is_dir():
        shutil.rmtree(ido)
    ido.symlink_to(toolchains / "ido-5.3")


def main() -> int:
    root = Path.cwd()
    libmus(root)
    ultralib(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
