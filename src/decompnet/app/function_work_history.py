"""Saved judging progress for the hand-off clock, separate from scored attempts and UI credit.

Compiler diagnostics deliberately save no attempt. Their original owner and completion time still matter when
deciding whether a worker has stopped improving. Reading this metadata never prepares or judges a candidate.
"""
import json
import math
import sqlite3
import time

from . import compiler_trial_storage, project_labels

MAX_EVENTS = 10000
MAX_LEGACY_PAYLOADS = 64
MAX_LEGACY_BYTES = 4 * 1024 * 1024


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def session_start(since):
    try:
        since = float(since)
    except (TypeError, ValueError):
        raise ValueError('Give a finite session start time.') from None
    if not math.isfinite(since) or since < 0:
        raise ValueError('Give a finite session start time.')
    return since


def read(net, slug, name, since):
    """Return saved metadata without entering the function-detail/draft/judge paths."""
    since = session_start(since)
    fn = net._function(name, slug)
    store = net.project_store(fn['project_id'])
    return for_function(net, store, fn, since)


def for_function(net, store, fn, since):
    """The same bounded measurement timeline for the metadata API and server hand-off gate."""
    since = session_start(since)
    through = time.time()
    pending_at_start = tuple(getattr(net, '_compiler_experiments_running', {}))
    reasons, events = [], []
    baseline = store.one('SELECT MIN(score) AS best FROM attempts WHERE function_id=? AND created_at<? '
                         'AND score>=0', fn['id'], since)['best']
    if baseline is not None and not number(baseline):
        baseline = None
        reasons.append('The pre-session attempt baseline is invalid.')
    attempts = store.all('SELECT id,agent_id,score,score_before,created_at FROM attempts WHERE function_id=? '
                         'AND (created_at>=? OR created_at IS NULL) ORDER BY id LIMIT ?',
                         fn['id'], since, MAX_EVENTS + 1)
    if len(attempts) > MAX_EVENTS:
        reasons.append('The session attempt history exceeds the metadata limit.')
    for row in attempts[:MAX_EVENTS]:
        if not number(row['created_at']) or not since <= row['created_at'] <= through:
            reasons.append('An attempt has no completion time in the snapshot window.')
            continue
        events.append(dict(row, kind='attempt'))
    if baseline is None:
        inherited = next((r['score_before'] for r in attempts
                          if number(r['score_before']) and r['score_before'] >= 0), None)
        if inherited is not None:
            baseline = inherited
        elif not attempts:
            # With no scored submission in this window the saved best still predates its diagnostics.
            baseline = dict(fn).get('best_score')

    # New receipts carry compact scores. Only a bounded number/size of older receipts need their frozen
    # payload decoded; session measurements take priority over optional pre-session legacy baselines.
    try:
        trials = compiler_trial_storage.work_rows(store, fn['project_id'], fn['id'], since,
                                                  MAX_EVENTS, MAX_LEGACY_PAYLOADS)
    except (ValueError, KeyError, TypeError, sqlite3.Error):
        trials = {'baseline': None, 'current': [], 'older': []}
        reasons.append('Saved compiler diagnostic metadata is unavailable.')
    if trials['baseline'] is not None and (not number(trials['baseline']) or trials['baseline'] < 0):
        reasons.append('The pre-session diagnostic baseline is invalid.')
    elif trials['baseline'] is not None:
        baseline = trials['baseline'] if baseline is None else min(baseline, trials['baseline'])
    if len(trials['current']) > MAX_EVENTS:
        reasons.append('The session diagnostic history exceeds the metadata limit.')
    decoded, remaining = 0, MAX_LEGACY_BYTES
    for row, current in ([(r, True) for r in trials['current'][:MAX_EVENTS]]
                         + [(r, False) for r in trials['older']]):
        at = row['created_at']
        if not number(at) or current and not since <= at <= through:
            reasons.append('A compiler diagnostic has no completion time in the snapshot window.')
            continue
        score, known = row['score'], row['score_known']
        if known is None:
            size = row['record_bytes']
            if (decoded >= MAX_LEGACY_PAYLOADS or type(size) is not int or size < 0 or size > remaining):
                if current:
                    reasons.append('The session diagnostic payload budget is incomplete.')
                continue
            decoded += 1
            remaining -= size
            try:
                saved = compiler_trial_storage.rows(store, fn['project_id'], function=fn['id'], trial_ids={row['id']})
                score, known = compiler_trial_storage.measurement(json.loads(saved[0]['record'])['result'])
            except (ValueError, TypeError, KeyError, IndexError, sqlite3.Error):
                known = False
        if not known:
            # Timestamped legacy/unsupported evidence outside this claim does not poison future claims.
            if current:
                reasons.append('A session compiler diagnostic has no completed structured score.')
            continue
        if current:
            events.append({'id': row['id'], 'agent_id': row['agent_id'], 'score': score,
                           'created_at': at, 'kind': 'compiler_trial'})
        elif score is not None:
            baseline = score if baseline is None else min(baseline, score)
    if len(events) > MAX_EVENTS:
        events = events[:MAX_EVENTS]
        reasons.append('The session measurement history exceeds the metadata limit.')
    if baseline is not None and (not number(baseline) or baseline < 0):
        baseline = None
        reasons.append('The inherited score is invalid.')
    diagnostic_owners = [r['agent_id'] for r in trials['current'][:MAX_EVENTS]
                         if number(r['created_at']) and since <= r['created_at'] <= through]
    owners = project_labels.names(net, [r['agent_id'] for r in events] + diagnostic_owners)
    diagnostic_counts = {}
    for aid in diagnostic_owners:
        if name := owners.get(aid):
            diagnostic_counts[name] = diagnostic_counts.get(name, 0) + 1
    scores = [] if baseline is None else [{'id': 'baseline', 'kind': 'baseline', 'score': baseline,
                                          't': since - 1, 'agent': None}]
    for row in sorted(events, key=lambda row: (row['created_at'], row['kind'], str(row['id']))):
        score = row['score']
        if score is not None and (not number(score) or score < 0):
            reasons.append('A session measurement has an invalid score.')
            continue
        owner = owners.get(row['agent_id'])
        if owner is None and score is not None:
            reasons.append('A session measurement has no known owner.')
        scores.append({'id': row['id'], 'kind': row['kind'], 'score': score,
                       't': row['created_at'], 'agent': owner})
    pending = pending_at_start + tuple(getattr(net, '_compiler_experiments_running', {}))
    if any(pid == fn['project_id'] and fid == fn['id'] for pid, fid, _ in pending):
        reasons.append('A compiler diagnostic is still running.')
    return {'version': 1, 'function': fn['name'], 'since': since, 'through': through,
            'scores': scores, 'diagnostic_counts': diagnostic_counts,
            'complete': not reasons, 'reasons': list(dict.fromkeys(reasons))}


def timing(history, agent, started, now=None):
    """Strict improvements over every earlier known measurement, credited only to the original owner."""
    now = min(time.time() if now is None else now, history['through'])
    before = [r['score'] for r in history['scores'] if r['t'] < started and r['score'] is not None]
    best = min(before) if before else None
    inherited, last = best, started
    for row in sorted(history['scores'], key=lambda row: row['t']):
        if row['t'] < started or row['score'] is None:
            continue
        if best is None or row['score'] < best:
            best = row['score']
            if row['agent'] == agent:
                last = row['t']
    return {'best': best, 'inherited_best': inherited, 'quiet_minutes': max(0.0, (now - last) / 60),
            'recorded_diagnostics': history.get('diagnostic_counts', {}).get(agent, 0), 'complete': history['complete']}
