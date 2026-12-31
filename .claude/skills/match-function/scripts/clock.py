#!/usr/bin/env python3
"""How long this session has worked on its function, and how long since its score last improved: the hand-off clock.

The skill's hand-off rule ("only after 45 minutes with no improvement") uses the app's saved attempt and compiler
diagnostic metadata (score, original completion time, owner), not an agent's estimate. An improvement is a
judged score of this agent's below everything the function had before it (the saved best when the session began, and
every earlier saved measurement by anyone). Scores tried only in the isolated judge don't count: submit each new best to the app
(`compile_and_diff` or `compiler_experiments`), which also keeps it safe. Diagnostics affect this clock only, never
the function's saved best or match credit. Missing or incomplete history yields an advisory verdict.

    clock.py HOLDER                         the session setup.py made (dd-HOLDER/connection.json under
                                            $DD_SESSIONS_DIR, else /tmp)
    clock.py --slug S --function F --agent NAME --since UNIX_TIME [--home DIR]

Prints the minutes worked, the minutes since the last improvement, the best, and the verdict: "keep going" or
"hand-off allowed". Exit status 0 either way.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge  # noqa: E402
import setup  # noqa: E402  (where the session folders are)

HANDOFF_MINUTES = 45


def clock(scores, agent, started, now=None, minutes=HANDOFF_MINUTES):
    """The clock from saved measurements ({score, t, agent, kind}). `started`: when this session began on it."""
    now = time.time() if now is None else now
    rows = sorted((r for r in scores if r.get("score") is not None and r.get("t") is not None), key=lambda r: r["t"])
    before = [r["score"] for r in rows if r["t"] < started]
    best = min(before) if before else None
    start_best, last_improved, own, diagnostics = best, started, 0, 0
    for row in rows:
        if row["t"] < started:
            continue
        mine = row.get("agent") == agent
        diagnostics += mine and row.get('kind') == 'compiler_trial'
        own += mine and row.get('kind') != 'compiler_trial'
        if best is None or row["score"] < best:
            best = row["score"]
            if mine:
                last_improved = row["t"]
    worked = (now - started) / 60
    stalled = (now - last_improved) / 60
    allowed = worked >= minutes and stalled >= minutes
    return {"worked_min": round(worked, 1), "since_improvement_min": round(stalled, 1), "best": best,
            "start_best": start_best, "own_attempts": own, "own_diagnostics": diagnostics,
            "own_measurements": own + diagnostics,
            "verdict": "hand-off allowed" if allowed else "keep going",
            "wait_min": 0.0 if allowed else round(max(minutes - worked, minutes - stalled), 1)}


def session(holder):
    info = setup.read_session(setup.session_dir(setup.holder_name(holder)))
    return info["home"], info["slug"], info["function"], info.get("connection_name") or holder, info.get("started")


def measured_history(detail, since):
    """Validate the metadata contract without parsing tool prose or falling back to a compiling function view."""
    if not isinstance(detail, dict):
        detail = {}
    valid, reasons = [], detail.get('reasons', [])
    valid_reasons = isinstance(reasons, list) and all(isinstance(reason, str) for reason in reasons)
    reasons = list(reasons) if valid_reasons else ['The app returned invalid history reasons.']
    complete = (detail.get('version') == 1 and detail.get('complete') is True
                and detail.get('since') == since and valid_reasons)
    through = detail.get('through')
    snapshot = type(through) in (int, float) and math.isfinite(through) and through >= since
    if not snapshot:
        complete = False
    if not complete:
        reasons.append('Complete attempt and diagnostic metadata is unavailable; update the app or retry later.')
    if detail.get('pending') or detail.get('details_pending') or detail.get('scores_sampled'):
        complete = False
        reasons.append('The app returned pending or sampled history.')
    rows = detail.get('scores')
    if not isinstance(rows, list):
        return [], False, reasons
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get('t'), (int, float))
                or isinstance(row.get('t'), bool) or not math.isfinite(row['t'])
                or 'agent' not in row or 'score' not in row
                or row.get('kind') != 'baseline' and row.get('score') is not None
                    and (not isinstance(row.get('agent'), str) or not row['agent'].strip())
                or row.get('kind') not in ('baseline', 'attempt', 'compiler_trial')
                or row.get('kind') == 'baseline' and row['t'] >= since
                or row.get('kind') != 'baseline' and (not snapshot or not since <= row['t'] <= through)
                or row['score'] is not None and (type(row['score']) not in (int, float)
                    or not math.isfinite(row['score']) or row['score'] < 0)):
            complete = False
            reasons.append('The app returned an incomplete measurement.')
            continue
        valid.append(row)
    return valid, complete, list(dict.fromkeys(reasons))


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("holder", nargs="?")
    parser.add_argument("--slug")
    parser.add_argument("--function")
    parser.add_argument("--agent")
    parser.add_argument("--since", type=float)
    parser.add_argument("--home")
    args = parser.parse_args(argv)
    home, slug, function, agent, since = args.home, args.slug, args.function, args.agent, args.since
    if args.holder:
        home, slug, function, agent, started = session(args.holder)
        since = args.since or started
    if not (slug and function and agent and since):
        sys.exit("give a session HOLDER, or --slug, --function, --agent and --since")
    if not math.isfinite(since) or since < 0:
        sys.exit('give a finite session start time')
    detail = judge.App(home).work_history(slug, function, since)
    scores, complete, reasons = measured_history(detail, since)
    # A delayed response describes progress as of its snapshot, not the minutes spent waiting for it.
    now = min(time.time(), detail['through']) if complete else time.time()
    result = clock(scores, agent, since, now=now)
    result['history_complete'] = complete
    if not complete:
        result.update(verdict='advisory only', wait_min=None)
    if reasons:
        result['note'] = '; '.join(reasons)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
