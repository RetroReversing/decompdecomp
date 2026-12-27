"""Candidates the app has not answered for, kept outside the sessions (`setup.py pending`).

The app once refused, reset or timed out every request for 1.5 hours, and each matcher kept its score-0 file in a folder
of its own. `setup.py try` now puts every candidate here before sending it (so a `try` that is killed loses nothing) and
removes it when the app answers; `setup.py pending --submit HOLDER` submits what is left once the app is back.

One JSON file per candidate (project slug, function, source, local score, compiler profile, holder, the app's answer):
never anything from a session's connection.json. The folder is `ddoutbox` under $DD_OUTBOX_DIR, else
$DD_SESSIONS_DIR, else the RAM disk the sessions use, else /tmp. Standard library only."""
import hashlib
import json
import os
import re
import time
from pathlib import Path

VERDICT_SCORE = re.compile(r"^\s*(?:\(scratch[^)]*\) )?score (\d+) \(", re.M)
VERDICT_DONE = re.compile(r"^\s*\u2705 (?:MATCH!|.*already matched)", re.M)
FILE_SCORE = re.compile(r"[.\-_]score(\d+)(?=[.\-_]|$)")
ANSWER_CHARS = 2000


def folder(setup):
    """Where the candidates are kept: it outlives the sessions (`setup` is the running setup.py module)."""
    if os.environ.get("DD_OUTBOX_DIR"):
        return Path(os.environ["DD_OUTBOX_DIR"])
    ram = None if os.environ.get("DD_SESSIONS_DIR") else setup.ram_scratch()
    return (ram or setup.TMP) / "ddoutbox"  # not "dd-...": that is a session folder, which `stop` removes


def path_of(setup, slug, function, source):
    digest = hashlib.sha256(source.encode()).hexdigest()[:12]
    safe = re.sub(r"[^A-Za-z0-9_]+", "_", function)[:80]
    return folder(setup) / f"{slug}__{safe}__{digest}.json"


def load(path):
    try:
        entry = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    wanted = ("slug", "function", "source")
    return entry if isinstance(entry, dict) and all(isinstance(entry.get(k), str) for k in wanted) else None


def save(path, entry):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(entry, indent=2))
    temporary.chmod(0o600)  # game-derived source
    os.replace(temporary, path)


def put(setup, slug, function, source, score=None, profile="", holder="", why=""):
    """Keep a candidate. Returns (its path, whether it is new): the same source for a function is kept once."""
    path = path_of(setup, slug, function, source)
    entry = load(path)
    created = entry is None
    if created:
        entry = {"slug": slug, "function": function, "source": source, "score": None, "profile": "", "at": time.time()}
    entry.update({k: v for k, v in (("score", score), ("profile", profile), ("holder", holder), ("why", why))
                  if v not in (None, "")})
    save(path, entry)
    return path, created


def accepted(entry, verdict):
    """Did the app take this candidate? A match, or a judged score no worse than the one it was kept for. A candidate
    with no known score that did not match stays: it may be a match the app judged under other settings."""
    if VERDICT_DONE.search(verdict):
        return True
    judged = VERDICT_SCORE.search(verdict)
    return bool(judged) and entry.get("score") is not None and int(judged[1]) <= entry["score"]


def answered(setup, slug, function, source, verdict, created=False):
    """The app answered for this source: remove it when accepted, or when this very submission put it here (whoever
    submitted has read the answer). Otherwise keep it with the answer, so it is not sent again unasked."""
    path = path_of(setup, slug, function, source)
    entry = load(path)
    if entry is None:
        return
    if created or accepted(entry, verdict):
        path.unlink(missing_ok=True)
        return
    kept = "\n".join(line for line in verdict.splitlines() if "claim_token" not in line)[:ANSWER_CHARS]
    entry.update(answer=kept, judged=True)
    save(path, entry)


def refused(setup, slug, function, source, message, created=False):
    """The app refused the submission. A new score-0 candidate is still kept (a lapsed claim must not lose a match)."""
    path = path_of(setup, slug, function, source)
    entry = load(path)
    if entry is None:
        return None
    if created and entry.get("score") != 0:
        path.unlink(missing_ok=True)
        return None
    entry["answer"] = message[:ANSWER_CHARS]
    save(path, entry)
    return path


def entries(setup):
    """[(path, entry)], a function's best-scoring candidate first."""
    found = [(path, load(path)) for path in folder(setup).glob("*.json")]
    found = [(path, entry) for path, entry in found if entry]
    return sorted(found, key=lambda item: (item[1]["slug"], item[1]["function"],
                                           float("inf") if item[1].get("score") is None else item[1]["score"]))


def file_score(path):
    found = FILE_SCORE.search(Path(path).stem)
    return int(found[1]) if found else None


def add_file(setup, slug, path, function="", score=None, profile=""):
    """Keep a candidate from a file: `sub_X.c`, `sub_X.score0.c`, `sub_X-score60.c`, or a session's try-pending.json."""
    path = Path(path)
    text = path.read_text()
    if path.suffix == ".json":
        data = json.loads(text)
        name, source = function or data["function"], data["source"]
    else:
        name, source = function or re.split(r"[.\-]", path.name, maxsplit=1)[0], text
        if name.split("::")[-1] not in source:
            raise ValueError(f"the file name says {name!r}, which the source doesn't mention: pass --function NAME")
    return put(setup, slug, name, source, file_score(path) if score is None else score, profile,
               why=f"added from {path}")[0]


def listing(setup):
    found = entries(setup)
    lines = [f"{len(found)} pending candidate(s) in {folder(setup)}"]
    for path, entry in found:
        score = "?" if entry.get("score") is None else entry["score"]
        state = entry.get("answer") or entry.get("why") or "not sent yet"
        lines.append(f"  {entry['slug']} {entry['function']}  local score {score}"
                     + (f"  profile {entry['profile']}" if entry.get("profile") else "")
                     + f"\n    {path.name}: {'app answered: ' if entry.get('judged') else ''}{state.strip().splitlines()[0][:160]}")
    return "\n".join(lines)


def drop(setup, names):
    """Remove the named entries (file names as `pending` lists them)."""
    for name in names:
        path = folder(setup) / Path(name).name
        if load(path) is None:
            print(f"no pending candidate {name}")
        else:
            path.unlink()
            print(f"dropped {name}")
    return 0


# What claim_function says, and what submitting the outbox does about it.
REFUSAL_STOPS = ("report_repair", "you already hold", "no longer assigned to a project", "the most it may")
REFUSAL_SKIPS = ("already matched", "is claimed by", "is set aside", "already been checked by this model")


def forget_matched(setup, slug, function):
    """Remove every candidate kept for a function that is matched: there is nothing left to submit them for."""
    for path, entry in entries(setup):
        if (entry["slug"], entry["function"]) == (slug, function):
            path.unlink(missing_ok=True)
            print(f"removed {path.name} from the outbox: {function} is already matched")


def says_matched(function, text):
    """Is `text` (a verdict or a refusal) the app saying `function` is matched? By name: a verdict may mention others."""
    return bool(re.search(rf"(?<![\w:]){re.escape(function)} (?:is|was) already matched", text))


def release_note(entry, verdict):
    """What the next agent reads about a function claimed only to judge a kept candidate. No file path: notes travel."""
    origin = "added from a file" if entry.get("why", "").startswith("added from") else "kept while the app was not answering"
    judged = VERDICT_SCORE.search(verdict)
    result = f"it scored {judged[1]} and did not match" if judged else "the app did not judge it"
    return f"Claimed only to submit a candidate from the outbox ({origin}); {result}."


def submit_all(setup, holder, functions=()):
    """Submit this project's pending candidates as the session `holder`: claim each function, judge it the way `try`
    does, release what did not match, and remove the candidates of functions that are matched. Stops where the app asks
    for a repair report (before the next claim) or does not answer. Returns the exit status."""
    root = setup.session_dir(holder)
    info = setup.read_session(root)
    slug = info.get("slug") or ""
    wanted = [(path, entry) for path, entry in entries(setup)
              if entry["slug"] == slug and (entry["function"] in functions if functions else not entry.get("judged"))]
    if not wanted:
        print(f"nothing to submit for {slug} (`setup.py pending` lists what is kept in {folder(setup)})")
        return 0
    gateway = setup.Gateway(info["gateway_url"], info["token"])

    def patience():
        gateway.deadline = time.time() + setup.TRY_WAIT_SECONDS

    def held():
        patience()
        return {c.get("function"): c.get("claim_token") or "" for c in setup.claims(gateway)}

    try:
        patience()
        gateway.start()
        mine = set(held())
        for path, entry in wanted:
            name = entry["function"]
            if not path.exists():
                continue
            if name in info.get("released", []):
                print(f"skipped {name}: this session released it; submit it from another session")
                continue
            if name not in mine:
                patience()
                try:
                    setup.claim(gateway, name)
                except setup.AppSlow:
                    raise
                except setup.McpError as error:
                    message = str(error)
                    if says_matched(name, message):
                        forget_matched(setup, slug, name)
                        continue
                    if any(key in message for key in REFUSAL_SKIPS):
                        print(f"skipped {name} (kept; `setup.py pending --drop {path.name}` removes it): {message}")
                        continue
                    if any(key in message for key in REFUSAL_STOPS):
                        print(f"stopped before claiming {name}: {message}\nWhat to do: "
                              f"{setup.claim_hint(message) or 'do what it asks'}, then run this command again.")
                        return 1
                    print(f"skipped {name}: {message}")
                    continue
            marker = setup.claimlost.read(root)
            if marker.get("function") == name:  # claimed just now: an earlier loss is over
                setup.claimlost.clear(root)
            try:
                verdict = setup.submit(holder, entry["source"], name, again=f"setup.py pending --submit {holder}",
                                       score=entry.get("score"), profile=entry.get("profile") or "")
            except setup.NoVerdict:
                raise  # it has said what is unknown; nothing else is sent to an app that doesn't answer
            except SystemExit as refusal:
                verdict = str(refusal)
            print(f"--- {name}\n{verdict}")
            if VERDICT_DONE.search(verdict) or says_matched(name, verdict):
                forget_matched(setup, slug, name)
            if name not in mine:
                patience()
                said = setup.let_go(gateway, name, release_note(entry, verdict))
                if said:
                    print(f"stopped: {name} is still claimed by this session; the app said: {said}\nRelease it "
                          f"(`mcp.py {holder} release_function ...`, or `setup.py stop {holder}` frees every claim), "
                          f"then run this command again.")
                    return 1
            if "call report_repair" in verdict:
                print(f"stopped: the app asks for a repair report before the next claim. File it "
                      f"(`mcp.py {holder} report_repair ...`, as above), then run this command again.")
                return 1
    except setup.McpError as error:
        print(f"stopped: {error}\nWhat is left stays in {folder(setup)}; run this again once the app answers.")
        return setup.NO_VERDICT if isinstance(error, setup.AppSlow) else 1
    print(listing(setup))
    return 0
