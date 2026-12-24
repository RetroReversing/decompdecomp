"""A matched function's later exact source replaces the saved one; a source that isn't exact never does.

The previous matching source stays among the function's attempts, and polishing keeps working on top of it."""
from pathlib import Path

import pytest

from decompnet import toolchains
from decompnet.app.engine import RomNetwork as Network
from decompnet.compiler import CompileResult
from decompnet.elfobj import FunctionObj
from decompnet.network import NetworkError

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def judged(tmp_path, monkeypatch):
    net = Network(tmp_path / 'test.db', tmp_path)
    target = FunctionObj('f', 'mips', True, bytes.fromhex('03e0000800000000'), [])
    with net.store.tx() as db:
        db.execute("INSERT INTO projects(id,slug,name,arch,root,config) VALUES(1,'game','Game','mips','.', '{\"kind\":\"rom\"}')")
        db.execute("INSERT INTO context_versions(project_id,version,header,message,created_at,unit) VALUES(1,1,'','initial',0,'')")
        db.execute("INSERT INTO functions(id,project_id,name,size,n_insns,target,relocs,unit) VALUES(1,1,'f',8,2,?,'[]','')", (target.code,))
    agent = net.authenticate(net.register_agent('alice', 'test'))
    net._attempt_compilation = lambda *a: CompileResult(True, b'object', '')
    verdict = [True]
    net._evaluate = lambda *a: (target, verdict[0], [])
    net._target_obj = lambda *a: target
    net._candidate_checks = lambda *a: {'linked_bytes': {'exact': verdict[0]}}
    monkeypatch.setattr('decompnet.source_lines.mismatches', lambda *a, **kw: {'available': False})
    return net, agent, verdict


def row(net):
    return net.store.one('SELECT * FROM functions WHERE id=1')


FIRST = 'void f(void) { int x = 0; (void)x; }'
CLEAN = 'void f(void) {}'


def test_a_second_exact_source_replaces_the_first_and_the_first_stays_in_history(judged):
    net, agent, _ = judged
    assert net.attempt(agent, 'f', FIRST, 'game')['new_match']
    before = row(net)
    result = net.attempt(agent, 'f', CLEAN, 'game')
    assert result['matched'] and result['exact'] and result['replaced'] and not result['new_match']
    now = row(net)
    assert now['status'] == 'matched' and now['matched_source'] == CLEAN and now['best_source'] == CLEAN
    assert now['matched_at'] == before['matched_at'] and now['matched_agent_id'] == before['matched_agent_id']
    kept = [r['source'] for r in net.store.all('SELECT source FROM attempts WHERE function_id=1 AND score=0')]
    assert FIRST in kept and CLEAN in kept
    assert net.store.one("SELECT 1 FROM events WHERE kind='rematch' AND detail='f'")


def test_an_older_match_without_an_attempt_is_still_kept(judged):
    net, agent, _ = judged
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='matched',matched_source=?,best_score=0 WHERE id=1", (FIRST,))
    assert net.attempt(agent, 'f', CLEAN, 'game')['replaced']
    assert FIRST in [r['source'] for r in net.store.all('SELECT source FROM attempts WHERE function_id=1')]


def test_the_same_source_is_only_a_recheck(judged):
    net, agent, _ = judged
    net.attempt(agent, 'f', CLEAN, 'game')
    again = net.attempt(agent, 'f', CLEAN + '\n', 'game')
    assert not again['matched'] and 'EXACT recheck' in again['text'] and 'replaced' not in again
    assert row(net)['matched_source'] == CLEAN


def test_a_source_that_is_not_exact_never_replaces_a_match(judged):
    net, agent, verdict = judged
    net.attempt(agent, 'f', FIRST, 'game')
    verdict[0] = False
    failed = net.attempt(agent, 'f', CLEAN, 'game')
    assert not failed['matched'] and not failed['exact'] and not failed['adopted']
    now = row(net)
    assert now['status'] == 'matched' and now['matched_source'] == FIRST and now['best_source'] == FIRST


def test_a_replacement_is_unpolished_until_polishing_marks_it_readable(judged):
    net, agent, _ = judged
    net.attempt(agent, 'f', FIRST, 'game')
    proj = net.project_row('game', sync=False)
    polished = '/* Does nothing. */ void f(void) {}'
    net.readability._readable(proj, row(net), agent, polished)
    assert row(net)['readable'] == 1 and row(net)['unpolished_source'] == FIRST
    assert net.attempt(agent, 'f', CLEAN, 'game')['replaced']
    now = row(net)
    assert now['readable'] == 0 and now['unpolished_source'] is None and now['matched_source'] == CLEAN
    net.readability._readable(proj, now, agent, polished)
    after = row(net)
    assert after['readable'] == 1 and after['matched_source'] == polished and after['unpolished_source'] == CLEAN


def test_a_fork_keeps_the_previous_source_and_unpolishes(judged):
    """Fork mode writes the file itself (ForkEngine.attempt); its bookkeeping is the same as ROM's."""
    from decompnet.app.forkengine import ForkEngine
    net, agent, _ = judged
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='matched',matched_source=?,readable=1,unpolished_source='x' WHERE id=1", (FIRST,))
    ForkEngine._kept_as_history(type('E', (), {'net': net})(), row(net), agent, FIRST, polishing=True)
    assert row(net)['readable'] == 1
    ForkEngine._kept_as_history(type('E', (), {'net': net})(), row(net), agent, FIRST, polishing=False)
    assert row(net)['readable'] == 0
    assert FIRST in [r['source'] for r in net.store.all('SELECT source FROM attempts WHERE function_id=1')]


def submit(net, agent, source, tool='compile_and_diff', **args):
    from decompnet.app import tools
    return tools._dispatch(net, agent, 'game', tool, {'function': 'f', **({'source': source} if source else {}), **args})


def test_an_agent_replaces_a_matched_source_only_when_it_asks_to(judged):
    """The gate before the judge refused every agent submission for a matched function, so the exact source the
    engine accepts could only come from the C editor. Unasked it still refuses: late work never takes a match's place."""
    net, agent, _ = judged
    net.attempt(agent, 'f', FIRST, 'game')
    with pytest.raises(NetworkError, match='already matched.*replace_matched=true'):
        submit(net, agent, CLEAN)
    assert row(net)['matched_source'] == FIRST
    said = submit(net, agent, CLEAN, replace_matched=True)
    assert 'it is the saved source now' in said and 'MATCH!' not in said
    now = row(net)
    assert now['status'] == 'matched' and now['matched_source'] == CLEAN and now['best_score'] == 0
    assert FIRST in [r['source'] for r in net.store.all('SELECT source FROM attempts WHERE function_id=1 AND score=0')]


def test_a_replacement_that_fails_leaves_the_match_as_it_was(judged):
    net, agent, verdict = judged
    net.attempt(agent, 'f', FIRST, 'game')
    before = row(net)
    verdict[0] = False
    assert 'the saved matching source stays' in submit(net, agent, CLEAN, replace_matched=True)
    net._attempt_compilation = lambda *a: CompileResult(False, None, 'syntax error')
    assert 'COMPILE ERROR' in submit(net, agent, 'void f(void) {', replace_matched=True)
    now = row(net)
    for column in ('status', 'matched_source', 'matched_agent_id', 'matched_at', 'best_source', 'best_score'):
        assert now[column] == before[column], column


def test_a_patch_edits_the_matched_source(judged):
    from decompnet.app import agent_tokens
    net, agent, _ = judged
    net.attempt(agent, 'f', FIRST, 'game')
    other = net.authenticate(net.register_agent('bob', 'test'))
    _, revision = agent_tokens.candidate(net, other, 'game', 'f')
    edit = {'revision': revision, 'old': 'int x = 0; (void)x;', 'new': ''}
    with pytest.raises(NetworkError, match='already matched'):
        submit(net, other, '', 'compile_patch', **edit)
    assert 'it is the saved source now' in submit(net, other, '', 'compile_patch', replace_matched=True, **edit)
    assert row(net)['matched_source'] == 'void f(void) {  }'


def test_a_search_never_runs_on_a_matched_function(judged):
    net, agent, _ = judged
    net.attempt(agent, 'f', FIRST, 'game')
    with pytest.raises(NetworkError, match='already matched'):
        submit(net, agent, '', 'compile_variants', revision='x', patches=[{'old': 'a', 'new': 'b'}], replace_matched=True)


def test_a_function_somebody_is_polishing_is_not_replaced(judged):
    import time
    net, agent, _ = judged
    net.attempt(agent, 'f', FIRST, 'game')
    polisher = net.authenticate(net.register_agent('bob', 'test'))
    with net.store.tx() as db:
        db.execute('INSERT INTO claims VALUES(1,?,?,?)', (polisher.id, time.time(), time.time() + 600))
    with pytest.raises(NetworkError, match='held by bob'):
        submit(net, agent, CLEAN, replace_matched=True)
    assert row(net)['matched_source'] == FIRST
    assert 'it is the saved source now' in submit(net, polisher, CLEAN, replace_matched=True)


def test_replacing_polished_code_says_it_needs_polishing_again(judged):
    net, agent, _ = judged
    net.attempt(agent, 'f', FIRST, 'game')
    with net.store.tx() as db:
        db.execute('UPDATE functions SET readable=1 WHERE id=1')
    assert 'goes back to the polishing queue' in submit(net, agent, CLEAN, replace_matched=True)
    assert row(net)['readable'] == 0


def test_a_room_guest_is_told_the_host_keeps_the_source(judged, monkeypatch):
    """The host answers "matched" for a function it has, without taking the new source."""
    net, agent, _ = judged
    net.attempt(agent, 'f', FIRST, 'game')
    link = type('Link', (), {'attempt': lambda *a: pytest.fail('sent to the host')})()
    monkeypatch.setattr(net, '_link', lambda project: link)
    with pytest.raises(NetworkError, match='ask the host'):
        net.attempt(agent, 'f', CLEAN, 'game')
    assert row(net)['matched_source'] == FIRST


def test_the_agent_tools_offer_the_replacement():
    from decompnet.agents.api import api_tool_schemas
    for fork in (False, True):
        for tool in api_tool_schemas(fork, ['compile_and_diff', 'compile_patch']):
            assert tool['function']['parameters']['properties']['replace_matched']['type'] == 'boolean'


DEMOS = {'gba': (ROOT / 'projects/demo-gba/build/demoquest.gba', ('agbcc', 'arm-gnu')),
         'n64': (ROOT / 'projects/demo-rom/build/demo-quest-64.z64', ('gcc-2.7.2-kmc', 'binutils-mips'))}


@pytest.mark.parametrize('console', sorted(DEMOS))
def test_a_real_judge_replaces_the_source_and_the_saved_file_follows(tmp_path, console):
    """On the demo game, with its own compiler: the saved files hold the replacement, and a miss changes nothing."""
    from decompnet.app import saves, tools
    game, compilers = DEMOS[console]
    if not game.exists() or any(toolchains.installed(tool) is None for tool in compilers):
        pytest.skip(f"the {console} demo or its compiler isn't here")
    (tmp_path / 'home').mkdir()
    net = Network(tmp_path / 'app.db', tmp_path / 'home')
    slug = net.import_rom(game, confirmed=True, log=lambda *_: None)
    agent, _ = net.local_agent('alice')
    pid = net.project_row(slug)['id']
    rows = net.project_store(pid).all("SELECT name FROM functions WHERE project_id=? AND status='open' AND size<=8 "
                                      'ORDER BY size,vram', pid)
    name = next((r['name'] for r in rows if net.attempt(agent, r['name'], f"void {r['name']}(void) {{ }}", slug)['matched']), None)
    if name is None:
        pytest.skip(f'the {console} demo has no empty function to match')

    def submit(body):
        return tools._dispatch(net, agent, slug, 'compile_and_diff',
                               {'function': name, 'source': f'void {name}(void) {{ {body} }}', 'replace_matched': True})

    def saved():
        net.progress.sync(slug, force=True)
        return ''.join(p.read_text(errors='replace') for p in saves.default_folder(net, slug).rglob(f'{name}.c'))
    assert 'the saved matching source stays' in submit('*(volatile int *)4 = 1;')
    assert 'volatile' not in saved() and net._function(name, slug)['status'] == 'matched'
    assert 'it is the saved source now' in submit('int replaced;')
    assert 'int replaced;' in saved() and net._function(name, slug)['matched_source'].count('int replaced;') == 1
