"""The README of an export and a published repository (rom/export_readme.py), and old ones becoming it."""
import json

import pytest

from decompnet import consoles
from decompnet.app import repository_pull_progress, save_readme
from decompnet.rom import export_readme

SHA = "ab" * 20
BUILD = {"title": "CAL SPEED", "platform": "n64", "image": "baserom.z64", "output": "build/game.z64", "sha1": SHA,
         "functions": [{"name": "a", "c": "src/a.c"}, {"name": "b", "c": "src/b.c", "inline_asm": 1}, {"name": "c"}],
         "kept_as_assembly": []}
ROM = {"title": "CAL SPEED", "game_code": "NCLE", "region": "North America", "version": 0, "sha1": SHA,
       "size": 16777216, "crc1": 0xAC16400E, "crc2": 0xCF5D071A}

# As exports wrote it until December 2026, with the save's blocks and the owner's own words in three places.
OLD = """# CAL SPEED (decompilation)

<!-- decompdecomp:details:start -->
- **Game:** CAL SPEED
<!-- decompdecomp:details:end -->
<!-- decompdecomp:progress:start -->
- **Completion:** 1,297 / 1,297 functions (100.0%). 96 set aside, excluded from completion.
<!-- decompdecomp:progress:end -->
<!-- decompdecomp:visuals:start -->
![map](progress/decompdecomp-progress.svg)
<!-- decompdecomp:visuals:end -->

A matching decompilation of CAL SPEED for the Nintendo 64, started with [decompdecomp](https://github.com/RetroReversing/decompdecomp).
0 of 1496 functions are C that compiles to exactly the original code; the rest are still assembly.
`build.py` rebuilds the game from this tree and checks it against your original, byte for byte.

Want to start your own decompilation? Follow [RetroReversing's AI-assisted N64 decompilation guide](https://www.retroreversing.com/ai-assisted-n64-decompilation).

Thanks to a friend who dumped the cartridge.

## Build

1. Put your own copy of the game here as `baserom.z64` (it is in `.gitignore`; never commit it).
2. `python3 build.py` (it uses decompdecomp's period compiler and assembler, so decompdecomp must be installed).

On my machine the build needs 8 GB.

## Layout

| Path | What it is |
| :-- | :-- |
| `src/<segment>/<function>.c` | Decompiled functions, one per file, each matching the original. |
| `asm/nonmatchings/` | Assembly of every function (the target for the decompiled ones). |
| `asm/data/`, `asm/*.s`, `assets/` | Data, start-up code and binary parts, still as assembly or binary. |
| `include/common.h` | Types, structs and prototypes worked out so far. |
| `game.ld` | Places every function and data block at its original address. |
| `build.json`, `build.py` | How each file is built, and the build. |
| `objdiff.json` | Per-function units for [objdiff](https://github.com/encounter/objdiff) (`python3 build.py targets` makes their targets). |

Keep going with any tool: write a function in C under `src/`, add it to `build.json` (see the existing entries),
run `build.py`. When it says *identical*, the function matches. This is the base for ports and mods: once
everything is C, the game can be rebuilt, changed and moved to other platforms.

The game's code and data belong to their rights holder: keep this tree to yourself unless you have the right to
share it.

## Open in decompdecomp

Open this repository with **New project → Open a saved project** and supply your own game copy. The `progress/` folder retains matches, drafts, names, notes, headers and compiler settings. Build files and sources live at the repository root; ROMs and extracted files are excluded by `.gitignore`.

## My tracks

- Fremont
"""


def game(**changes):
    return {**export_readme.named(export_readme.facts(BUILD), consoles.get("n64"), "CAL SPEED", ROM),
            "title": "California Speed", **changes}


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_an_old_page_becomes_the_new_one_and_keeps_the_owners_words(tmp_path, newline):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/README.md").write_text("# How it works")
    old = OLD.replace("\n", newline)
    new = export_readme.refresh(old, game(), tmp_path, names={"CAL SPEED"})
    assert ("\r\n" in new) == (newline == "\r\n") and new.count("\n") == new.count(newline)
    text = new.replace("\r\n", "\n")
    assert text.startswith("# California Speed (decompilation)\n")
    for stale in ("0 of 1496", "keep this tree to yourself", "## Layout", "## Open in decompdecomp", "Keep going with any tool"):
        assert stale not in text
    assert SHA in text and "(docs/README.md)" in text and "NCLE" in text and "MATCHING.md" not in text
    order = [text.index(f"<!-- decompdecomp:{name}:start -->") for name in ("about", "details", "progress", "visuals", "guide")]
    assert order == sorted(order) and "1,297 / 1,297" in text
    owners = text.split("<!-- decompdecomp:guide:end -->")[1]
    assert owners.strip() == ("Thanks to a friend who dumped the cartridge.\n\n## Build\n\nOn my machine the build needs 8 GB."
                              "\n\n## My tracks\n\n- Fremont")
    assert export_readme.refresh(new, game(), tmp_path, names={"CAL SPEED"}) == new


def test_our_words_follow_the_folder_and_nothing_else_changes(tmp_path):
    new = export_readme.refresh(OLD, game(), tmp_path, names={"CAL SPEED"}) + "\nMine.\n"
    (tmp_path / "MATCHING.md").write_text("notes")
    later = export_readme.refresh(new, game(), tmp_path)
    assert "(MATCHING.md)" in later and later.endswith("\nMine.\n")
    renamed = later.replace("# California Speed (decompilation)", "# My favourite racer")
    assert export_readme.refresh(renamed, game(), tmp_path, names={"CAL SPEED"}).startswith("# My favourite racer\n")


@pytest.mark.parametrize("change", [
    lambda text: "# Turok\n\nA page somebody wrote.\n",
    lambda text: text + "<!-- decompdecomp:visuals:end -->\n",
    lambda text: text.replace("the rest are still assembly.", "the rest are still assembly, for now."),
])
def test_a_page_we_cannot_be_sure_of_is_left_alone(tmp_path, change):
    text = change(OLD)
    assert export_readme.refresh(text, game(), tmp_path, names={"CAL SPEED"}) == text


def test_a_block_the_owner_deleted_stays_deleted(tmp_path):
    new = export_readme.refresh(OLD, game(), tmp_path)
    start, end = new.index("<!-- decompdecomp:guide:start -->"), new.index("<!-- decompdecomp:guide:end -->")
    without = new[:start] + new[end + len("<!-- decompdecomp:guide:end -->"):]
    assert "guide:start" not in export_readme.refresh(without, game(), tmp_path)


def test_notes_of_an_older_export_stay_until_the_build_records_them(tmp_path):
    text = OLD + "\n## Notes\n- `f`: kept as assembly, no longer matches\n- `g`: kept as assembly, doesn't compile any more\n"
    assert "- `g`: kept as assembly" in export_readme.refresh(text, game(kept=None), tmp_path)
    assert "## Notes" not in export_readme.refresh(text, game(), tmp_path)
    assert "- `h`: no longer matches" in export_readme.refresh(text, game(kept=[["h", "no longer matches"]]), tmp_path)


@pytest.mark.parametrize("platform", ["n64", "ps1", "ps2", "psp", "gba"])
def test_a_new_export_has_its_page_and_the_first_save_adds_its_counts(tmp_path, platform):
    (tmp_path / "build.json").write_text(json.dumps({**BUILD, "platform": platform}))
    facts = export_readme.read(tmp_path)
    path = tmp_path / "README.md"
    path.write_text(export_readme.page(facts, tmp_path), encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    assert "1 of 3 functions are C" in text and "1 more are C with a few instructions of inline assembly" in text
    assert consoles.get(platform).name in text and "Revision" not in text
    for count in ("one", "two"):
        save_readme._update_root(tmp_path / "progress", "- **Game:** x", f"- {count}", "## Porting progress")
        text = path.read_text(encoding="utf-8")
        assert f"- {count}\n" in text and "functions are C" not in text
        for name in export_readme.BLOCKS:
            assert text.count(f"<!-- decompdecomp:{name}:start -->") == 1
        order = [text.index(f"<!-- decompdecomp:{name}:start -->") for name in export_readme.BLOCKS]
        assert order == sorted(order)


def test_a_compressed_cartridge_names_both_files_and_the_cartridges_checksum(tmp_path):
    build = {**BUILD, "cartridge": {"image": "baserom.cartridge.z64", "sha1": "cd" * 20, "blocks": [{}]}}
    text = export_readme.page(export_readme.facts(build), tmp_path)
    assert "`baserom.cartridge.z64`" in text and "`baserom.z64`" in text and "cd" * 20 in text and SHA not in text


def test_another_tools_build_gets_no_page(tmp_path):
    (tmp_path / "build.json").write_text("{}")
    assert export_readme.read(tmp_path) is None and export_readme.read(tmp_path / "none") is None


def test_a_game_has_its_real_title_unless_the_user_named_it():
    n64 = consoles.get("n64")
    info = {"title": "LEGORacers", "crc1": 0xF478D8B3, "crc2": 0x9716DD6D}
    assert n64.full_title("LEGORacers", info) == "LEGO Racers"
    assert n64.full_title("My racer", info) == "My racer"
    assert n64.full_title("HOMEBREW", {"title": "HOMEBREW", "crc1": 1, "crc2": 2}) == "HOMEBREW"
    assert n64.full_title("HOMEBREW", {"title": "HOMEBREW"}) == "HOMEBREW"


def test_an_almost_finished_game_is_never_100_percent():
    states = [(f"f{n}", "matched", "", 4) for n in range(2319)] + [("last", "attempt", "", 4)]
    text, svg = save_readme.progress_content(states, "n64")
    assert "2,319 / 2,320 functions (99.9%)" in text and "**Left:** 1 function, 1 with an attempt" in text
    assert "100.0%" not in svg
    text, _ = save_readme.progress_content(states[:-1], "n64")
    assert "(100.0%)" in text and "**Left:** none." in text


def test_a_pull_merges_a_page_only_one_computer_has_updated(tmp_path):
    new = export_readme.refresh(OLD, game(), tmp_path, names={"CAL SPEED"})
    theirs = OLD.replace("1,297 / 1,297", "1,200 / 1,297").replace("- Fremont", "- Fremont")
    for ours, incoming in ((new, theirs), (theirs, new)):
        merged = repository_pull_progress._root_readme([OLD, ours, incoming], "- merged")
        assert merged.count("<!-- decompdecomp:guide:start -->") == 1 and "- merged" in merged
        assert "keep this tree to yourself" not in merged and SHA in merged and "- Fremont" in merged
