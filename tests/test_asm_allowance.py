"""The user's allowance for a little inline assembly (asm_allowance.py), through every way C gets into a project."""

import json
import shutil
from pathlib import Path

import pytest

from decompnet import asm_allowance, toolchains
from decompnet.app import collab, room_matches, saves
from decompnet.app.engine import RomNetwork
from decompnet.network import NetworkError

from .test_app_engine import CLAMP, DAMAGE
from .test_rom import ROM, built  # noqa: F401  (fixture that builds the demo ROM)

pytestmark = pytest.mark.skipif(toolchains.installed("gcc-2.7.2-kmc") is None or not shutil.which("ld.lld") or not shutil.which("llvm-objcopy"),
                                reason="needs gcc-2.7.2-kmc, ld.lld and llvm-objcopy to build the demo ROM")

NAME = "func_80000808"
# An empty statement prints nothing, so the C still matches; it is assembly all the same.
WITH_ASM = DAMAGE.replace("s32 amount) {", 's32 amount) {\n    __asm__("");')
NOT_ALLOWED = "inline assembly"


def _open(built, where):  # noqa: F811
    where.mkdir(exist_ok=True)
    net = RomNetwork(where / "decomp.db", where)
    return net, net.import_rom(built, confirmed=True, log=lambda *_: None), net.local_agent("tester")[0]


@pytest.fixture
def game(built, tmp_path):  # noqa: F811
    return _open(built, tmp_path / "one")


def _row(net, slug, name=NAME):
    return next(r for r in net.function_map(slug) if r["name"] == name)


def test_off_until_the_user_allows_it_and_then_marked(game):
    net, slug, agent = game
    refused = net.attempt(agent, NAME, WITH_ASM, slug)
    assert not refused["matched"] and NOT_ALLOWED in refused["text"]
    assert net.overview(slug)["inline_asm"] == {"project": False, "functions": 0, "matched": 0}
    assert "INLINE ASM" not in net.claim(agent, slug, NAME)

    asm_allowance.set_allowed(net, slug, True, NAME)
    assert "INLINE ASM" in net.claim(agent, slug, NAME) and "C first" in net.claim(agent, slug, NAME)
    assert net.function_detail(slug, NAME)["inline_asm"]["allowed"] == "function"
    # the same C again: its refusal is no longer the answer
    assert net.attempt(agent, NAME, WITH_ASM, slug)["matched"]
    assert _row(net, slug)["inline_asm"] == 1
    assert net.function_detail(slug, NAME)["inline_asm"]["used"] == 1
    assert net.overview(slug)["inline_asm"] == {"project": False, "functions": 1, "matched": 1}
    report = asm_allowance.report(net, net.project_row(slug))
    assert [(r["name"], r["asm"], r["allowed"]) for r in report["rows"]] == [(NAME, 1, True)]


def test_one_function_only_and_never_more_than_a_little(game):
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True, NAME)
    net.split_function(agent, slug, "func_800007C4", "0x800007D0")
    clamper = net.local_agent("clamper")[0]
    other = CLAMP.replace("hi) {", 'hi) {\n    __asm__("");', 1)
    assert NOT_ALLOWED in net.attempt(clamper, "func_800007D0", other, slug)["text"]
    for bad in ('__asm__(".incbin \\"/etc/passwd\\"");', '__asm__(".word 0");', '__asm__("' + "nop\\n" * 8 + '");'):
        out = net.attempt(agent, NAME, DAMAGE.replace("s32 amount) {", "s32 amount) {\n" + bad), slug)
        assert not out["matched"] and NOT_ALLOWED in out["text"], bad
    asm_allowance.set_allowed(net, slug, True)
    assert net.attempt(clamper, "func_800007D0", other, slug)["matched"]


def test_every_compile_asks_not_only_attempts(game):
    net, slug, agent = game
    proj, fn = net.project_row(slug), net._function(NAME, slug)
    header = net._context(proj["id"], fn["unit"])["header"]
    assert "rejected" in net._compile(proj, header, WITH_ASM, fn).log
    assert "rejected" in net._compile(proj, header + '\n#define WAIT() __asm__("nop")\n',
                                      DAMAGE.replace("s32 amount) {", "s32 amount) {\n    WAIT();"), fn).log
    batch = net._compile_parallel_batch(proj, header, [WITH_ASM, DAMAGE, DAMAGE + "\n"], fn)
    assert batch is None or not (batch[0] and batch[0].ok)
    asm_allowance.set_allowed(net, slug, True, NAME)
    assert net._compile(proj, header, WITH_ASM, fn).ok
    assert "rejected" in net._compile(proj, header, WITH_ASM).log  # (for no function: nobody allowed it)
    with pytest.raises(NetworkError, match=NOT_ALLOWED):
        net.edit_context(agent, slug, "", '#define WAIT() __asm__("nop")', "a delay")


def test_a_compiler_trial_and_its_profile_take_it_too(game):
    net, slug, agent = game
    own = net.cfg(net.project_row(slug))["compiler"]
    trial = lambda: net.try_compiler(agent, slug, NAME, own["toolchain"], " ".join(own["flags"]), WITH_ASM, structured=True)  # noqa: E731
    assert not trial()["exact"] and NOT_ALLOWED in trial()["text"]
    asm_allowance.set_allowed(net, slug, True, NAME)
    assert trial()["exact"]
    other = [f for f in own["flags"] if not f.startswith("-O")] + ["-O1"]
    net._apply_compiler_config(net.project_row(slug), {**net.cfg(net.project_row(slug)), "compiler": {**own, "flags": other}})
    assert not net.attempt(agent, NAME, WITH_ASM, slug)["matched"]
    assert net.apply_function_compiler(slug, NAME, own["toolchain"], own["flags"])["matched"]
    assert _row(net, slug)["inline_asm"] == 1


def test_scores_reported_by_others_cannot_bring_it(game):
    net, slug, agent = game
    fn = net._function(NAME, slug)
    with pytest.raises(NetworkError, match=NOT_ALLOWED):
        net._record(fn, agent, 0, WITH_ASM, 1, matched=True)
    assert net._function(NAME, slug)["status"] == "open"


def test_turning_it_off_keeps_the_match_until_its_c_is_verified_again(game):
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True)
    assert net.attempt(agent, NAME, WITH_ASM, slug)["matched"]
    asm_allowance.set_allowed(net, slug, False)
    assert net._function(NAME, slug)["status"] == "matched" and _row(net, slug)["inline_asm"] == 1
    proj, fn = net.project_row(slug), net._function(NAME, slug)
    header = net._context(proj["id"], fn["unit"])["header"]
    assert not net._compile(proj, header, WITH_ASM, fn).ok
    net.recheck(slug)
    assert net._function(NAME, slug)["status"] == "matched"
    assert not net._verify_saved_match(proj["id"], NAME, fn["matched_source"], agent, False, lambda: None,
                                       previous_source=fn["matched_source"], removed_status="open")
    assert net._function(NAME, slug)["status"] == "open" and _row(net, slug)["inline_asm"] == 0


def test_a_save_brings_the_c_but_not_the_permission(game, built, tmp_path):  # noqa: F811
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True, NAME)
    assert net.attempt(agent, NAME, WITH_ASM, slug)["matched"]
    saves.save(net, slug, tmp_path / "save")
    assert not [p for p in (tmp_path / "save").rglob("*") if p.is_file() and asm_allowance.KEY in p.read_text(errors="ignore")]
    (tmp_path / "two").mkdir()
    fresh = RomNetwork(tmp_path / "two" / "decomp.db", tmp_path / "two")
    said = []
    out = saves.restore(fresh, str(tmp_path / "save"), ROM, log=said.append)
    assert out["matched"] == 0 and out["lost"] == [NAME]
    assert any("inline assembly" in line and NAME in line for line in said)
    assert fresh.overview(out["slug"])["inline_asm"] == {"project": False, "functions": 0, "matched": 0}


def _link(guest, slug):
    link = collab.Link.__new__(collab.Link)
    link.net, link.slug, link.member, link.fork = guest, slug, "client", False
    link.cursor, link.members, link.claims, link.resync = {"e": 5, "a": 5, "v": 0}, [], [], False
    return link


def test_a_room_brings_the_match_only_where_it_is_allowed(game, built, tmp_path):  # noqa: F811
    guest, slug, _ = game
    fn = guest._function(NAME, slug)
    for _ in range(2):
        guest.apply_remote_match(slug, fn["vram"], WITH_ASM, "host.claude")
        guest.apply_remote_best(slug, fn["vram"], 100, WITH_ASM)
    after = guest._function(NAME, slug)
    assert after["status"] == "open" and after["best_source"] != WITH_ASM
    told = guest.project_store(slug).all("SELECT detail FROM events WHERE kind='inline_asm'")
    assert len(told) == 1 and NAME in told[0]["detail"]
    link = _link(guest, slug)
    guest.links = {slug: link}
    asm_allowance.set_allowed(guest, slug, True, NAME)
    assert link.resync  # the next sync asks the host for everything again
    guest.apply_remote_match(slug, fn["vram"], WITH_ASM, "host.claude")
    assert guest._function(NAME, slug)["status"] == "matched" and _row(guest, slug)["inline_asm"] == 1


def test_a_room_members_bundle_is_judged_by_the_hosts_choice(game, built, tmp_path):  # noqa: F811
    host, slug, _ = game
    guest, gslug, agent = _open(built, tmp_path / "guest")
    asm_allowance.set_allowed(guest, gslug, True)
    assert guest.attempt(agent, NAME, WITH_ASM, gslug)["matched"]
    evidence = room_matches.packet(guest, gslug, NAME, WITH_ASM)
    assert asm_allowance.KEY not in json.dumps(evidence)
    remote, _ = host.local_agent("room-client")
    assert not room_matches.verify(host, slug, remote, NAME, WITH_ASM, evidence)["matched"]
    assert host._function(NAME, slug)["status"] == "open"


def test_polishing_adds_none(game):
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True)
    assert net.attempt(agent, NAME, DAMAGE, slug)["matched"]
    net.rename_symbol(agent, slug, NAME, "damage_player")
    assert "damage_player" in net.readability.claim(agent, slug)
    with pytest.raises(NetworkError, match="adds no inline assembly"):
        net.readability.submit(agent, slug, "damage_player", WITH_ASM.replace(NAME, "damage_player"))


def test_the_choice_goes_with_its_project_and_agents_have_no_tool_for_it(game):
    from decompnet.app import tools
    net, slug, _ = game
    pid = net.project_row(slug)["id"]
    asm_allowance.set_allowed(net, slug, True)
    assert asm_allowance.read(net, pid)["project"]
    assert asm_allowance.KEY not in (net.project_row(slug)["config"] or "")
    assert "asm_allowance" not in Path(tools.__file__).read_text(encoding="utf-8")
    net.remove_project(slug)
    assert asm_allowance.read(net, pid) == asm_allowance.OFF


def test_only_the_apps_page_switches_it(game, tmp_path):
    from starlette.testclient import TestClient

    from decompnet.app.server import build

    from .test_app_server import PORT, SECRET, WINDOW
    net, slug, _ = game
    home = tmp_path / "home"
    (home / ".decomp").mkdir(parents=True)
    mcp, _, security, _ = build(net, home / ".decomp", PORT, SECRET)
    app, url = mcp.streamable_http_app(transport_security=security, host="127.0.0.1"), f"http://127.0.0.1:{PORT}"
    page = TestClient(app, base_url=url, headers={**WINDOW, "X-Decomp": "1"})
    body = {"slug": slug, "allow": True, "name": NAME}
    assert TestClient(app, base_url=url).post("/api/inline-asm", json=body).status_code in (401, 403)
    assert asm_allowance.read(net, net.project_row(slug)["id"]) == asm_allowance.OFF
    assert page.post("/api/inline-asm", json={**body, "allow": "yes"}).status_code == 400
    assert page.post("/api/inline-asm", json={**body, "name": "no_such_function"}).status_code >= 400
    assert page.post("/api/inline-asm", json=body).json()["functions"] == 1
    assert page.post("/api/inline-asm", json={"slug": slug, "allow": True}).json()["project"] is True
    assert page.post("/api/inline-asm", json={**body, "allow": False}).json()["functions"] == 0
    assert page.get(f"/api/inline-asm?slug={slug}").json()["project"] is True
