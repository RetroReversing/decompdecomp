"""Saved judging progress for the hand-off clock, separate from scored attempts and UI credit.

Compiler diagnostics deliberately save no attempt. Their original owner and completion time still matter when
deciding whether a worker has stopped improving. Reading this metadata never prepares or judges a candidate.
"""
import json
import math
import time

from . import compiler_trial_storage, project_labels

MAX_EVENTS = 10000


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def read(net, slug, name, since):
    """Return an unsampled baseline and bounded session events; missing evidence cannot authorize hand-off."""
    try:
        since = float(since)
    except (TypeError, ValueError):
        raise ValueError('Give a finite session start time.') from None
    if not math.isfinite(since) or since < 0:
        raise ValueError('Give a finite session start time.')
    fn = net._function(name, slug)
    store = net.project_store(fn['project_id'])
    through = time.time()
    pending_at_start = tuple(getattr(net, '_compiler_experiments_running', {}))
    reasons, events = [], []
    baseline = store.one('SELECT MIN(score) AS best FROM attempts WHERE function_id=? AND created_at<? '
                         'AND score>=0', fn['id'], since)['best']
    attempts = store.all('SELECT id,agent_id,score,created_at FROM attempts WHERE function_id=? '
                         'AND (created_at>=? OR created_at IS NULL) ORDER BY id LIMIT ?',
                         fn['id'], since, MAX_EVENTS + 1)
    if len(attempts) > MAX_EVENTS:
        reasons.append('The session attempt history exceeds the metadata limit.')
    for row in attempts[:MAX_EVENTS]:
        if not number(row['created_at']):
            reasons.append('An attempt has no completion time.')
            continue
        events.append(dict(row, kind='attempt'))

    # This reader already handles both the old project table and the durable per-project sidecar.
    # Do not expose the record's source, header, configuration or rendered compiler output.
    try:
        trials = compiler_trial_storage.rows(store, fn['project_id'], function=fn['id'], metadata_only=True)
    except (ValueError, KeyError, TypeError):
        trials = []
        reasons.append('Saved compiler diagnostic metadata is unavailable.')
    for row in trials:
        at = row['created_at']
        if not number(at):
            reasons.append('A compiler diagnostic has no completion time.')
            continue
        current = at >= since
        try:
            saved = compiler_trial_storage.rows(store, fn['project_id'], function=fn['id'], trial_ids={row['id']})
            record = json.loads(saved[0]['record'])
            result = record['result']
            if (not isinstance(result, dict) or 'score' not in result or result.get('pending')
                    or type(result.get('exact')) is not bool):
                raise ValueError('No completed structured result')
            score = 0 if result.get('exact') is True else result['score']
            if score is not None and (not number(score) or score < 0):
                raise ValueError('Invalid score')
        except (ValueError, TypeError, KeyError, IndexError):
            # Old PROJECT diagnostics were prose only. They cannot be parsed into evidence, but an ancient
            # unsupported record must not make every future session permanently incomplete.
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
    owners = project_labels.names(net, (row['agent_id'] for row in events))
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
            'scores': scores, 'complete': not reasons, 'reasons': list(dict.fromkeys(reasons))}
