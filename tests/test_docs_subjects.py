"""The Docs pages every game has: Audio, Graphics and Collision."""
import json
import re

import pytest

from decompnet import consoles
from decompnet.app import doc_facts, docs_markdown, docs_subjects, docs_view, rom_explorer, written_docs
from decompnet.app.engine import RomNetwork
from tests.test_docs_view import section
from tests.test_loading import tiny_game


@pytest.fixture
def game(tmp_path):
    net = RomNetwork(tmp_path / "docs.db", tmp_path)
    tiny_game(net, functions=9)
    yield net
    net.store.close_readers()
    net.store.conn.close()


def put(net, function, **values):
    proj = net.project_row("game")
    with net.project_store(proj["id"]).tx() as db:
        db.execute(f"UPDATE functions SET {','.join(k + '=?' for k in values)} WHERE name=?", (*values.values(), function))
    net._xrefs.pop(proj["id"], None)


def scanned(monkeypatch, *regions):
    monkeypatch.setattr(rom_explorer, "_source", lambda net, proj: "game.z64")
    monkeypatch.setattr(rom_explorer, "_read", lambda net, proj: {"annotations": {}, "report": {"regions": [
        {"id": str(i), "start": i * 64, "size": 64, "references": [], **region} for i, region in enumerate(regions)]}})


def why(page):
    return {row["name"]: row["why"] for row in section(page, "The game's functions")}


def test_every_project_has_the_three_pages_even_before_anything_is_known(game):
    docs_markdown.refresh(game, "game")
    made = {page["id"]: page["body"] for page in docs_markdown.generated(game, "game")}
    assert {"audio", "graphics", "collision"} <= set(made)
    assert "No audio library has been recognised yet." in made["audio"]
    assert "No function is known to be about collision yet." in made["collision"]
    assert [p["title"] for p in docs_view.listing(game, "game")["pages"]][1:4] == ["Audio", "Graphics", "Collision"]


def test_the_audio_page_has_its_libraries_formats_samples_and_functions(game, monkeypatch):
    monkeypatch.setattr(game, "console", lambda proj: consoles.get("n64"))
    rows = {r["name"]: r["vram"] for r in game.project_store(1).all("SELECT name, vram FROM functions")}
    put(game, "func_0", name="alSynNew", description="Starts a voice.", description_source="sdk")
    put(game, "func_1", relocs=json.dumps([[8, 4, rows["func_0"]]]))
    put(game, "func_2", name="playSFXSound", status="matched")
    put(game, "func_3", source_folder="audio/seq")
    put(game, "func_4", description="Fades the music out.")
    put(game, "func_6", name="Resonance_Bounds", description="Draws the resounding crowd.")
    sample = {"codec": "N64 VADPCM", "rate": 22050, "encoded_size": 90, "offset": 5, "loop": {"start": 0}}
    scanned(monkeypatch, {"kind": "audio", "references": [{"function": "func_5"}], "detected_asset": {
        "kind": "audio", "label": "libmus sample bank", "confidence": "validated", "reason": "The control graph passed.",
        "size": 500, "samples": [sample, sample | {"offset": 9, "loop": None}]}},
        {"kind": "audio", "detected_asset": {"kind": "audio", "label": "libmus sample bank", "confidence": "validated",
                                             "samples": [sample], "size": 100}},
        {"kind": "music sequence", "detected_asset": {"kind": "music sequence", "label": "Songs", "size": 8,
                                                      "samples": [{"codec": "MIDI", "offset": 77}]}},
        *({"kind": "image", "detected_asset": {"kind": "image", "label": "CI8 16×32 texture", "size": 512}} for _ in range(2)),
        {"kind": "3d model", "detected_asset": {"kind": "3d model", "label": "tahoe151.uso", "size": 64}})
    page = docs_view.build(game, "game", "audio")
    assert [(r["library"], r["functions"]) for r in section(page, "Libraries")] == [("libultra", ["alSynNew"])]
    bank, songs = section(page, "Formats")
    assert songs["format"] == "Songs"
    assert (bank["format"], bank["count"], bank["size"], bank["users"]) == ("libmus sample bank", 2, 600, ["func_5"])
    # the sample both banks lead to is one sample
    assert section(page, "Samples") == [{"codec": "N64 VADPCM", "rate": 22050, "count": 2, "looped": 1, "size": 180}]
    assert why(page) == {"func_1": "Calls alSynNew", "playSFXSound": "Its name", "func_3": "Filed in audio/seq",
                         "func_4": "Its description", "func_5": "Uses libmus sample bank"}
    assert {"page": "audio", "title": "Audio", "what": "Calls alSynNew"} in docs_view.documented_in(game, "game", "func_1")["pages"]
    drawn = docs_view.build(game, "game", "graphics")
    assert "Resonance_Bounds" not in why(page) and "Resonance_Bounds" in why(drawn)
    assert section(drawn, "Image sizes") == [{"format": "CI8 texture", "width": 16, "height": 32, "count": 2, "size": 1024}]
    assert {row["format"] for row in section(drawn, "Formats")} == {"CI8 texture", ".uso file"}


def test_a_kept_fact_about_collision_is_on_its_page(game, monkeypatch):
    fact = {"text": "[[func_1]] tests the ball for collision with the net.", "basis_title": "Matched C", "cites": {"func_1": {}}}
    monkeypatch.setattr(doc_facts, "listing", lambda net, slug: [
        fact | {"status": doc_facts.KEPT}, fact | {"status": doc_facts.PROPOSED},
        fact | {"status": doc_facts.KEPT, "text": "[[Collision_x]] adds the score."}])
    [found] = section(docs_view.build(game, "game", "collision"), "What agents found")
    assert found == {"fact": "func_1 tests the ball for collision with the net.", "basis": "Matched C", "functions": ["func_1"]}


def test_a_page_already_written_under_the_name_is_not_replaced(game, monkeypatch):
    with monkeypatch.context() as before:  # (written before decompdecomp made one of that name)
        before.setattr(docs_view, "PAGES", {})
        written_docs.save(game, "game", "Audio", "How [[func_1]] mixes.")
    docs_markdown.refresh(game, "game")
    made = [page["id"] for page in docs_markdown.generated(game, "game")]
    assert "audio" not in made and "graphics" in made
    assert "mixes" in written_docs.agent_read(game, "game", "audio")


@pytest.mark.parametrize("console,audio,graphics,neither", [
    ("n64", ["alSynNew", "n_alInit", "__n_CSPHandleMIDIMsg", "osAiSetFrequency", "naudio"], ["guPerspective", "osViBlack"], ["guRandom", "osVirtualToPhysical", "osSpTaskLoad", "allocate"]),
    ("ps", ["SsInit", "SpuInitHot", "libsnd"], ["GsInitGraph", "libgte"], ["CdInit", "memcpy"]),
    ("ps2", ["sceSdRemoteInit"], ["sceGsResetGraph", "libvu0"], ["sceCdInit", "sceMcOpen"]),
    ("gc", ["AXInit", "AISetStreamPlayState", "DSPInit"], ["GXInit", "VIWaitForRetrace"], ["AIThink", "OSInit", "VIPGuest"]),
    ("nds", ["SND_Init", "NNS_SndInit"], ["G3X_Init", "GX_Init", "NNS_G3dInit"], ["OS_Init", "FS_Init"]),
    ("gba", ["m4aSongNumStart"], ["BgAffineSet"], ["CpuSet"]),
    ("psp", ["sceAudioOutput", "sceSasInit"], ["sceGuInit", "sceDisplaySetMode"], ["sceIoOpen"]),
    ("pc", ["DirectSoundCreate", "AIL_startup"], ["glBegin", "Direct3DCreate8"], ["global_init", "CreateFileA"]),
])
def test_an_sdks_names_say_what_they_are_about(console, audio, graphics, neither):
    subjects = consoles.get(console).sdk_subjects
    for name in (*audio, *graphics, *neither):
        assert bool(re.fullmatch(subjects["audio"], name)) == (name in audio), name
        assert bool(re.fullmatch(subjects["graphics"], name)) == (name in graphics), name


def test_words_of_a_name_not_letters_in_it():
    named = docs_subjects._named
    assert named(docs_subjects.AUDIO, "playSFXSound_2") and named(docs_subjects.GRAPHICS, "Draw__6Sprite")
    assert not named(docs_subjects.AUDIO, "Resound_Musty") and not named(docs_subjects.GRAPHICS, "withdrawn_context")
    assert named(docs_subjects.COLLISION, "ball_hitbox") and not named(docs_subjects.COLLISION, "collect_coin")
