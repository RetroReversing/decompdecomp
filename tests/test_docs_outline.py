"""What the writer drafts when no fact was kept (app/docs_outline.py): the game's main parts, then the overview."""
import json
from types import SimpleNamespace

import pytest

from decompnet.app import docs_outline, docs_view, docs_writer, written_docs
from decompnet.app.engine import RomNetwork
from tests.test_loading import tiny_game
from tests.test_written_docs import call

FOLDERS = ["audio"] * 9 + ["game/race"] * 10 + ["game/menu"] * 9 + ["libultra"] * 9 + ["odd"] * 2


@pytest.fixture
def known(tmp_path):
    """Named, described functions in folders. Audio's first function is called by every race function."""
    net = RomNetwork(tmp_path / "docs.db", tmp_path)
    tiny_game(net, functions=len(FOLDERS) + 1)
    with net.project_store("game").tx() as db:
        for i, folder in enumerate(FOLDERS):
            calls = json.dumps([[0, 4, 0x100000]]) if folder == "game/race" else "[]"
            db.execute("UPDATE functions SET name=?, description=?, source_folder=?, asm='jr $ra', status='matched', relocs=? WHERE name=?",
                       (f"Do{i}", f"does {i}", folder, calls, f"func_{i}"))
        db.execute("UPDATE functions SET name='func_80012340', asm='jr $ra' WHERE name=?", (f"func_{len(FOLDERS)}",))
    yield net
    net.store.close_readers()
    net.store.conn.close()


def links(folder, most=99):
    return " ".join(f"[[Do{i}]]" for i, name in enumerate(FOLDERS) if name == folder)[:most * 9]


def writer(net, **options):
    agent = net.local_agent("writer")[0]
    docs_writer.bind(net, SimpleNamespace(options={"task": "docs", **options}, slug="game", state="working", label="W"), agent)


def test_the_parts_are_the_folders_a_crowded_one_split_and_the_sdk_left_out(known):
    found = docs_outline.parts(known, "game")
    assert [(part.name, len(part.functions)) for part in found] == [("game/race", 10), ("audio", 9), ("game/menu", 9)]
    assert docs_view.listing(known, "game")["to_draft"] == 4  # and the overview


def test_a_public_decomps_parts_are_its_source_files_folders(known):
    with known.project_store("game").tx() as db:
        db.execute("UPDATE functions SET unit='src/' || COALESCE(source_folder,'x') || '/file', source_folder=NULL, description=NULL")
    known._update_cfg("game", lambda cfg: cfg.update(kind="fork"))
    # (names alone are enough: such a project has few descriptions)
    assert [part.name for part in docs_outline.parts(known, "game")] == ["game/race", "audio", "game/menu"]
    assert "Who calls what isn't recorded" in docs_outline.next_part(known, "game")


def test_a_game_nothing_is_known_about_has_nothing_to_draft(known):
    with known.project_store("game").tx() as db:
        db.execute("UPDATE functions SET name='func_8001' || printf('%04X', id), description=NULL")
    assert docs_outline.left(known, "game") == 0 and docs_outline.parts(known, "game") == []
    with pytest.raises(ValueError, match="nothing to draft"):
        docs_writer.configure(known, "game", {"task": "docs", "draft_pages": True}, 1)


def test_drafting_is_only_what_the_user_asked_for(known):
    with pytest.raises(ValueError, match="tick Draft pages"):
        docs_writer.configure(known, "game", {"task": "docs"}, 1)
    with pytest.raises(ValueError, match="true or false"):
        docs_writer.configure(known, "game", {"task": "docs", "draft_pages": "yes"}, 1)
    assert docs_writer.configure(known, "game", {"task": "docs", "draft_pages": True}, 1)
    assert (docs_writer.left(known, "game"), docs_writer.left(known, "game", True)) == (0, 4)
    plain, drafting = (docs_writer.prompt(known, SimpleNamespace(slug="game", options=options)) for options in ({}, {"draft_pages": True}))
    assert "parts_to_write" not in plain and "parts_to_write" in drafting
    writer(known)
    assert "didn't ask this writer for drafts" in call(known, "writer", "parts_to_write")


def test_the_writer_goes_part_by_part_and_ends_with_the_overview(known):
    writer(known, draft_pages=True)
    first = call(known, "writer", "parts_to_write")
    assert "Next: a page on game/race" in first and "[[Do9]] (matched C): does 9" in first and "Calls into: audio (10)" in first
    # a page that links too little of a part doesn't cover it
    assert "Saved" in call(known, "writer", "write_doc", title="Start", text=links("game/race", 2))
    assert "Next: a page on game/race" in call(known, "writer", "parts_to_write")
    assert "Saved" in call(known, "writer", "write_doc", title="Racing", text=links("game/race"))
    second = call(known, "writer", "parts_to_write")
    assert "on page racing" in second and "Next: a page on audio" in second and "[[Do0]] (matched C, 10 callers)" in second
    # one page may cover two parts, and the user's own count
    written_docs.save(known, "game", "Sound and menus", links("audio") + links("game/menu"))
    last = call(known, "writer", "parts_to_write")
    assert f'title="{docs_outline.OVERVIEW_TITLE}"' in last and docs_writer.left(known, "game", True) == 1
    assert "Saved" in call(known, "writer", "write_doc", title=docs_outline.OVERVIEW_TITLE, text="[[Do0]] and [[page:racing]]")
    assert "Nothing left to draft" in call(known, "writer", "parts_to_write") and docs_writer.left(known, "game", True) == 0


def test_a_drafted_page_the_user_deleted_isnt_asked_for_again(known):
    writer(known, draft_pages=True)
    call(known, "writer", "write_doc", title="Racing", text=links("game/race"))
    call(known, "writer", "write_doc", title=docs_outline.OVERVIEW_TITLE, text="[[Do0]]")
    for page in ("racing", docs_outline.OVERVIEW):
        written_docs.delete(known, "game", page)
    assert docs_outline.left(known, "game") == 2 and "Next: a page on audio" in docs_outline.next_part(known, "game")
