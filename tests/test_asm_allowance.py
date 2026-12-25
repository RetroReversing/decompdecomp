"""The user's allowance for a little inline assembly (asm_allowance.py), through every way C gets into a project."""

import json
import shutil
from pathlib import Path

import pytest

from decompnet import asm_allowance, asm_evidence, toolchains
from decompnet.app import collab, room_matches, saves
from decompnet.app.engine import RomNetwork
from decompnet.network import NetworkError

from .test_app_engine import CLAMP, DAMAGE
from .test_rom import ROM, built  # noqa: F401  (fixture that builds the demo ROM)

pytestmark = pytest.mark.skipif(toolchains.installed("gcc-2.7.2-kmc") is None or not shutil.which("ld.lld") or not shutil.which("llvm-objcopy"),
                                reason="needs gcc-2.7.2-kmc, ld.lld and llvm-objcopy to build the demo ROM")

NAME = "func_80000808"
# Its one `subu` as assembly, as if this compiler had no way to print it; ALMOST is C that is the original everywhere else
WITH_ASM = DAMAGE.replace("    D_8004AE34.hp -= amount;\n    if (D_8004AE34.hp <= 0)", """    {
        s32 hp = D_8004AE34.hp;
        __asm__("subu %0, %0, %1" : "=r"(hp) : "r"(amount), "0"(hp));
        D_8004AE34.hp = hp;
    }
    if (D_8004AE34.hp <= 0)""")
ALMOST = DAMAGE.replace("hp -= amount", "hp ^= amount")
WHY = "the original subtracts here and this compiler never prints that"
EVIDENCE = [{"at": ["0x80000824"], "reason": "never_emitted", "why": WHY}]
# (an empty statement prints nothing, so the C still matches; it is assembly all the same)
EMPTY = DAMAGE.replace("s32 amount) {", 's32 amount) {\n    __asm__("");')
NOT_ALLOWED = "inline assembly"


def _open(built, where):  # noqa: F811
    where.mkdir(exist_ok=True)
    net = RomNetwork(where / "decomp.db", where)
    return net, net.import_rom(built, confirmed=True, log=lambda *_: None), net.local_agent("tester")[0]


@pytest.fixture
def game(built, tmp_path):  # noqa: F811
    return _open(built, tmp_path / "one")


@pytest.fixture(autouse=True)
def few_matches_are_enough(monkeypatch):
    monkeypatch.setattr(asm_evidence, "MATCHED_NEEDED", 0)  # (the demo game has few functions)


def _prove(net, slug, agent, evidence=EVIDENCE):
    """An agent's accepted evidence for NAME, as agents bring it."""
    net.claim(agent, slug, NAME)
    assert not net.attempt(agent, NAME, ALMOST, slug)["matched"]
    return net.needs_inline_asm(agent, NAME, evidence, project=slug)


def _held(net, slug, who, code=WITH_ASM):
    with asm_allowance.submitted_by(who):
        return net.attempt(net.local_agent("tester")[0], NAME, code, slug)


def _row(net, slug, name=NAME):
    return next(r for r in net.function_map(slug) if r["name"] == name)


def test_off_until_the_user_allows_it_and_then_its_own_type(game):
    net, slug, agent = game
    refused = net.attempt(agent, NAME, WITH_ASM, slug)
    assert not refused["matched"] and NOT_ALLOWED in refused["text"]
    assert net.overview(slug)["inline_asm"] == {"project": False, "functions": 0, "matched": 0, "waiting": 0, "held": 0}
    assert "INLINE ASM" not in net.claim(agent, slug, NAME)

    # the switch alone is no licence for an agent
    asm_allowance.set_allowed(net, slug, True, NAME)
    assert "last resort" in net.claim(agent, slug, NAME)
    refused = net.attempt(agent, NAME, WITH_ASM, slug)
    assert not refused["matched"] and "needs_inline_asm" in refused["text"]

    assert "Accepted" in _prove(net, slug, agent)
    assert "exactly these instructions" in net.claim(agent, slug, NAME)
    # the same C again: its refusal is no longer the answer
    before = net.overview(slug)
    assert net.attempt(agent, NAME, WITH_ASM, slug)["matched"]
    assert _row(net, slug)["inline_asm"] == 1 and _row(net, slug)["status"] == "matched"
    page = net.function_detail(slug, NAME)["inline_asm"]
    assert (page["allowed"], page["used"], page["evidence"]["agent"]) == ("function", 1, agent.name)
    after = net.overview(slug)
    assert after["inline_asm"] == {"project": False, "functions": 1, "matched": 1, "waiting": 0, "held": 0}
    # exact, and counted on its own: never among those matched in C
    assert (after["matched"], after["inline_asm_functions"]) == (before["matched"], 1)
    assert after["functions"] == before["functions"] and after["inline_asm_bytes"] == 21 * 4
    report = asm_allowance.report(net, net.project_row(slug))
    assert [(r["name"], r["asm"], r["allowed"]) for r in report["rows"]] == [(NAME, 1, True)]


def test_plain_c_replaces_it_and_never_the_other_way(game):
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True, NAME)
    _prove(net, slug, agent)
    assert net.attempt(agent, NAME, WITH_ASM, slug)["matched"]
    assert "improvement" in asm_allowance.brief(net, net.project_row(slug), net._function(NAME, slug))[0]
    assert net.attempt(agent, NAME, DAMAGE, slug)["matched"]
    fn = net._function(NAME, slug)
    assert (fn["status"], fn["inline_asm"], fn["matched_source"]) == ("matched", 0, DAMAGE)
    assert net.overview(slug)["matched"] == 1 and net.overview(slug)["inline_asm_functions"] == 0
    for who in ("", asm_allowance.YOU, asm_allowance.SAVED):
        assert not _held(net, slug, who)["matched"]
        assert net._function(NAME, slug)["matched_source"] == DAMAGE


def test_the_users_own_c_needs_no_evidence_but_gets_the_type(game):
    net, slug, _ = game
    you = net.local_agent("you")[0]
    assert not net.attempt(you, NAME, WITH_ASM, slug)["matched"]  # (the switch is still the user's to turn on)
    asm_allowance.set_allowed(net, slug, True, NAME)
    assert net.attempt(you, NAME, EMPTY, slug)["matched"]
    assert _row(net, slug)["inline_asm"] == 1 and net.overview(slug)["matched"] == 0


def test_evidence_is_checked_and_not_believed(game):
    net, slug, agent = game
    def refused(items, match):
        with pytest.raises(NetworkError, match=match):
            net.needs_inline_asm(agent, NAME, items, project=slug)
        assert asm_evidence.saved(net._function(NAME, slug)) is None
    one = EVIDENCE[0]
    refused(EVIDENCE, "claim")
    net.claim(agent, slug, NAME)
    refused(EVIDENCE, "no plain C attempt")
    net.attempt(agent, NAME, ALMOST, slug)
    refused([], "as a list")
    refused([{**one, "reason": "I tried everything"}], "Having tried C without success is none")
    refused([{**one, "why": "no"}], "`why`")
    refused([{**one, "at": []}], "exact addresses")
    refused([{**one, "at": ["0x80000822"]}], "no instruction")
    refused([{**one, "at": ["0x80001000"]}], "no instruction")
    refused([{**one, "at": ["0x80000808-0x80000838"]}], "at most")
    refused([{**one, "at": ["+0x0"]}], "beyond these instructions")
    # a function matched in plain C proves that the compiler prints a form
    net.split_function(agent, slug, "func_800007C4", "0x800007D0")
    clamper = net.local_agent("clamper")[0]
    assert net.attempt(clamper, "func_800007D0", CLAMP, slug)["matched"]
    refused([{**one, "at": ["0x80000818"]}], "func_800007D0 matched in plain C and has the same form")
    assert "Accepted" in net.needs_inline_asm(agent, NAME, EVIDENCE, project=slug)


def test_too_few_matches_say_nothing_about_the_compiler(game, monkeypatch):
    net, slug, agent = game
    monkeypatch.setattr(asm_evidence, "MATCHED_NEEDED", 20)
    with pytest.raises(NetworkError, match="at least 20"):
        _prove(net, slug, agent)


def test_a_proven_function_waits_for_the_user(game):
    net, slug, agent = game
    assert "Only the user can allow it" in _prove(net, slug, agent)
    assert net.overview(slug)["inline_asm"]["held"] == 1 and _row(net, slug)["needs_asm"] == 1
    assert net.project_store(slug).one("SELECT COUNT(*) AS n FROM claims")["n"] == 0  # given up
    row = asm_allowance.report(net, net.project_row(slug))["rows"][0]
    assert (row["name"], row["needs"], row["by"], row["allowed"]) == (NAME, 1, agent.name, False)
    evidence = net.function_detail(slug, NAME)["inline_asm"]["evidence"]
    assert evidence["attempt"] == ALMOST and evidence["groups"][0]["at"] == [0x80000824] and evidence["groups"][0]["why"] == WHY
    # nobody is handed it, whoever asks for the next one
    given = []
    while len(given) < 40 and (text := net.claim(net.local_agent(f"other-{len(given)}")[0], slug)):
        given.append(text)
        if "Nothing" in text.splitlines()[0] or "No " in text.splitlines()[0][:12]:
            break
    assert given and not any(NAME in text.splitlines()[0] for text in given)
    # the user gives it back: an ordinary open function again
    net.reopen(NAME, slug)
    assert asm_evidence.saved(net._function(NAME, slug)) is None and _row(net, slug)["status"] == "open"
    assert net.overview(slug)["inline_asm"]["held"] == 0
    refused = net.attempt(agent, NAME, WITH_ASM, slug)
    assert not refused["matched"] and NOT_ALLOWED in refused["text"]


def test_only_what_the_evidence_covers(game):
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True)
    _prove(net, slug, agent)
    for extra in ('__asm__("nop");', '__asm__("");', '__asm__("addu %0, %0, %1" : "=r"(amount) : "r"(amount), "0"(amount));'):
        out = net.attempt(agent, NAME, WITH_ASM.replace("s32 amount) {", "s32 amount) {\n    " + extra), slug)
        assert not out["matched"] and "evidence" in out["text"], extra
    assert net.attempt(agent, NAME, WITH_ASM, slug)["matched"]


def test_one_function_only_and_never_more_than_a_little(game):
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True, NAME)
    net.split_function(agent, slug, "func_800007C4", "0x800007D0")
    you = net.local_agent("you")[0]
    other = CLAMP.replace("hi) {", 'hi) {\n    __asm__("");', 1)
    assert NOT_ALLOWED in net.attempt(you, "func_800007D0", other, slug)["text"]
    net.release(you, "func_800007D0", "on to the other one", slug)
    for bad in ('__asm__(".incbin \\"/etc/passwd\\"");', '__asm__(".word 0");', '__asm__("' + "nop\\n" * 8 + '");'):
        out = net.attempt(you, NAME, DAMAGE.replace("s32 amount) {", "s32 amount) {\n" + bad), slug)
        assert not out["matched"] and NOT_ALLOWED in out["text"], bad
    asm_allowance.set_allowed(net, slug, True)
    net.release(you, NAME, "on to the other one", slug)
    assert net.attempt(you, "func_800007D0", other, slug)["matched"]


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
    assert "rejected" in net._compile(proj, header, WITH_ASM, fn).log
    _prove(net, slug, agent)
    fn = net._function(NAME, slug)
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
    _prove(net, slug, agent)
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
    _prove(net, slug, agent)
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


def _restored(folder, where):
    where.mkdir()
    fresh, said = RomNetwork(where / "decomp.db", where), []
    return fresh, saves.restore(fresh, str(folder), ROM, log=said.append), said


def test_a_save_brings_the_c_but_not_the_permission(game, built, tmp_path):  # noqa: F811
    net, slug, agent = game
    asm_allowance.set_allowed(net, slug, True, NAME)
    _prove(net, slug, agent)
    assert net.attempt(agent, NAME, WITH_ASM, slug)["matched"]
    saves.save(net, slug, tmp_path / "save")
    assert not [p for p in (tmp_path / "save").rglob("*") if p.is_file() and asm_allowance.KEY in p.read_text(errors="ignore")]
    manifest = json.loads((tmp_path / "save" / saves.MANIFEST).read_text())
    assert manifest["functions"][NAME]["inline_asm"] == 1
    fresh, out, said = _restored(tmp_path / "save", tmp_path / "two")
    assert out["matched"] == 0 and out["lost"] == [NAME]
    assert any("inline assembly" in line and NAME in line for line in said)
    summary = fresh.overview(out["slug"])["inline_asm"]
    assert (summary["project"], summary["functions"], summary["matched"]) == (False, 0, 0)


def test_a_save_brings_evidence_that_is_checked_again(game, built, tmp_path):  # noqa: F811
    net, slug, agent = game
    _prove(net, slug, agent)
    saves.save(net, slug, tmp_path / "save")
    fresh, out, _ = _restored(tmp_path / "save", tmp_path / "two")
    kept = asm_evidence.saved(fresh._function(NAME, out["slug"]))
    assert kept["agent"] == agent.name and kept["insns"] == 1 and kept["attempt"] == ALMOST
    assert fresh.overview(out["slug"])["inline_asm"]["held"] == 1
    # what somebody wrote into the saved file by hand is not believed
    path = tmp_path / "save" / saves.MANIFEST
    manifest = json.loads(path.read_text())
    manifest["needs_inline_asm"][0]["evidence"]["groups"][0]["at"] = [0x80000808]
    path.write_text(json.dumps(manifest))
    other, out, _ = _restored(tmp_path / "save", tmp_path / "three")
    assert asm_evidence.saved(other._function(NAME, out["slug"])) is None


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
    _prove(guest, gslug, agent)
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
    # the C editor is the user's own hand; a command-line agent that judges as "you" needs evidence like any other
    tried = {"slug": slug, "name": NAME, "source": EMPTY}
    refused = page.post("/api/try", json=tried).json()
    assert not refused["matched"] and "needs_inline_asm" in refused["text"]
    page.post("/api/release", json={"slug": slug, "name": NAME})
    assert not page.post("/api/try", json={**tried, "holder": "claude-7", "editor": True}).json()["matched"]
    page.post("/api/release", json={"slug": slug, "name": NAME, "holder": "claude-7"})
    assert page.post("/api/try", json={**tried, "editor": True}).json()["matched"]
    assert _row(net, slug)["inline_asm"] == 1
