"""Matches whose saved file somebody deleted, until the user says what they meant.

The sync that finds a match's src/ file gone reopens the function and clears its C from the project (progress.py), so
the next commit of the whole save would push the loss without a word. The entry kept here (written in the transaction
that clears the C: Network._verify_saved_match) makes that commit refuse and name the file, however many saves later,
and holds the C and its manifest entry to put back. It ends when the function matches again (a trigger, store.py),
its C is back as a draft, or the user confirms the deletion. A deletion the folder's manifest agrees with (one
somebody else committed, then pulled) is no question and has no entry."""
import json
import time

from ..network import NetworkError
from . import saves


def record(db, project_id, function_id, source, entry):
    db.execute("INSERT OR REPLACE INTO deleted_matches(function_id,project_id,source,entry,deleted_at) VALUES(?,?,?,?,?)",
               (function_id, project_id, source, json.dumps(entry), time.time()))


def waiting(net, project_id) -> list[dict]:
    """The deleted matches nobody has put back or confirmed, by the names their functions have now."""
    rows = net.project_store(project_id).all(
        "SELECT d.function_id,d.source,d.entry,d.deleted_at,f.name,f.best_source FROM deleted_matches d "
        "JOIN functions f ON f.id=d.function_id WHERE d.project_id=? AND f.status<>'matched' AND f.gone_mark IS NULL "
        "ORDER BY f.name", project_id)
    return [{"id": r["function_id"], "name": r["name"], "file": f"src/{saves._source_file(r['name'])}",
             "source": r["source"], "entry": json.loads(r["entry"]), "deleted_at": r["deleted_at"]}
            for r in rows if (r["best_source"] or "").rstrip() != r["source"].rstrip()]


def listed(net, project_id) -> list[dict]:
    """The same for the window, without the C."""
    return [{"name": r["name"], "file": r["file"], "by": r["entry"].get("matched_by") or "", "deleted_at": r["deleted_at"]}
            for r in waiting(net, project_id)]


def refuse(net, project_id):
    if not (rows := waiting(net, project_id)):
        return
    names = ", ".join(r["file"] for r in rows[:12]) + (f" (and {len(rows) - 12} more)" if len(rows) > 12 else "")
    raise NetworkError(f"Cannot commit: the saved file of {len(rows)} match(es) was deleted: {names}. Put them back or "
                       "confirm the deletion in Settings, under Version history and sharing, then retry.")


def _chosen(net, project_id, names):
    rows = {r["name"]: r for r in waiting(net, project_id)}
    if not names:
        raise NetworkError("Choose the deleted matches to put back or confirm.")
    if unknown := sorted(set(names) - rows.keys()):
        raise NetworkError(f"{', '.join(unknown[:5])}: no deletion is waiting for an answer. Reload Settings.")
    return [rows[name] for name in dict.fromkeys(names)]


def confirm(net, project_id, names, log):
    rows = _chosen(net, project_id, names)
    with net.project_store(project_id).tx() as db:
        db.executemany("DELETE FROM deleted_matches WHERE function_id=?", [(r["id"],) for r in rows])
    log(f"Confirmed the deletion of {len(rows)} match(es). The next commit saves it.")


def restore(net, slug, project_id, names, log):
    """Write the files back as they were listed; the ordinary judge then checks them like any contribution."""
    rows = _chosen(net, project_id, names)
    folder = saves.default_folder(net, slug).resolve()
    before = saves._read_owned(folder)
    manifest = json.loads(before[saves.MANIFEST])
    files = {}
    for row in rows:
        if row["file"] in before:
            continue  # (somebody put a file there since: theirs is checked instead)
        files[row["file"]] = saves._source_text(row["source"])
        manifest.setdefault("functions", {})[row["name"]] = row["entry"]
    if files:
        expected = dict.fromkeys(files) | {saves.MANIFEST: before[saves.MANIFEST]}
        if not saves._publish(folder, files | {saves.MANIFEST: saves.manifest_text(manifest)}, expected=expected,
                              chosen=True):
            raise NetworkError("Progress changed while putting the files back. Try again.")
    log(f"Put back {len(files)} file(s). Checking them…")
    net.progress.sync(slug, force=True, logger=log)
    if error := net.progress.errors.get(slug):
        raise NetworkError(error)
