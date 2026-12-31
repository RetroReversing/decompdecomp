"""Durable compiler experiments with a separate SQLite writer per project."""
import json
import math
import threading
from pathlib import Path

from ..large_text_storage import install
from ..store import IN_MEMORY
from .transcript_storage import TranscriptStore

SUFFIX = '.compiler-trials.sqlite3'
TABLE = 'compiler_trial_evidence'
MEASUREMENTS = 'compiler_trial_measurements'
PENDING = 'compiler-trial-payload-cleanup'
_open_lock = threading.Lock()


def path(store):
    return Path(store.path + SUFFIX)


def legacy_table(store):
    return store.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", TABLE)


def install_table(db, *, legacy=False):
    project = ' REFERENCES projects(id) ON DELETE CASCADE' if legacy else ''
    function = ' REFERENCES functions(id) ON DELETE CASCADE' if legacy else ''
    db.execute(f'CREATE TABLE IF NOT EXISTS {TABLE}('
               f'id TEXT PRIMARY KEY,project_id INTEGER NOT NULL{project},'
               f'function_id INTEGER NOT NULL{function},agent_id INTEGER NOT NULL,'
               'record TEXT NOT NULL,created_at REAL NOT NULL)')
    install(db, (TABLE,))
    install_measurements(db)


def install_measurements(db):
    db.execute(f'CREATE TABLE IF NOT EXISTS {MEASUREMENTS}('
               f'trial_id TEXT PRIMARY KEY REFERENCES {TABLE}(id) ON DELETE CASCADE,'
               'project_id INTEGER NOT NULL,function_id INTEGER NOT NULL,agent_id INTEGER NOT NULL,'
               'score NUMERIC,score_known INTEGER NOT NULL,created_at REAL NOT NULL)')
    db.execute(f'CREATE INDEX IF NOT EXISTS compiler_measurements_function '
               f'ON {MEASUREMENTS}(project_id,function_id,created_at)')
    db.execute(f'CREATE INDEX IF NOT EXISTS compiler_measurements_minimum '
               f'ON {MEASUREMENTS}(project_id,function_id,score_known,score,created_at)')


def measurement(result):
    """A completed structured score, or an explicit unknown; never infer it from rendered tool output."""
    if (not isinstance(result, dict) or 'score' not in result or result.get('pending')
            or type(result.get('exact')) is not bool):
        return None, False
    score = 0 if result['exact'] else result['score']
    known = score is None or type(score) in (int, float) and math.isfinite(score) and score >= 0
    return (score if known else None), known


def work_rows(store, pid, function, since, limit, legacy_limit):
    """Bounded clock metadata and compact pre-session minima; frozen C/config payloads stay unloaded."""
    selected = ([store] if legacy_table(store) else [])
    archive = sidecar(store)
    if archive is not None:
        selected.append(archive)
    current, older, baseline = {}, {}, None
    for source in selected:
        compact = source.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", MEASUREMENTS)
        if compact:
            row = source.one(f'SELECT MIN(score) AS best FROM {MEASUREMENTS} WHERE project_id=? '
                             'AND function_id=? AND created_at<? AND score_known=1', pid, function, since)
            if row['best'] is not None:
                baseline = row['best'] if baseline is None else min(baseline, row['best'])
        fields = ('m.score,m.score_known' if compact else 'NULL AS score,NULL AS score_known')
        join = f' LEFT JOIN {MEASUREMENTS} m ON m.trial_id=t.id' if compact else ''
        legacy = 'm.trial_id IS NULL' if compact else '1'
        query = (f'SELECT t.id,t.function_id,t.agent_id,t.created_at,{fields},'
                 f"CASE WHEN {legacy} THEN CASE WHEN typeof(t.record)='blob' THEN p.raw_bytes "
                 'ELSE length(CAST(t.record AS BLOB)) END ELSE 0 END AS record_bytes '
                 f'FROM {TABLE} t'+join+f" LEFT JOIN text_payloads p ON p.hash=CASE WHEN {legacy} "
                 "AND typeof(t.record)='blob' THEN lower(hex(t.record)) END "
                 'WHERE t.project_id=? AND t.function_id=? ')
        for row in source.all(query+'AND (t.created_at>=? OR t.created_at IS NULL) '
                              'ORDER BY t.created_at DESC,t.id DESC LIMIT ?', pid, function, since, limit + 1):
            current[row['id']] = row
        # Bound the candidates before looking for missing old summaries. Filtering missing summaries in SQL
        # before LIMIT would scan an arbitrarily long modern history just to discover it has no old payloads.
        for row in source.all(query+'AND t.created_at<? '+
                              'ORDER BY t.created_at DESC,t.id DESC LIMIT ?', pid, function, since, legacy_limit):
            if row['score_known'] is None:
                older[row['id']] = row
    order = lambda row: (row['created_at'] if type(row['created_at']) in (int, float) else float('inf'), row['id'])
    return {'baseline': baseline,
            'current': sorted(current.values(), key=order, reverse=True)[:limit + 1],
            'older': sorted(older.values(), key=order, reverse=True)[:legacy_limit]}


class TrialStore(TranscriptStore):
    def _initialize(self):
        super()._initialize()
        install_table(self.conn)
        self.conn.execute(f'CREATE INDEX IF NOT EXISTS compiler_trials_function '
                          f'ON {TABLE}(project_id,function_id,created_at)')


def sidecar(store, *, create=False):
    with _open_lock:
        opened = getattr(store, '_compiler_trial_store', None)
        if opened is None and (create or path(store).is_file()):
            opened = store._compiler_trial_store = TrialStore(
                IN_MEMORY if store.path == IN_MEMORY else path(store),
                repair_archive=store.conn.repair_archive)
        return opened


def rows(store, pid, *, function=None, trial_ids=None, newest=None):
    conditions, args = ['project_id=?'], [pid]
    if function is not None:
        conditions.append('function_id=?')
        args.append(function)
    if trial_ids is not None:
        conditions.append('id IN (SELECT value FROM json_each(?))')
        args.append(json.dumps(sorted(trial_ids)))
    query = f'SELECT id,function_id,agent_id,record,created_at FROM {TABLE} WHERE ' + ' AND '.join(conditions)
    query += ' ORDER BY created_at DESC,id DESC'
    if newest is not None:
        query += ' LIMIT ?'
        args.append(newest)
    # Read the source first so a batch that moves between the two reads can
    # appear twice, but cannot disappear from both snapshots.
    found = {row['id']: row for row in store.all(query, *args)} if legacy_table(store) else {}
    if archive := sidecar(store):
        found.update((row['id'], row) for row in archive.all(query, *args))
    ordered = sorted(found.values(), key=lambda row: (row['created_at'], row['id']), reverse=True)
    return ordered[:newest]


def migrate(store, log):
    """Copy compressed bytes in restartable batches before reclaiming legacy payloads."""
    from ..payload_links import collect, indexed, release
    from .maintenance import checkpoint

    moved = 0
    if legacy_table(store) and store.one(f'SELECT 1 FROM main.{TABLE} LIMIT 1'):
        target = sidecar(store, create=True)
        while True:
            log.check_cancel()
            log.progress({'phase': 'Moving saved compiler experiments', 'done': moved, 'total': None})
            with store.tx(wait=log.check_cancel) as db:
                # Bounded by row count and compressed bytes. A large individual
                # payload still advances the migration on its own.
                batch = db.execute(f"SELECT t.rowid, COALESCE(s.stored_bytes,length(CAST(t.record AS BLOB))) AS size "
                                   f"FROM main.{TABLE} t LEFT JOIN payload_sizes s "
                                   "ON s.hash=CASE WHEN typeof(t.record)='blob' THEN lower(hex(t.record)) END "
                                   "ORDER BY t.rowid LIMIT 64").fetchall()
                if not batch:
                    break
                selected, size = [], 0
                for row in batch:
                    if selected and size + row['size'] > 4 * 1024 * 1024:
                        break
                    selected.append(row)
                    size += row['size']
                hashes = []
                with target.tx(wait=log.check_cancel) as archive:
                    for item in selected:
                        row = db.execute(f'SELECT * FROM main.{TABLE} WHERE rowid=?',
                                         (item['rowid'],)).fetchone()
                        inserted = archive.execute(
                            f'INSERT OR IGNORE INTO {TABLE} VALUES(?,?,?,?,?,?)', tuple(row)).rowcount
                        if store.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", MEASUREMENTS):
                            measured = db.execute(f'SELECT * FROM {MEASUREMENTS} WHERE trial_id=?', (row['id'],)).fetchone()
                            if measured:
                                archive.execute(f'INSERT OR IGNORE INTO {MEASUREMENTS} VALUES(?,?,?,?,?,?,?)', tuple(measured))
                        if isinstance(row['record'], bytes):
                            key = row['record'].hex()
                            hashes.append(key)
                            if inserted:
                                blob = db.execute('SELECT hash,payload,raw_bytes FROM text_payloads WHERE hash=?',
                                                  (key,)).fetchone()
                                if blob is None:
                                    raise ValueError('A saved compiler experiment is missing its payload. Restore a database backup.')
                                archive.execute('INSERT OR IGNORE INTO text_payloads VALUES(?,?,?)', tuple(blob))
                # The destination commits first. Replaying after an interruption
                # keeps IDs stable and will only remove rows already copied.
                db.executemany(f'DELETE FROM {TABLE} WHERE rowid=?', ((row['rowid'],) for row in selected))
                if hashes and not indexed(db):
                    db.execute('INSERT OR IGNORE INTO settings VALUES(?,?)', (PENDING, '1'))
                else:
                    release(db, hashes)
                moved += len(selected)
            checkpoint()
    if store.one('SELECT 1 FROM settings WHERE key=?', PENDING):
        collect(store, log)
        with store.tx(wait=log.check_cancel) as db:
            db.execute('DELETE FROM settings WHERE key=?', (PENDING,))
    return moved
