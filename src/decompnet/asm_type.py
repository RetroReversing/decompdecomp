"""Which matched functions are "Inline asm": byte-identical, but from C that holds inline assembly.

Such a function keeps status `matched` (its bytes are the game's, so no agent, twin or check may reopen or replace it,
and every reader that asks for exact code still finds it) and `functions.inline_asm` says how many instructions of
assembly its source has. Every count of what is matched *in C* leaves those out and shows them on their own.

The number is read from the source and its shared header (inline_asm.amount), never told by whoever sends the source:
a trigger marks a function unread (-1) whenever its matched source changes, in any way there is, and `settle` reads
the marked ones before that same transaction commits (Store._transaction). So no writer has to remember to.
"""

from __future__ import annotations

import json

from . import inline_asm

UNREAD = -1
# SQL conditions on `functions`
IN_C = "inline_asm <= 0"
HAS_ASM = "inline_asm > 0"

TRIGGERS = f"""
CREATE TRIGGER IF NOT EXISTS functions_asm_insert AFTER INSERT ON functions
WHEN NEW.status='matched' AND NEW.matched_source IS NOT NULL
BEGIN UPDATE functions SET inline_asm={UNREAD} WHERE id=NEW.id; END;
CREATE TRIGGER IF NOT EXISTS functions_asm_update AFTER UPDATE OF status,matched_source ON functions
WHEN OLD.status IS NOT NEW.status OR OLD.matched_source IS NOT NEW.matched_source
BEGIN UPDATE functions SET inline_asm=CASE WHEN NEW.status='matched' AND NEW.matched_source IS NOT NULL
  THEN {UNREAD} ELSE 0 END WHERE id=NEW.id; END;
CREATE INDEX IF NOT EXISTS idx_functions_asm_unread ON functions(id) WHERE inline_asm={UNREAD};
CREATE INDEX IF NOT EXISTS idx_functions_asm ON functions(project_id) WHERE inline_asm>0;
CREATE INDEX IF NOT EXISTS idx_functions_needs_asm ON functions(project_id) WHERE instr(meta,'"needs_asm"')>0;
"""


READ = "inline-asm-type-read"  # the setting that says the matches from before this column were read


def install(db) -> None:
    """The triggers, and once each match there was before them read."""
    db.executescript(TRIGGERS)
    db.execute("SAVEPOINT inline_asm_type")
    try:
        if db.execute("SELECT 1 FROM settings WHERE key=?", (READ,)).fetchone() is None:
            db.execute(f"UPDATE functions SET inline_asm={UNREAD} WHERE status='matched' AND matched_source IS NOT NULL")
            db.execute("INSERT INTO settings(key,value) VALUES(?,'1')", (READ,))
        settle(db)
    except BaseException:
        db.execute("ROLLBACK TO inline_asm_type")
        db.execute("RELEASE inline_asm_type")
        raise
    db.execute("RELEASE inline_asm_type")


def settle(db) -> int:
    """Read the marked functions' sources. Returns how many there were."""
    ids = [r[0] for r in db.execute(f"SELECT id FROM functions WHERE inline_asm={UNREAD}").fetchall()]
    projects: dict[int, tuple[str, str]] = {}
    headers: dict[tuple[int, str], str] = {}
    for fid in ids:
        row = db.execute("SELECT project_id,unit,matched_source FROM functions WHERE id=?", (fid,)).fetchone()
        pid = row["project_id"]
        if pid not in projects:
            found = db.execute("SELECT root,config FROM projects WHERE id=?", (pid,)).fetchone()
            projects[pid] = (_kind(found["config"]), found["root"]) if found is not None else ("", "")
        kind, root = projects[pid]
        source, context = row["matched_source"] or "", ""
        if kind == "fork":
            from .app.forkengine import header_assembly, without_asm_names
            source, context = without_asm_names(source), header_assembly(root) if root and source else ""
        elif source:
            key = (pid, row["unit"] or "")
            if key not in headers:
                headers[key] = _header(db, *key)
            context = headers[key]
        db.execute("UPDATE functions SET inline_asm=? WHERE id=?", (inline_asm.amount(source, context), fid))
    return len(ids)


def _kind(config: str | None) -> str:
    try:
        return json.loads(config or "{}").get("kind") or ""
    except (AttributeError, ValueError):
        return ""


def _header(db, pid: int, unit: str) -> str:
    """The latest shared header of `unit`, as Network._context picks it."""
    for name in dict.fromkeys((unit, "")):
        row = db.execute("SELECT header FROM context_versions WHERE project_id=? AND unit=? ORDER BY version DESC LIMIT 1",
                         (pid, name)).fetchone()
        if row is not None:
            return row["header"] or ""
    return ""


def is_inline_asm(row) -> bool:
    """Whether this functions row is a match that isn't C alone."""
    return row["status"] == "matched" and (row["inline_asm"] or 0) > 0
