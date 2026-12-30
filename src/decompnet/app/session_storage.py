"""Initialize project-owned session history without moving the shared helper registry."""
import weakref

from .. import schema_stamp

SCHEMA_MODULES = ('app/session_storage.py', 'app/session_history.py', 'app/agents.py')


def _setup(db):
    from .agents import SCHEMA
    from .session_history import prepare as revisions
    # Helper configuration/identity stays in the catalog; only sessions move.
    for statement in SCHEMA[1:]:db.execute(statement)
    columns = {r[1] for r in db.execute('PRAGMA table_info(helper_sessions)')}
    if 'usage_coverage' not in columns:
        db.execute("ALTER TABLE helper_sessions ADD COLUMN usage_coverage TEXT NOT NULL DEFAULT 'unknown'")
    for column in ('account_id', 'account_name'):
        if column not in columns:
            db.execute(f"ALTER TABLE helper_sessions ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
    revisions(db)


def prepare(net, project):
    ready = net.__dict__.setdefault('_session_storage_ready', weakref.WeakSet())
    return schema_stamp.ensure(net.project_store(project), ready, 'session-storage', SCHEMA_MODULES, _setup)
