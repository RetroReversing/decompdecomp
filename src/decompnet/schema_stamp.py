"""Run a database's schema setup once per version of the code that writes it, not once per object that needs it.

Every `RepairFeedback` and every `repair_outcomes.prepare` used to open a write transaction that re-ran its DDL
(`DROP VIEW` / `CREATE VIEW`, `CREATE TABLE IF NOT EXISTS`, triggers). On a running Deep Permuter that was 700 such
transactions in half an hour, each holding the project's single writer for most of a second while using ~10 ms of
CPU, and every DDL commit also made each other connection reparse the schema. A stamp in `settings` records that
the setup already ran for this exact code, so a later start only reads it. The stamp is the SHA-256 of the files
that define the schema, so editing them re-runs the setup on the next start with no version to remember to bump.
"""
import functools
import hashlib
from pathlib import Path

PREFIX = 'schema-stamp:'


@functools.lru_cache(maxsize=None)
def digest(*modules):
    """The SHA-256 of the named modules' source files (names relative to the decompnet package)."""
    root = Path(__file__).parent
    sha = hashlib.sha256()
    for name in modules:
        sha.update(name.encode() + b'\0' + (root / name).read_bytes() + b'\0')
    return sha.hexdigest()


def current(store, name, *modules):
    """Whether `name`'s setup already ran for the code in `modules`."""
    row = store.one('SELECT value FROM settings WHERE key=?', PREFIX + name)
    return row is not None and row['value'] == digest(*modules)


def stamp(db, name, *modules):
    """Record, inside the setup's own transaction `db`, that it ran for the code in `modules`."""
    db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)', (PREFIX + name, digest(*modules)))


def ensure(store, ready, name, modules, setup):
    """Run `setup(db)` on this store once per version of the code in `modules`, and remember it in `ready`.

    `ready` must be a WeakSet: a plain set of Stores kept every project it named open until the app quit, readers and
    caches included (project_files._close never closes a store something else holds). A closed project is a new Store
    when it opens again, so without the stamp each reopening would queue for the project's writer just to find its
    tables there."""
    if store in ready:
        return store
    if current(store, name, *modules):
        # After the commit: inside a transaction that rolls back, the stamp read here is undone with it.
        store.after_commit(lambda: ready.add(store))
        return store
    # The database writer already serializes schema initialization. A separate initializer mutex would invert the
    # order when called inside a transaction.
    with store.tx() as db:
        if store in ready:
            return store
        setup(db)
        stamp(db, name, *modules)
        store.after_commit(lambda: ready.add(store))
    return store
