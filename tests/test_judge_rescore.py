"""Saved C judged again after a judge fix changed what it accepts (app/judge_rescore.py).

The N64 module judge refused every call into the resident program; with the fix, the saved C of many open functions was
exact, but Autopilot trusts a saved score and never judged it again. The games and objects here are homemade words.
"""
import json
import os
import re
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import __version__, consoles, toolchains
from decompnet.app import constant_recheck, judge_rescore
from decompnet.app.engine import RomNetwork
from decompnet.rom.desktop_judge import RustJudge
from decompnet.rom.verifier_link import USO_VERSION
from tests.test_rom_jump_table import (
    SHF_ALLOC,
    SHF_EXECINSTR,
    SHT_PROGBITS,
    SHT_REL,
    SHT_STRTAB,
    SHT_SYMTAB,
    STB_GLOBAL,
    STT_FUNC,
    _elf,
    _relocations,
    _symbols,
    _words,
)

N64 = consoles.get('n64')
NAME = 'mod_call'
CALLEE = 'func_80002BB0'  # in the resident program: the loader has no record for a call to it
JAL, NOP, JR = 0x0C000000 | 0x2BB0 >> 2, 0x00000000, 0x03E00008
TARGET = _words([JAL, NOP, JR, NOP], '>')


def _object(words):
    text = _words(words, '>')
    symtab, strtab = _symbols('>', [(NAME, 0, len(text), STB_GLOBAL, STT_FUNC, 1), (CALLEE, 0, 0, STB_GLOBAL, 0, 0)])
    return _elf('>', [('.text', SHT_PROGBITS, SHF_ALLOC | SHF_EXECINSTR, 0, text, 0, 0),
                      ('.symtab', SHT_SYMTAB, 0, 0, symtab, 3, 1),
                      ('.strtab', SHT_STRTAB, 0, 0, strtab, 0, 0),
                      ('.rel.text', SHT_REL, 0, 0, _relocations('>', [(0, 4, 2)]), 2, 1)])


OBJECTS = {'exact': _object([0x0C000000, NOP, JR, NOP]), 'other': _object([0x0C000000, NOP, JR, 0x24020001])}


def _meta(start=0, relocs=()):
    return json.dumps({'uso': {'native': True, 'section': 0x40, 'start': start, 'size': 16, 'relocs': list(relocs)}})


def _row(**over):
    return {'name': NAME, 'vram': 0x40, 'rom_offset': 0x40, 'size': 16, 'target': TARGET, 'relocs': '[]',
            'meta': _meta(), **over}


def test_only_a_module_function_with_an_unrecorded_call_is_affected():
    assert N64.judge_fix(_row(), {}) == N64.judge_revision == 1
    assert N64.judge_fix(_row(meta=_meta(relocs=[[0, 4, 7]])), {}) == 0  # the loader has a record for the call
    assert N64.judge_fix(_row(meta='{}'), {}) == 0  # not in a module
    assert N64.judge_fix(_row(target=_words([NOP, NOP, JR, NOP], '>')), {}) == 0  # calls nothing
    assert consoles.get('ps1').judge_revision == 0


@pytest.fixture
def game(tmp_path, monkeypatch):
    net = RomNetwork(tmp_path / 'app.db', tmp_path)
    cfg = {'kind': 'rom', 'platform': 'n64', 'big_endian': True, 'segments': [],
           'compiler': {'toolchain': 'gcc-2.7.2-kmc', 'flags': ['-O2']}}
    with net.store.tx() as db:
        pid = db.execute('INSERT INTO projects(slug,name,arch,root,config) VALUES(?,?,?,?,?)',
                         ('game', 'Game', 'mips', str(tmp_path), json.dumps(cfg))).lastrowid
        db.execute('INSERT INTO context_versions(project_id,version,header,agent_id,message,created_at,unit) '
                   "VALUES(?,1,'',NULL,'',0,'')", (pid,))
    store = net.project_store(pid)

    def add(name, source, score, **over):
        row = _row(**over)
        with store.tx() as db:
            return db.execute(
                'INSERT INTO functions(project_id,name,unit,vram,rom_offset,size,n_insns,target,relocs,meta,asm,'
                "best_source,best_score,status) VALUES(?,?,'',?,?,?,4,?,?,?,'',?,?,'open')",
                (pid, name, row['vram'], row['rom_offset'], row['size'], row['target'], row['relocs'], row['meta'],
                 source, score)).lastrowid
    compiled = []

    def compile_(proj, header, source, fn):
        compiled.append(fn['name'])
        obj = OBJECTS.get(source.split()[0])
        return SimpleNamespace(ok=obj is not None, obj=obj, log='', effective_settings=None, language='c')
    monkeypatch.setattr(net, '_compile', compile_)
    monkeypatch.setattr(net, 'reader', lambda proj, fn: lambda address, size: None)  # (no data to read: it calls only)
    monkeypatch.setattr(toolchains, 'installed', lambda name: tmp_path)

    def row(fid):
        return store.one('SELECT * FROM functions WHERE id=?', fid)
    return SimpleNamespace(net=net, store=store, add=add, row=row, compiled=compiled,
                           proj=lambda: net.project_row('game', sync=False))


def test_exact_saved_c_is_matched_once_and_other_functions_are_left_alone(game):
    exact = game.add(NAME, 'exact', 1)
    elsewhere = game.add('resident', 'exact', 1, meta='{}')
    ids = judge_rescore.pending(game.net, game.proj())
    assert ids == [exact]
    assert judge_rescore.run(game.net, game.proj(), ids) == (1, 0)
    assert game.row(exact)['status'] == 'matched' and game.row(exact)['matched_source']
    assert game.row(elsewhere)['best_score'] == 1 and game.compiled == [NAME]
    assert not game.store.one('SELECT 1 FROM claims')
    assert game.net.cfg(game.proj())[judge_rescore.KEY] == 1
    assert judge_rescore.pending(game.net, game.proj()) == [] and game.compiled == [NAME]


@pytest.mark.parametrize('stored', [1, 5000])
def test_another_score_replaces_the_stored_one_and_keeps_the_source(game, stored):
    fid = game.add(NAME, 'other', stored)
    matched, changed = judge_rescore.run(game.net, game.proj(), judge_rescore.pending(game.net, game.proj()))
    row = game.row(fid)
    assert (matched, changed) == (0, 1) and row['status'] == 'open' and row['best_source'].startswith('other')
    assert 1 < row['best_score'] < 5000
    # a score that went up leaves the C in the history, as a lower-scoring source may now take its place
    assert bool(game.store.one('SELECT 1 FROM attempts WHERE function_id=?', fid)) == (stored == 1)


def test_c_that_no_longer_compiles_keeps_its_score_and_is_not_tried_again(game):
    fid = game.add(NAME, 'broken', 7)
    assert judge_rescore.run(game.net, game.proj(), judge_rescore.pending(game.net, game.proj())) == (0, 0)
    assert game.row(fid)['best_score'] == 7 and judge_rescore.pending(game.net, game.proj()) == []


def test_a_claimed_function_is_left_for_a_later_run(game):
    fid = game.add(NAME, 'exact', 1)
    agent, _ = game.net.local_agent('helper')
    with game.store.tx() as db:
        db.execute('INSERT INTO claims VALUES(?,?,?,?)', (fid, agent.id, 0, 2**40))
    assert judge_rescore.run(game.net, game.proj(), judge_rescore.pending(game.net, game.proj())) == (0, 0)
    assert not game.compiled and game.row(fid)['status'] == 'open'
    assert game.store.one('SELECT agent_id FROM claims')['agent_id'] == agent.id
    with game.store.tx() as db:
        db.execute('DELETE FROM claims')
    assert judge_rescore.run(game.net, game.proj(), judge_rescore.pending(game.net, game.proj())) == (1, 0)


def test_a_stop_resumes_with_the_functions_not_yet_judged(game):
    first = game.add(NAME, 'other', 1)
    second = game.add('mod_second', 'broken', 1, vram=0x80, rom_offset=0x80, meta=_meta(start=0x40))
    ids = judge_rescore.pending(game.net, game.proj())
    assert ids == [first, second]
    judge_rescore.run(game.net, game.proj(), ids, stopped=lambda: bool(game.compiled))
    assert game.compiled == [NAME] and judge_rescore.KEY not in game.net.cfg(game.proj())
    assert judge_rescore.pending(game.net, game.proj()) == [second]


def test_nothing_to_judge_is_noted_once_and_then_costs_a_settings_read(game, monkeypatch):
    game.add('resident', 'exact', 1, meta='{}')
    assert judge_rescore.pending(game.net, game.proj()) == []
    assert game.net.cfg(game.proj())[judge_rescore.KEY] == 1
    monkeypatch.setattr(type(N64), 'judge_fix', lambda *a: pytest.fail('looked at the functions again'))
    assert judge_rescore.pending(game.net, game.proj()) == []


def test_autopilot_and_check_again_judge_saved_c_first(game):
    fid = game.add(NAME, 'exact', 1)
    state = {'state': 'running', 'stop': threading.Event(), '_foreground': threading.Event(), 'matched': 0, 'total': 0,
             'tried': 0, 'near': 0}
    game.net.autopilots['game'] = state
    game.net._autopilot_rejudge(game.proj(), state)
    assert game.row(fid)['status'] == 'matched'
    assert state['matched'] == 1 and (state['rejudge_total'], state['rejudge_done']) == (1, 1)

    again = game.add('mod_again', 'broken', 1, vram=0x80, rom_offset=0x80, meta=_meta(start=0x40))
    # (checked by this version already: what a new judge fix needs still runs)
    game.net._update_cfg('game', lambda cfg: (cfg.pop(judge_rescore.KEY),
                                              cfg.update(checked=__version__, constants_checked=constant_recheck.REVISION)))
    game.compiled.clear()
    game.net.recheck('game', log=lambda line: None, only_if_updated=True)
    assert game.compiled == ['mod_again'] and game.row(again)['best_score'] == 1


def test_a_whole_autopilot_run_judges_saved_c_before_anything_else(game):
    fid = game.add(NAME, 'exact', 1)
    state = {'state': 'running', 'stop': threading.Event(), '_foreground': threading.Event(), 'matched': 0, 'total': 0,
             'tried': 0, 'near': 0}
    game.net.autopilots['game'] = state
    game.net._autopilot_work('game', [], state, 1, None)
    assert game.row(fid)['status'] == 'matched' and state['state'] == 'done' and state['matched'] == 1
    assert game.net.cfg(game.proj())['autopilot']['rejudge_matched'] == 1


def _gateway(tmp_path, version):
    """A stand-in gateway whose overlay judge refuses everything, as one from before a judge fix refuses this call.
    `version` None: from before it could say which overlay rules it has."""
    if os.name == 'nt':
        pytest.skip('the stand-in gateway is a script')
    says = {'error': 'unknown desktop judge operation'} if version is None else {'result': version}
    program = tmp_path / f'gateway-{version}'
    program.write_text(f"""#!{sys.executable}
import json, sys
for line in sys.stdin:
    action = json.loads(line)['action']
    reply = {{'result': 5}} if action == 'ping' else {says!r} if action == 'uso_version' else (
        {{'result': {{'problems': ['the stand-in refuses'], 'seen': action}}}})
    print(json.dumps(reply), flush=True)
""")
    program.chmod(0o755)
    return program


@pytest.mark.parametrize('version', [None, USO_VERSION - 1])
def test_an_older_gateway_does_not_use_up_the_recheck(game, tmp_path, monkeypatch, version):
    """A source install without its own build runs a published gateway, which can have older module rules."""
    monkeypatch.setenv('DECOMP_MCP_GATEWAY', str(_gateway(tmp_path, version)))
    fid = game.add(NAME, 'exact', 1)
    assert judge_rescore.run(game.net, game.proj(), judge_rescore.pending(game.net, game.proj())) == (1, 0)
    assert game.row(fid)['status'] == 'matched'


@pytest.mark.parametrize('version', [None, USO_VERSION])
def test_only_module_verdicts_are_kept_from_an_older_gateway(tmp_path, version):
    judge = RustJudge(_gateway(tmp_path, version))
    try:
        link = judge.link_overlay(OBJECTS['exact'], NAME, TARGET, {})
        batch = judge._exchange('judge_mips_batch', {'overlay': {}})
        rom = judge._exchange('judge_mips_batch', {'overlay': None})
        assert rom['seen'] == 'judge_mips_batch' and judge.available  # all other judging stays in Rust
        if version is None:
            assert link is None and batch is None
        else:
            assert link.problems == ['the stand-in refuses'] and batch['seen'] == 'judge_mips_batch'
    finally:
        judge.close()


def test_the_rust_and_python_module_rules_have_one_version():
    rust = (Path(__file__).parents[1] / 'gateway/src/mips_uso.rs').read_text()
    assert int(re.search(r'pub const VERSION: u64 = (\d+);', rust)[1]) == USO_VERSION
