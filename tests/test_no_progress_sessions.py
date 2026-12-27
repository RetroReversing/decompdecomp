"""Successful CLI exits must not restart costly analysis-only matching forever."""
import json
from types import SimpleNamespace

import pytest

from decompnet.app import agents, session_followups
from tests.test_agent_audit_followups import setup


@pytest.mark.parametrize('kind', ['claude', 'opencode', 'codex', 'api'])
def test_slow_zero_build_sessions_pause_after_three_without_losing_sources(tmp_path, monkeypatch, kind):
    net, manager, session, agent = setup(tmp_path, monkeypatch)
    session.kind = kind
    # Model calls are stubbed; mark every duration as too long for the old fast-failure gate.
    monkeypatch.setattr(agents, 'FAST_FAILURE', -1)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET best_source='retained candidate',best_score=10 WHERE name='f0'")
    runs = []
    def run(s, *args):
        runs.append(s.continuation_note)
        if len(runs) > 3:manager.stop(s.id)  # Bounded even on the original broken loop.
        return True
    monkeypatch.setattr(manager, '_run_cli', run)
    if kind == 'api':
        from decompnet import agents as connectors
        monkeypatch.setattr(connectors.get('api'), 'run', lambda m, s, actor: run(s))
    manager._run(session)
    assert len(runs) == 3
    assert session_followups.NO_PROGRESS_SESSIONS == 3
    assert 'ordinary compiler' in runs[1]
    assert session.state == 'paused' and '3 consecutive sessions' in session.why
    assert net.store.one("SELECT best_source FROM functions WHERE name='f0'")[0] == 'retained candidate'
    assert net.store.one('SELECT state FROM helpers WHERE id=?', session.id)[0] == 'paused'
    assert [r['outcome'] for r in net.store.all('SELECT outcome FROM helper_sessions')] == ['early_finish','failed','failed']
    assert net.store.one('SELECT COUNT(*) FROM attempts')[0] == 0
    assert net.store.one('SELECT COUNT(*) FROM helper_messages WHERE kind=\'handoff\'')[0] == 3


@pytest.mark.parametrize('progress', ['build', 'investigation', 'rotation', 'provider-failure'])
def test_real_progress_or_external_interrupt_breaks_no_progress_streak(tmp_path, monkeypatch, progress):
    net, manager, session, agent = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(agents, 'FAST_FAILURE', -1)
    session.continuation_attempts = 1
    runs = []
    def run(s, *args):
        runs.append(1)
        if len(runs) == 3:
            if progress == 'build':session_followups.diagnostic_completed(net, agent)
            elif progress == 'investigation':session_followups.investigation_completed(net, agent, 'game', 'report_candidate_issue')
            elif progress == 'rotation':s.rotated = True
            else:return False
        if len(runs) == 6:manager.stop(s.id)
        return True
    monkeypatch.setattr(manager, '_run_cli', run)
    manager._run(session)
    assert len(runs) == 6
    assert 'consecutive sessions' not in session.why


def _stuck(tmp_path, monkeypatch, functions, compiles):
    """A helper whose sessions hold a function and end without a build, except on the functions in `compiles`."""
    from tests import test_agent_audit_followups
    game = test_agent_audit_followups._game
    monkeypatch.setattr(test_agent_audit_followups, '_game', lambda path: game(path, functions))
    net, manager, session, agent = setup(tmp_path, monkeypatch)
    held = []
    def run(s, *args):
        row = net.store.one('SELECT f.name FROM claims c JOIN functions f ON f.id=c.function_id WHERE c.agent_id=?', agent.id)
        name = row['name'] if row else net.claim_row(agent, 'game')['name']
        held.append(name)
        if name in compiles:
            session_followups.diagnostic_completed(net, agent)
            manager.stop(s.id)
        return True
    monkeypatch.setattr(manager, '_run_cli', run)
    return net, manager, session, agent, held


def test_a_helper_stuck_on_one_function_goes_on_to_the_next(tmp_path, monkeypatch):
    """Terra helpers said "still unmatched, claim held" in three sessions and paused, with hundreds of functions left."""
    from decompnet import claim_stalls
    net, manager, session, agent, held = _stuck(tmp_path, monkeypatch, 2, {'f1'})
    with net.store.tx() as db:
        db.execute("UPDATE functions SET best_source='retained candidate',best_score=10 WHERE name='f0'")
    net.claim_row(agent, 'game', 'f0')
    manager._run(session)
    assert held == ['f0'] * 3 + ['f1']
    assert session.state == 'stopped' and 'consecutive sessions' not in session.why
    f0 = net._function('f0', 'game')
    assert f0['best_source'] == 'retained candidate' and f0['status'] == 'open'
    # not handed to this model again while nothing about it changed
    assert f0['id'] in claim_stalls.blocked(net, net._project('game'), agent)


def test_a_helper_that_never_builds_still_pauses(tmp_path, monkeypatch):
    net, manager, session, agent, held = _stuck(tmp_path, monkeypatch, 5, set())
    manager._run(session)
    assert len(held) == 9 and len(set(held)) == agents.STUCK_IN_A_ROW
    assert session.state == 'paused' and '3 consecutive sessions' in session.why


def _cli(net, manager, session, tmp_path, monkeypatch, code):
    import os
    import sys
    monkeypatch.setattr(manager, '_preflight_tools', lambda *args, **kwargs: True)
    monkeypatch.setattr(manager, 'prepare_session', lambda *args, **kwargs: None)
    monkeypatch.setattr(manager, '_command', lambda *args: ([sys.executable, '-c', code], dict(os.environ), 'the prompt é\n'))
    return net.local_agent(session.agent_name)[1]


@pytest.mark.skipif(__import__('os').name == 'nt', reason='Windows starts CLIs through winhelper.py, which waits')
def test_the_prompt_is_there_when_the_cli_starts_however_busy_the_app(tmp_path, monkeypatch):
    """Claude Code gives up on an empty stdin after 3 s; a slow save between its start and the prompt paused helpers."""
    import time
    net, manager, session, agent = setup(tmp_path, monkeypatch)
    session.options = {'task': 'readable'}
    token = _cli(net, manager, session, tmp_path, monkeypatch,
                 "import json, select, sys\n"
                 "ready = select.select([sys.stdin], [], [], 0.2)[0]\n"
                 "said = sys.stdin.buffer.read().decode('utf-8') if ready else 'no stdin data received'\n"
                 "print(json.dumps({'type':'assistant','message':{'content':[{'type':'text','text':ascii(said)}]}}))")
    manager._session_begin(session)
    save = manager._save
    monkeypatch.setattr(manager, '_save', lambda s, **kw: (time.sleep(1.5), save(s, **kw)))
    manager._run_cli(session, token, tmp_path)
    assert session.last_message == ascii('the prompt é\n')


def test_handshake_failures_apart_from_each_other_never_add_up(tmp_path, monkeypatch):
    """Sessions end by rotation: a failure before hundreds of those and one after paused helpers as "two attempts"."""
    net, manager, session, agent = setup(tmp_path, monkeypatch)
    token = _cli(net, manager, session, tmp_path, monkeypatch, "print('{}')")
    def one(works):
        manager._session_begin(session)
        def prepare(s, *args, **kwargs):
            if works:
                net._pending_tool_handshakes.clear()
                s.context_budget = SimpleNamespace(ready=lambda: True, waiting=False)  # rotates at its first output
        monkeypatch.setattr(manager, 'prepare_session', prepare)
        done = manager._run_cli(session, token, tmp_path)
        assert session.rotated
        return done
    with pytest.raises(agents.ToolConnectionUnavailable):one(False)
    assert session.tool_handshake_failures == 1
    one(True)
    assert session.tool_handshake_failures == 0 and session.tool_handshake_worked
    for _ in range(agents.HANDSHAKE_TRIES_WORKED - 1):  # tools that worked in this run: slow, not set up wrong
        with pytest.raises(agents.ToolConnectionUnavailable):one(False)
    with pytest.raises(agents.Fatal, match='after 6 attempts'):one(False)


def test_opencode_exit_reason_is_last_step_category_and_never_provider_payload():
    from decompnet.agents.opencode import OPENCODE
    state = {}
    for reason, expected in [('tool-calls','tool-calls'), ('stop','stop'), ('length','output_limit')]:
        OPENCODE.parse({'type':'step_finish','part':{'reason':reason}}, state)
        assert OPENCODE.exit_reason(state) == expected
    OPENCODE.parse({'type':'step-finish','part':{'reason':'credential=secret request body'}}, state)
    assert OPENCODE.exit_reason(state) == 'not reported'
    assert 'secret' not in json.dumps(state)


def test_cli_exit_diagnostic_is_saved_without_untrusted_finish_payload(tmp_path, monkeypatch):
    import os
    import sys
    net, manager, session, agent = setup(tmp_path, monkeypatch)
    session.kind = 'opencode'
    session.options = {'task':'readable'}
    _, token = net.local_agent(session.agent_name)
    monkeypatch.setattr(manager, '_preflight_tools', lambda *args, **kwargs: True)
    monkeypatch.setattr(manager, 'prepare_session', lambda *args, **kwargs: None)
    events = [{'type':'tool_use','name':'get_function','input':{}},
              {'type':'step_finish','part':{'reason':'credential=private', 'tokens':{}}}]
    code = 'import json; events=' + repr(events) + '; [print(json.dumps(e)) for e in events]'
    monkeypatch.setattr(manager, '_command', lambda *args: ([sys.executable,'-c',code],dict(os.environ),''))
    manager._session_begin(session)
    assert manager._run_cli(session, token, tmp_path) is True
    rows = net.store.all("SELECT text FROM helper_messages WHERE kind='termination'")
    assert len(rows) == 1
    assert rows[0]['text'] == 'CLI exited: code=0; stdout_tools_seen=true; provider_finish=not reported.'
    assert 'private' not in rows[0]['text'] and token not in rows[0]['text']
