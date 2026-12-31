"""Saved C judged again after a judge fix changed what it accepts.

A saved best keeps the score of the judge that gave it, and the passes that follow trust that score (library_round.py
judges the unchanged C not at all). So a fix to the judge found nothing by itself: after the N64 module judge stopped
refusing every call into the resident program, about 200 of 450 open functions of two games were exact with their saved C,
and Autopilot went past all of them.

The console says which functions a judge fix could affect (`Console.judge_revision`, `Console.judge_fix`); only those
are judged, once. An exact result is saved as any match is; another score replaces the stored one, the source stays.
Autopilot does it first, and so do Check again and the check before helpers start. ROM mode: an imported project's scores
are objdiff's, taken from its own build. Penalty changes are another thing (score_version.py).
"""
import logging
import time

from .. import toolchains
from ..forks.project import ForkError
from ..network import NetworkError
from ..project import compiler_for

KEY = 'judge_revision'     # project config: the console's newest judge fix the saved C was judged again for
DONE = 'judge-rescore:'    # settings: a function already judged again, until the project is (a Stop resumes after it)


def pending(net, proj) -> list[int]:
    """The open functions whose saved C a judge fix could affect and that were not judged since, smallest first.

    A project with none is marked, so later runs read its settings and nothing else."""
    if not net.is_rom(proj) or proj['slug'] in net.links:  # (a room member's matches come from the host)
        return []
    cfg = net.cfg(proj)
    console = net.console(proj)
    seen = cfg.get(KEY, 0)
    if seen >= console.judge_revision:
        return []
    store = net.project_store(proj['id'])
    done = {row['key'][len(DONE):]: int(row['value']) for row in
            store.all('SELECT key, value FROM settings WHERE key >= ? AND key < ?', DONE, DONE[:-1] + ';')}
    found = []
    for row in store.all("SELECT id, name, vram, size, target, relocs, meta, rom_offset FROM functions WHERE "
                         "project_id=? AND status='open' AND best_source IS NOT NULL AND gone_mark IS NULL "
                         "ORDER BY n_insns, vram", proj['id']):
        fix = console.judge_fix(dict(row), cfg)
        if fix > seen and fix > done.get(str(row['id']), 0):
            found.append(row['id'])
    if not found:
        _finish(net, proj, console.judge_revision)
    return found


def _finish(net, proj, revision):
    net._update_cfg(proj['slug'], lambda cfg: cfg.update({KEY: revision}), synchronize=False)
    with net.project_store(proj['id']).tx() as db:
        db.execute('DELETE FROM settings WHERE key >= ? AND key < ?', (DONE, DONE[:-1] + ';'))


def run(net, proj, ids, *, stopped=lambda: False, progress=lambda done, matched: None) -> tuple[int, int]:
    """Judge `ids` (from `pending`) again: (matched, stored scores changed). One claimed by somebody, or that could not
    be judged, is left for a later run."""
    if not ids:
        return 0, 0
    agent, _ = net.local_agent('autopilot')
    revision = net.console(proj).judge_revision
    matched = changed = left = 0
    for done, fid in enumerate(ids, 1):
        if stopped():
            break
        try:
            outcome = _one(net, agent, proj, fid)
        except (NetworkError, ForkError) as error:  # (under boundary review, matched meanwhile)
            logging.getLogger('decompdecomp').info('judging saved C again: %s', error)
            outcome = None
        except Exception:  # (one odd function must not stop the rest; it is tried again)
            logging.getLogger('decompdecomp').warning('judging saved C again: function %s of %s', fid, proj['slug'],
                                                      exc_info=True)
            outcome = None
        if outcome is None:
            left += 1
        else:
            matched += outcome == 'matched'
            changed += outcome == 'changed'
            with net.project_store(proj['id']).tx() as db:
                db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)', (f'{DONE}{fid}', str(revision)))
        progress(done, matched)
    else:
        if not left:
            _finish(net, proj, revision)
    if matched or changed:
        with net.project_store(proj['id']).tx() as db:
            net._event(db, proj['id'], agent.id, 'analysis', said(matched, changed))
    return matched, changed


def said(matched, changed) -> str:
    return (f"saved C judged again after a judge fix: {matched:,} function{'' if matched == 1 else 's'} matched, "
            f"{changed:,} saved score{'' if changed == 1 else 's'} updated")


def _one(net, agent, proj, fid) -> str | None:
    """'matched', 'changed' or 'same'; None: not judged."""
    from . import autopilot_claims
    store = net.project_store(proj['id'])
    identities = autopilot_claims.identities(net, store)
    now = time.time()
    with store.tx() as db:
        autopilot_claims.expire(net, db, fid, identities)
        fn = db.execute('SELECT * FROM functions WHERE id=?', (fid,)).fetchone()
        if fn is None or fn['status'] != 'open' or not fn['best_source']:
            return 'same'
        if db.execute('SELECT 1 FROM claims WHERE function_id=?', (fid,)).fetchone():
            return None  # (its holder's work stays as it is)
        db.execute('INSERT INTO claims VALUES(?,?,?,?)', (fid, agent.id, now, now + 300))
    try:
        own = compiler_for(net.cfg(proj), fn['vram'], fn)
        if not own.get('cmd') and not toolchains.installed(own.get('toolchain') or ''):
            return None
        source = net._source_of(fn)
        result = net.try_quietly(agent, proj, fn, source, exact_only=True, synchronize=False)
        if result['matched']:
            return 'matched'
        score, stored = result['score'], fn['best_score']
        if score is None or score == stored:  # (C that no longer compiles keeps the score it had)
            return 'same'
        if stored is not None and score > stored:
            # The stored score is one the judge no longer gives. The source stays the best, and goes into the history
            # too, since a lower-scoring one may now take its place.
            net._record(fn, agent, score, source, net._context(proj['id'], fn['unit'])['version'], via='autopilot',
                        best=False)
        with store.tx() as db:
            updated = db.execute("UPDATE functions SET best_score=? WHERE id=? AND status='open' AND best_score IS ? "
                                 'AND best_source IS ?', (score, fid, stored, fn['best_source'])).rowcount
        return 'changed' if updated else 'same'
    finally:
        with store.tx() as db:
            db.execute('DELETE FROM claims WHERE function_id=? AND agent_id=?', (fid, agent.id))
