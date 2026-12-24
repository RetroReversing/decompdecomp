"""Background work waits out another task's build of shared metadata (ReadPending) instead of failing.

Error reports: the automatic Git push, the brief warm-up, a deep search's twin rejudge, the autopilot's twin index,
the local library's snapshot and the deep pass's SDK look each logged ReadPending as a failure."""
import logging
import threading
from types import SimpleNamespace

import pytest

from decompnet import read_cache
from decompnet.app import saves
from decompnet.app.engine.briefs import BriefMixin
from decompnet.app.twins import Twins
from decompnet.read_cache import ReadPending


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(read_cache, 'PATIENT_PAUSE', 0)


def pending_then(value, misses=1):
    calls = []
    def read(*args):
        calls.append(1)
        if len(calls) <= misses:
            raise ReadPending('Synthetic metadata is in flight')
        return value
    read.calls = calls
    return read


def test_deep_peers_wait_for_the_prints():
    twins = Twins.__new__(Twins)
    twins.prints = pending_then({})
    assert twins._deep_peers({'id': 1}, {'id': 7}) == []
    assert len(twins.prints.calls) == 2


def test_an_improved_twin_rejudge_is_skipped_while_prints_stay_pending():
    twins = Twins.__new__(Twins)
    twins.net = SimpleNamespace(is_rom=lambda proj: True)
    twins.prints = pending_then({}, misses=99)
    assert twins.try_improved_deep_twin(None, {'id': 1}, {'status': 'open', 'best_score': 5}) == 'skip'


class Briefs(BriefMixin):
    def __init__(self, twin_prints):
        self._warmed, self._warming = {}, {}
        self.twins = SimpleNamespace(prints=twin_prints)
        for name in ('xrefs', 'classes', 'structs', '_rom_ops', 'compiler_map'):
            setattr(self, name, lambda proj: None)

    def is_rom(self, proj):
        return True

    def _layout_key(self, proj):
        return (1,)


def test_warm_briefs_waits_for_the_prints_without_logging_a_failure(caplog):
    briefs = Briefs(pending_then({}))
    with caplog.at_level(logging.ERROR):
        briefs.warm_briefs({'id': 3})
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert briefs._warmed == {3: (1,)}


def test_warm_briefs_still_pending_is_warmed_again_later(caplog):
    briefs = Briefs(pending_then({}, misses=99))
    with caplog.at_level(logging.ERROR):
        briefs.warm_briefs({'id': 3})
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert briefs._warmed == {}


def test_automatic_push_waits_out_a_pending_project_list(caplog):
    autosave = saves.Autosave.__new__(saves.Autosave)
    stop = threading.Event()
    autosave.stop = SimpleNamespace(is_set=stop.is_set, wait=lambda seconds: stop.set())  # one round
    autosave.lock = threading.Lock()
    autosave.git_work = {}
    def projects(**kwargs):
        raise ReadPending('Synthetic metadata is in flight')
    autosave._projects = projects
    with caplog.at_level(logging.ERROR):
        autosave._push_loop()
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_a_deep_donor_waits_for_the_prints():
    twins = Twins.__new__(Twins)
    twins.net = SimpleNamespace(is_rom=lambda proj: False)
    twins.prints = pending_then({})
    assert twins.deep_donor({'id': 1, 'slug': 'game'}, {'id': 7, 'status': 'open'}) is None
    assert len(twins.prints.calls) == 2


@pytest.mark.parametrize('misses', [1, 99])
@pytest.mark.parametrize('native', [False, True])
def test_partial_reuse_waits_for_a_donors_prints_or_leaves_it_for_later(monkeypatch, caplog, native, misses):
    from decompnet.app import native_reuse_judge, partial_reuse
    store = SimpleNamespace(all=lambda *a: [{'id': 5, 'best_score': 1, 'n_insns': 9}], one=lambda *a: None)
    net = SimpleNamespace(links={}, fork_slug=lambda slug: None, project_store=lambda pid: store,
                          local_agent=lambda name: (None, None))
    prints = pending_then({}, misses)
    monkeypatch.setattr(partial_reuse, 'machine', lambda net, proj: ('mips', True))
    monkeypatch.setattr(native_reuse_judge, 'enabled', lambda: native)
    monkeypatch.setattr(native_reuse_judge, 'eligible_project', lambda net, proj: True)
    with caplog.at_level(logging.ERROR):
        partial_reuse.run(SimpleNamespace(net=net, prints_of=prints), {'id': 1, 'slug': 'a'}, {'key': [3]}, {},
                          projects=[{'id': 2, 'slug': 'b'}])
    assert len(prints.calls) == min(misses + 1, read_cache.PATIENT_ATTEMPTS)
    assert not caplog.records


def test_every_read_of_a_patient_thread_waits_for_another_threads_build(monkeypatch):
    """Crash reports: a helper's thread ended in its session's bookkeeping, and an import job failed, on whichever read
    of shared metadata nobody had wrapped. A thread in patient() waits in all of them; others still fail fast."""
    from decompnet.read_cache import ReadCache, patient
    monkeypatch.setattr(read_cache, 'READ_WAIT_SECONDS', 0.05)
    cache, building, done = ReadCache(), threading.Event(), threading.Event()
    def build():
        building.set()
        done.wait(10)
        return 'row'
    owner = threading.Thread(target=cache.get, args=('key', 1, build))
    owner.start()
    try:
        assert building.wait(10)
        with pytest.raises(ReadPending):
            cache.get('key', 1, build)
        waits = []
        monkeypatch.setattr(read_cache.time, 'sleep', lambda seconds: (waits.append(1), len(waits) == 3 and done.set()))
        with patient():
            assert cache.get('key', 1, build) == 'row'
        assert len(waits) >= 3
    finally:
        done.set()
        owner.join()
    with patient(), pytest.raises(ReadPending):  # bounded, and a read inside patiently() asks once a round
        read_cache.patiently(reads := pending_then({}, misses=99))
    assert len(reads.calls) == read_cache.PATIENT_ATTEMPTS


def test_a_job_waits_longer_and_stops_when_asked():
    from decompnet.app.support import Jobs
    jobs = Jobs()
    def finish(jid):
        for _ in range(500):
            if jobs.jobs[jid]['state'] != 'running':
                return jobs.jobs[jid]
            threading.Event().wait(0.01)
    slow = pending_then('prints', misses=read_cache.PATIENT_ATTEMPTS + 3)
    assert finish(jobs.start('Synthetic', lambda log: read_cache.patiently(slow)))['result'] == 'prints'
    started = threading.Event()
    def never():
        started.set()
        jobs.cancel(next(reversed(jobs.jobs)))
        raise ReadPending('Synthetic metadata is in flight')
    assert finish(jobs.start('Synthetic', lambda log: read_cache.patiently(never)))['state'] == 'cancelled'


def test_automatic_push_leaves_a_pending_project_for_the_next_round(caplog):
    autosave = saves.Autosave.__new__(saves.Autosave)
    stop = threading.Event()
    autosave.stop = SimpleNamespace(is_set=stop.is_set, wait=lambda seconds: stop.set())
    autosave.lock, autosave.git_work, autosave.sync_started = threading.Lock(), {}, {}
    autosave._projects = lambda **kwargs: [{'slug': 'a'}, {'slug': 'b'}]
    asked = []
    def start(row):
        asked.append(row['slug'])
        raise ReadPending('Synthetic metadata is in flight')
    autosave._start_git = start
    with caplog.at_level(logging.ERROR):
        autosave._push_loop()
    assert asked == ['a', 'b'] and not caplog.records


def test_the_stale_file_watch_survives_a_pending_project(caplog):
    from decompnet.app.forkengine import ForkEngine
    looked = []
    def fork_slug(slug):
        looked.append(slug)
        raise ReadPending('Synthetic metadata is in flight')
    engine = ForkEngine.__new__(ForkEngine)
    engine.net = SimpleNamespace(store=SimpleNamespace(all=lambda *a: [{'slug': 'a'}, {'slug': 'b'}]), fork_slug=fork_slug)
    with caplog.at_level(logging.ERROR):
        engine.check_stale_projects()
    assert looked == ['a', 'b'] and not caplog.records


def test_a_native_plan_whose_metadata_is_pending_leaves_the_apps_judge(monkeypatch, caplog):
    from decompnet.app import deep_judge_plan, native_draft_judge, rust_permuter
    def pending(*args, **kwargs):
        raise ReadPending('Synthetic metadata is in flight')
    net = SimpleNamespace(fork_slug=lambda slug: None, is_rom=lambda proj: True, links={}, project_row=pending)
    monkeypatch.delenv('DECOMP_RUST_JUDGE', raising=False)
    monkeypatch.setattr(native_draft_judge, 'enabled', lambda: True)
    monkeypatch.setattr(rust_permuter, 'program', lambda: 'gateway')
    monkeypatch.setattr(rust_permuter, 'judge_server', lambda program: object())
    monkeypatch.setattr(rust_permuter, '_supports', lambda exe: True)
    monkeypatch.setitem(rust_permuter._PROBED, 'gateway#native', True)
    monkeypatch.setattr(deep_judge_plan, 'prepare', pending)
    with caplog.at_level(logging.ERROR):
        assert native_draft_judge._prepare_server_and_plan(net, {'slug': 'game'}, {'name': 'f'}) is None
        assert rust_permuter._native_judge('gateway', net, 'game', 'f') is None
    assert not caplog.records


def test_machine_drafts_go_on_after_pending_metadata(monkeypatch, caplog):
    """Crash report: "machine drafts stopped" for good, because the project's row was being read by another task."""
    from decompnet.app import drafts, project_activity, source_runtime
    monkeypatch.setattr(project_activity, 'active', lambda net, slug: True)
    monkeypatch.setattr(source_runtime, 'checkpoint', lambda net, st: None)
    monkeypatch.setattr(drafts, 'POLL_SECONDS', 0)
    asked = []
    def project_row(slug):
        asked.append(slug)
        if len(asked) == 1:
            raise ReadPending('Synthetic metadata is in flight')
        return {'slug': slug}
    net = SimpleNamespace(project_row=project_row, draft_mark=lambda proj: 1, can_draft=lambda proj: False, links={})
    drafter, state = drafts.Drafter(net), drafts.State()
    monkeypatch.setattr(drafter, '_resume_profiles', lambda slug, st: None)
    with caplog.at_level(logging.ERROR):
        drafter._loop('game', state)
    assert len(asked) == 3 and state.state == 'done' and not caplog.records


def test_a_profile_plan_leaves_pending_metadata_to_the_app(monkeypatch, caplog):
    from decompnet.app import deep_judge_plan, native_profile_judge
    def pending(*args, **kwargs):
        raise ReadPending('Synthetic metadata is in flight')
    monkeypatch.setattr(deep_judge_plan, 'prepare', pending)
    scorer = native_profile_judge.Scorer(None, 'game', 'f', 'gateway')
    with caplog.at_level(logging.ERROR):
        assert scorer._plan({'toolchain': 'gcc', 'flags': ['-O2']}) is None
    assert not caplog.records


def test_the_agent_reuse_and_gateway_plans_wait_for_pending_metadata(monkeypatch, caplog):
    from decompnet.app import deep_judge_plan, gateway_compiles, native_agent_judge, native_reuse_judge, rust_permuter
    def pending(*args, **kwargs):
        raise ReadPending('Synthetic metadata is in flight')
    monkeypatch.setattr(deep_judge_plan, 'prepare', pending)
    monkeypatch.setattr(rust_permuter, 'program', lambda: 'gateway')
    monkeypatch.setattr(rust_permuter, 'judge_server', lambda program: object())
    for module, eligible in ((native_agent_judge, '_eligible_project'), (native_reuse_judge, 'eligible_project')):
        monkeypatch.setattr(module, 'enabled', lambda: True)
        monkeypatch.setattr(module, eligible, lambda net, proj: True)
    plans = SimpleNamespace(lock=threading.Lock(), wanted={(1, 2): 'game'}, plans={}, _keep=pending)
    with caplog.at_level(logging.ERROR):
        assert native_agent_judge._prepare_server_and_plan(None, {'slug': 'game'}, {'name': 'f'}) is None
        assert native_reuse_judge._prepare_server_and_plan(None, {'slug': 'game'}, {'name': 'f'}) is None
        gateway_compiles.Plans.refresh(plans)
    assert not caplog.records
