"""The autopilot fits a matched look-alike's C to each open function that has one (twin_adapt.py does the fitting).

Same shape as profile_probe_autopilot: the pass already holds the function, has its Stop and runs only while the project is
being worked on. twin_drafts judges a close look-alike's C renamed and nothing else; most look-alikes also read other
members, store other constants or have a statement more or less, and need the settings the donor was built with, which are
often its own (a file built with `-g` among files built without).

DONORS look-alikes at least FLOOR similar, each fitted under its donor's settings (and with `-g` when that comes closer): at
most DONORS * 11 * twin_adapt.BUDGET compiles and a few to record. A function whose look-alikes, target and settings are those of an earlier try is skipped from its
durable record. An exact result is recorded with the donor's settings for this one function, never a range; any other is an
ordinary attempt under the function's own settings, saved only when it beats what is saved.

The function's own saved C is then fitted the same way, look-alike or not: the steps read only a source and the target. In 148 open
functions of six games it made 79 closer and 6 exact, 2.6 s each.

ROM mode, MIPS, as twin_drafts (ROADMAP).
"""
import hashlib
import logging

from .. import scoring, toolchains
from ..network import NetworkError
from ..project import compiler_for
from ..repair_feedback import trial as repair_trial
from . import (
    lookalike_profiles,
    twin_adapt,
    twin_calls,
    twin_drafts,
    twin_elsewhere,
    twin_evidence,
    twin_inlined,
    twin_packets,
    twin_shapes,
    twin_stores,
)

FLOOR = .7      # below this the donors measured shared a compiler's habits, not C
RATIO = .6      # sizes at most this far apart
DONORS = 2      # a third added one match in 200 for a fifth more compiles
ELSEWHERE = 2   # and this many more from the user's other games (twin_elsewhere.py)
REVISION = 14   # bump when the fit learns something: functions tried before get it too
RECORD = 'twin-fit:'
OWN = 'twin-own:'
STORES = 'twin-stores:'


def _settings(net, proj, fn):
    own = compiler_for(net.cfg(proj), fn['vram'], fn)
    return None if own.get('cmd') else {'toolchain': own.get('toolchain'), 'flags': list(own.get('flags') or ())}


def _key(fn, own, donors):
    parts = (REVISION, fn['target'], fn['relocs'], own, [(d['name'], d['matched_source'], s) for d, s in donors])
    return hashlib.sha256(repr(parts).encode()).hexdigest()


def run(net, agent, proj, fn) -> bool:
    """True when `fn` was matched. The caller holds its claim."""
    if not twin_drafts.enabled(net.cfg(proj)):
        return False
    context, stop = net._context(proj['id'], fn['unit']), net.autopilots.get(proj['slug'], {}).get('stop')
    return any(step(net, agent, proj, fn, context, stop) for step in (_look_alikes, _copies, _saved))


def _copies(net, agent, proj, fn, context, stop) -> bool:
    """The function's own best C with the matched functions its stores show inlined in it called (twin_stores.py), fitted to it. Before
    the fit of that C alone: calls of what the compiler inlined are closer to the original than any edit of what it made of them."""
    store = net.project_store(proj['id'])
    row = store.one('SELECT status,best_score,best_source FROM functions WHERE id=?', fn['id'])
    if proj['arch'] != 'mips' or row is None or row['status'] != 'open' or not row['best_score'] or not row['best_source'] or not fn['target'] \
            or stop is not None and stop.is_set():
        return False
    name = STORES + str(fn['id'])
    near = twin_stores.candidates(net, proj, fn, twin_evidence.words(fn['target'], bool(proj['big_endian'])))
    key = _key(fn, _settings(net, proj, fn), [({'name': '', 'matched_source': row['best_source']}, context['header']), *((d, 0) for d in near)])
    tried = store.one('SELECT value FROM settings WHERE key=?', name)
    if not near or tried is not None and tried['value'] == key:
        return False
    body, fit = None, twin_adapt.Fit(net, proj, fn, context['header'], stop=stop)
    try:
        found = twin_stores.copies(proj, fn, fit, near)
        starts = twin_calls.sources(fn, fit, twin_evidence.undescribed(row['best_source'], fn['name']), found) if found else []
        if starts:
            fit = twin_adapt.Fit(net, proj, fn, context['header'], stop=stop)
            body = fit.run(starts)
    except (ValueError, IndexError, KeyError):  # C its readers can't take apart
        logging.getLogger('decompdecomp').warning('twin stores: the saved C of %s', fn['name'], exc_info=True)
    if stop is not None and stop.is_set():
        return False
    if body is not None and (body.exact or body.score < row['best_score']):
        called = ', '.join(name for name in dict.fromkeys(copy.name for copy in found) if f'{name}_inline' in body.source)
        logging.getLogger('decompdecomp').info('autopilot twin fit: %s with %s called: %s, now %s in %s compiles', fn['name'], called,
                                               row['best_score'], body.score, fit.spent)
        if _save(net, agent, proj, fn, context, f'/* its saved C with {called} called, which the target has inlined, by autopilot */\n' + body.source,
                 fit.settings if body.exact else None):
            return True
    _remember(store, name, key)
    return False


def _saved(net, agent, proj, fn, context, stop) -> bool:
    """The function's own best C fitted to it. One that came closer is tried again as the new best, until nothing helps."""
    store = net.project_store(proj['id'])
    row = store.one('SELECT status,best_score,best_source FROM functions WHERE id=?', fn['id'])
    if proj['arch'] != 'mips' or row is None or row['status'] != 'open' or not row['best_score'] or not row['best_source'] or not fn['target'] \
            or stop is not None and stop.is_set():
        return False
    name = OWN + str(fn['id'])
    inside = twin_inlined.donors(net, proj, fn, twin_evidence.words(fn['target'], bool(proj['big_endian'])))
    # (a function inlined in this one may be matched later: that is a new try)
    key = _key(fn, _settings(net, proj, fn), [({'name': '', 'matched_source': row['best_source']}, context['header']), *((d, 0) for d in inside)])
    tried = store.one('SELECT value FROM settings WHERE key=?', name)
    if tried is not None and tried['value'] == key:
        return False
    source = twin_evidence.undescribed(row['best_source'], fn['name'])
    fit = twin_adapt.Fit(net, proj, fn, context['header'], stop=stop)
    try:
        body = fit.run([source])
        # and with matched functions the target has inlined called (twin_inlined.py), or its display lists from the target's words (twin_packets.py)
        steps = [lambda f: twin_inlined.sources(net, proj, fn, f, source, inside)] if inside else []
        if body is not None and not body.exact and twin_packets.wanted(fit):
            steps.append(lambda f: twin_packets.sources(f, source))
        for step in steps:
            if body is None or body.exact:
                break
            again = twin_adapt.Fit(net, proj, fn, context['header'], stop=stop)
            starts = step(again)
            made = again.run(starts) if starts else None
            if made is not None and (made.exact, -made.score) > (body.exact, -body.score):
                fit, body = again, made
    except (ValueError, IndexError, KeyError):  # C its readers can't take apart
        logging.getLogger('decompdecomp').warning('twin fit: the saved C of %s', fn['name'], exc_info=True)
        body = None
    if stop is not None and stop.is_set():
        return False
    if body is not None and (body.exact or body.score < row['best_score']):
        logging.getLogger('decompdecomp').info('autopilot twin fit: saved C of %s: %s, now %s in %s compiles', fn['name'],
                                               row['best_score'], body.score, fit.spent)
        if _save(net, agent, proj, fn, context, '/* its saved C fitted to the target by autopilot */\n' + body.source,
                 fit.settings if body.exact else None):
            return True
    _remember(store, name, key)
    return False


def _remember(store, name, key):
    from .trial_bookkeeping import count
    count(store, 'INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (name, key), 1,
          immediate=True)


def _look_alikes(net, agent, proj, fn, context, stop) -> bool:
    found = twin_drafts.look_alikes(net, proj, fn, context['header'], FLOOR, RATIO, DONORS, partial=True)
    # A mirror or the same routine in the other float width is no look-alike by its instructions: those come first.
    beside = twin_shapes.donors(net, proj, fn, context['header'])
    found = beside + [one for one in found if one[0]['name'] not in [b[0]['name'] for b in beside]]
    elsewhere = twin_elsewhere.closest(net, proj, fn, ELSEWHERE)
    if not found and not elsewhere:
        return False
    own = _settings(net, proj, fn)
    profiles = [_settings(net, proj, donor) for donor, *_ in found]
    store = net.project_store(proj['id'])
    options = [twin_elsewhere.options(net, proj, fn, donor) for donor, _ in elsewhere]
    key = _key(fn, own, [(donor, s) for (donor, *_), s in zip(found, profiles)] + [(d, s) for (d, _), s in zip(elsewhere, options)])
    name = RECORD + str(fn['id'])
    row = store.one('SELECT value FROM settings WHERE key=?', name)
    if row is not None and row['value'] == key:
        return False
    for (donor, similarity), tried in zip(elsewhere, options):
        if one := twin_elsewhere.look_alike(net, proj, fn, context['header'], donor, similarity):
            found.append(one)
            profiles.append(twin_elsewhere.closest_settings(net, proj, fn, one[2], tried))
    for (donor, similarity, sources, raw), settings in sorted(zip(found, profiles), key=lambda one: -one[0][1]):
        if settings == own or settings is None or not toolchains.installed(settings['toolchain'] or ''):
            settings = None
        fit = twin_adapt.Fit(net, proj, fn, context['header'], settings, stop=stop)
        try:
            starts = [twin_evidence.undescribed(source, fn['name']) for source in sources]
            body = fit.run(starts, twin_evidence.undescribed(raw, fn['name']))
            if body is not None and not body.exact and twin_packets.wanted(fit):  # (the look-alike sets other modes before it draws)
                again = twin_adapt.Fit(net, proj, fn, context['header'], settings, stop=stop)
                made = again.run(lists) if (lists := twin_packets.sources(again, starts[0])) else None
                if made is not None and (made.exact, -made.score) > (body.exact, -body.score):
                    fit, body = again, made
        except (ValueError, IndexError, KeyError):  # C its readers can't take apart costs only this look-alike
            logging.getLogger('decompdecomp').warning('twin fit: %s from %s', fn['name'], donor['name'], exc_info=True)
            continue
        if stop is not None and stop.is_set():
            return False
        if body is None:
            continue
        settings = fit.settings  # (the donor's, or those with `-g` where that was closer)
        logging.getLogger('decompdecomp').info('autopilot twin fit: %s from %s: %s in %s compiles', fn['name'], donor['name'],
                                               body.score, fit.spent)
        where = f' in {donor["project"]["name"]}' if 'project' in donor.keys() else ''
        note = f'/* fitted from the matched look-alike {donor["name"]}{where} ({similarity:.0%} similar) by autopilot'
        if settings and not body.exact:
            note += f'; {body.score} with the settings that one is built with: {settings["toolchain"]} {" ".join(settings["flags"])}'
        if _save(net, agent, proj, fn, context, note + ' */\n' + body.source, settings if body.exact else None):
            return True
    _remember(store, name, key)
    return False


def _save(net, agent, proj, fn, context, source, settings) -> bool:
    """Judged again and recorded: an exact result with its settings, another only when it is this function's best."""
    if settings:
        try:
            return bool(net.try_quietly(agent, lookalike_profiles.private(proj, fn, settings), fn, source,
                                        exact_only=True, synchronize=False)['matched'])
        except NetworkError:
            return False  # (matched meanwhile, or its boundary is under review)
    result = net._compile(proj, context['header'], source, fn)
    candidate, verdict, _ = net._evaluate(fn, proj, result.obj) if result.ok else (None, None, None)
    if candidate is None:
        return False
    diff = scoring.diff(net._target_obj(fn, proj), candidate)
    exact = bool(verdict if verdict is not None else diff.bytes_match)
    score = 0 if exact else max(1, diff.score)
    now = net.project_store(proj['id']).one('SELECT status, best_score FROM functions WHERE id=?', fn['id'])
    if now is None or now['status'] != 'open' or now['best_score'] is not None and score >= now['best_score']:
        return False
    with repair_trial({'kind': 'machine draft', 'family': 'twin_fit'}):
        net._record(fn, agent, score, source, context['version'], matched=exact,
                    effective_settings=getattr(result, 'effective_settings', None))
    return exact
