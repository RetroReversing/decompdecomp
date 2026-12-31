"""The hand-off clock uses complete saved measurement metadata, including compiler diagnostics."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "match-function" / "scripts"


def load():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("clock", SCRIPTS / "clock.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


clock = load().clock
START, MIN = 1_000_000.0, 60.0


def row(score, minutes, agent="me"):
    return {"score": score, "t": START + minutes * MIN, "agent": agent}


def test_too_early_to_hand_off_even_with_no_attempts():
    result = clock([row(500, -100, "other")], "me", START, now=START + 30 * MIN)
    assert result["verdict"] == "keep going" and result["start_best"] == 500 and result["wait_min"] == 15.0


def test_an_improvement_restarts_the_clock_and_a_worse_score_does_not():
    rows = [row(500, -100, "other"), row(300, 20), row(400, 50), row(None, 60)]
    result = clock(rows, "me", START, now=START + 70 * MIN)
    assert result["best"] == 300 and result["since_improvement_min"] == 50.0
    assert result["verdict"] == "hand-off allowed" and result["own_attempts"] == 2  # a failed compile has no score
    assert clock(rows + [row(299, 65)], "me", START, now=START + 70 * MIN)["verdict"] == "keep going"


def test_only_beating_everything_before_counts_and_another_agents_low_is_not_ours():
    rows = [row(100, -10, "other"), row(150, 30), row(90, 40, "other"), row(95, 50)]
    result = clock(rows, "me", START, now=START + 60 * MIN)
    assert result["best"] == 90 and result["since_improvement_min"] == 60.0  # 150 and 95 never beat the best then
    assert result["verdict"] == "hand-off allowed"


def test_the_session_file_names_slug_function_agent_and_start(tmp_path, monkeypatch, capsys):
    module = load()
    calls = []

    class App:
        def __init__(self, home):
            calls.append(home)

        def work_history(self, slug, name, since):
            calls.append((slug, name, since))
            return {"version": 1, "since": since, "complete": True,
                    "through": START + 10 * MIN,
                    "scores": [dict(row(10, -5, "x"), kind='baseline'),
                               dict(row(0, 1, "manual-abc"), kind='compiler_trial')]}

    monkeypatch.setattr(module.judge, "App", App)
    monkeypatch.setattr(module, "session", lambda holder: ("/home", "game", "f", "manual-abc", START))
    monkeypatch.setattr(module.time, "time", lambda: START + 10 * MIN)
    assert module.main(["claude-x"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert calls == ["/home", ("game", "f", START)] and out["best"] == 0 and out["since_improvement_min"] == 9.0
    assert out['history_complete'] and out['own_diagnostics'] == 1


@pytest.mark.parametrize('payload', [
    {'HTTP': 404, 'error': 'old app'}, {}, {'details_pending': True},
    {'complete': True, 'version': 1, 'since': START, 'scores': [], 'scores_sampled': True},
    {'complete': True, 'version': 1, 'since': START, 'scores': [{}]},
    {'complete': False, 'version': 1, 'since': START,
     'scores': [dict(row(18, 1), kind='compiler_trial')]},
    {'complete': False, 'version': 1, 'since': START, 'through': 'pending',
     'scores': [dict(row(18, 1), kind='compiler_trial')]},
    {'complete': True, 'version': 1, 'since': START, 'through': START + 90 * MIN, 'scores': [{}]},
    {'complete': True, 'version': 1, 'since': START, 'through': START + 90 * MIN,
     'scores': [dict(row(18, 91), kind='compiler_trial')]},
    {'complete': True, 'version': 1, 'since': START, 'through': START + 90 * MIN,
     'scores': [dict(row(18, -1), kind='compiler_trial')]},
    {'complete': True, 'version': 1, 'since': START, 'scores': [], 'pending': True}])
def test_incomplete_or_old_api_never_authorizes_handoff_or_calls_the_full_function(payload, monkeypatch, capsys):
    module = load()
    class App:
        def __init__(self, home):
            pass

        def work_history(self, *args):
            return payload

        def function(self, *args):
            pytest.fail('fallback must not prepare or compile the function')

    monkeypatch.setattr(module.judge, 'App', App)
    monkeypatch.setattr(module.time, 'time', lambda: START + 90 * MIN)
    module.main(['--slug', 'game', '--function', 'f', '--agent', 'me', '--since', str(START)])
    result = json.loads(capsys.readouterr().out)
    assert result['verdict'] == 'advisory only' and result['wait_min'] is None
    assert not result['history_complete'] and result['note']


@pytest.mark.parametrize('patch', [
    {'scores': [dict(row(18, 44, owner), kind='compiler_trial')]} for owner in (None, '', ' ', 123)
] + [{'reasons': 7}, {'reasons': ['partial', {}]}, {'reasons': 'partial'}])
def test_malformed_owner_or_reasons_is_advisory_in_main(patch, monkeypatch, capsys):
    module = load()
    history = {'version': 1, 'complete': True, 'since': START, 'through': START + 45 * MIN,
               'scores': [dict(row(100, -1, None), kind='baseline')]}
    history.update(patch)

    class App:
        def __init__(self, home):
            pass

        def work_history(self, *args):
            return history

    monkeypatch.setattr(module.judge, 'App', App)
    monkeypatch.setattr(module.time, 'time', lambda: START + 45 * MIN)
    assert module.main(['--slug', 'game', '--function', 'f', '--agent', 'me', '--since', str(START)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['verdict'] == 'advisory only' and result['wait_min'] is None
    assert not result['history_complete'] and result['note']


def test_diagnostic_ties_worse_scores_and_another_owner_do_not_restart_our_clock():
    rows = [row(100, -1, 'other'), dict(row(90, 10), kind='compiler_trial'),
            dict(row(90, 50), kind='compiler_trial'), dict(row(95, 55), kind='compiler_trial'),
            dict(row(80, 60, 'other'), kind='compiler_trial')]
    result = clock(rows, 'me', START, now=START + 70 * MIN)
    assert result['since_improvement_min'] == 60 and result['verdict'] == 'hand-off allowed'
    assert result['best'] == 80 and result['own_diagnostics'] == 3


def test_time_waiting_for_metadata_does_not_count_as_additional_stall(monkeypatch, capsys):
    module = load()
    history = {'version': 1, 'complete': True, 'since': START, 'through': START + 40 * MIN,
               'scores': [dict(row(18, 1), kind='compiler_trial')]}
    class App:
        def __init__(self, home):
            pass

        def work_history(self, *args):
            return history
    monkeypatch.setattr(module.judge, 'App', App)
    monkeypatch.setattr(module.time, 'time', lambda: START + 50 * MIN)
    module.main(['--slug', 'game', '--function', 'f', '--agent', 'me', '--since', str(START)])
    result = json.loads(capsys.readouterr().out)
    assert result['worked_min'] == 40 and result['since_improvement_min'] == 39
    assert result['verdict'] == 'keep going'


def test_a_holder_is_found_under_dd_sessions_dir_like_setup(tmp_path, monkeypatch):
    module = load()
    monkeypatch.setattr(module.setup, "TMP", tmp_path)  # setup.py reads $DD_SESSIONS_DIR into TMP at import
    folder = tmp_path / "dd-claude-x"
    folder.mkdir()
    info = {"home": "/home", "slug": "game", "function": "f", "connection_name": "manual-abc", "started": START}
    (folder / "connection.json").write_text(json.dumps(info))
    assert module.session("claude-x") == ("/home", "game", "f", "manual-abc", START)


def test_dd_sessions_dir_in_the_environment_reaches_the_command(tmp_path):
    code = "import sys, clock; print(clock.setup.session_dir('claude-x'))"
    env = dict(os.environ, DD_SESSIONS_DIR=str(tmp_path), PYTHONPATH=str(SCRIPTS))
    done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == str(tmp_path / "dd-claude-x")
