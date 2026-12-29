"""The autopilot's saved-source pass runs the profile probe (profile_probe.py) for each open function with saved C.

Same shape as return_repair_autopilot: the pass already holds the function, has its Stop and runs only while the
project is being worked on. A small allowance of its own: one judge compile per planned profile and -O level, for the saved C and the draft, and
the two an exact pair is rechecked with. One probed before for this saved C and these build inputs is skipped from its
durable record. The search under a closer level is the Deep Permuter's.

`catch_up` is the same probe, search included, for a Deep Permuter pass over a function it would otherwise skip as
already finished: functions worked on before the probe learnt something get it too.
"""
import logging

from . import deep_permuter, opt_levels, profile_probe

# the plan and the -O levels (one more when the target shows the other instruction set) for the saved C and for the machine draft, the draft under its own settings, their widened
# sources' share, the apply rechecks, the levels of another compiler that came closest
PROBES = 2 * (profile_probe.MAX_PROBES + opt_levels.LEVELS_MAX + 1) + 1 + 2 * profile_probe.RESERVE + profile_probe.CHILD_PROBES + profile_probe.OTHER_LEVELS


def _search(net, proj, fn, probes):
    """The pass's own search: it stops with the autopilot's Stop, and logs its misses quietly."""
    stop = net.autopilots.get(proj['slug'], {}).get('stop')

    class Log:
        def __call__(self, text):
            # A miss per profile and function ("Profile X: score N") was nine tenths of a log that reached 4 GB; the
            # project's database keeps each one's score, and the probe's own summary line follows.
            miss = text.startswith('Profile ') and not text.startswith('Profile probe') and ': exact' not in text
            logging.getLogger('decompdecomp').log(logging.DEBUG if miss else logging.INFO, 'autopilot profile probe: %s', text)

        def progress(self, value):
            pass

        def check_cancel(self):
            if stop and stop.is_set():
                raise deep_permuter.SearchLimit('Stopped')
    return deep_permuter.Search(net, 2, probes, Log(), fn), stop


def _probed(net, agent, proj, fn, probes, call) -> bool:
    search, stop = _search(net, proj, fn, probes)
    try:
        return call(search, agent, proj, fn)
    except deep_permuter.SearchLimit:
        if stop and stop.is_set():
            raise
        return False


def run(net, agent, proj, fn):
    if not fn['best_source'] or not profile_probe.supported(net, proj):
        return False
    return _probed(net, agent, proj, fn, PROBES,
                   lambda search, *args: profile_probe.run(search, *args, fn['best_source'], climb=False))


def near_draft(net, agent, proj, fn) -> bool:
    """The few quick profiles for a draft that landed near (profile_probe.run_near_draft), in the draft stage."""
    score = fn['best_score'] if fn else None
    if score is None or not 0 < score <= profile_probe.DRAFT_NEAR or not profile_probe.supported(net, proj):
        return False
    return _probed(net, agent, proj, fn, profile_probe.DRAFT_PROBES + profile_probe.RESERVE,
                   profile_probe.run_near_draft)


def catch_up(net, slug, function_id, minutes, variants, log) -> bool:
    """The probe alone for one finished function of a Deep Permuter pass, held as a pass holds it. True on a match."""
    from ..network import NetworkError
    from .progress import ProgressMoved
    proj = net.project_row(slug)
    row = net.project_store(slug).one('SELECT name FROM functions WHERE id=? AND project_id=?', function_id, proj['id'])
    if row is None:
        return False
    name = row['name']
    fn = net._function(name, slug)

    def say(line):
        log(f'{name}: {line}')
    say.check_cancel = log.check_cancel
    say.progress = lambda value: None
    agent, _ = net.local_agent('permuter')
    search = deep_permuter.Search(net, minutes, variants, say, fn)
    search.compile_pool = getattr(log, 'compile_pool', None)
    try:
        if not search._hold(agent, fn, count_turn=False):
            return False
        try:
            source = deep_permuter._candidate_source(fn, fn['best_score'])
            return profile_probe.run(search, agent, proj, fn, source)
        finally:
            search._let_go(agent, fn)
    except (deep_permuter.SearchLimit, NetworkError, ProgressMoved) as error:
        say(f'Profile probe: {error}')
        return False
