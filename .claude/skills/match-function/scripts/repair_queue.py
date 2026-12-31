#!/usr/bin/env python3
"""The machine's list of repairs waiting to be built: matchers add to it and go on, builders take from it.

A matcher used to build its own repair, so every matching session was also a Rust build, and the only way to keep the
machine usable was to hold back the matching. Matching is light (one judge at a time) and needs no queue; building Rust is
what loads the machine. So a matcher whose step can't be a JSON rule as rules are today (or that needs a change in the app)
writes down what it found and stops there, and a few builders work through the list.

    repair_queue.py add --project SLUG --function F --title "..." --report REPORT.md [--before A.c] [--after B.c]
                                           put a repair on the list; prints its id. REPORT.md: the symptom in the diff, what
                                           each edit did to the score, the compiler profile, why a JSON rule can't say it
                                           [--kind KIND] [--needs NAME] [--shape NAME]: what it needs, when you know (below)
                                           It first compiles after.c under the few other compiler profiles and runs today's
                                           families from a fresh draft and from before.c (answered.py, at most 150 s, one
                                           compile at a time): when one of those reaches it, nothing is filed (exit 3, the C
                                           is beside REPORT.md, and any other profile to save it under is named). When the check can't run or finds
                                           nothing, the request is filed with a note of it. --anyway files without checking
    repair_queue.py list [--all] [--kind KIND]   what waits and who builds what (--all: finished ones too)
    repair_queue.py groups [--kind KIND]   the waiting requests that need the same thing, the largest group first
    repair_queue.py show ID                one request in full, with the paths of its C before and after
    repair_queue.py take BUILDER [ID] [--kind KIND]   the oldest waiting request (or ID, or of that kind), now BUILDER's; exits 75
                                           when none waits. It names the others that need the same: take those too
    repair_queue.py take BUILDER --group NAME   the oldest 8 waiting requests of a group (`groups` names them): one change, one PR
    repair_queue.py sort FILE.jsonl        record what requests need: a line each of {"id", "kind", "needs", "shape"}
    repair_queue.py done ID --pr URL       built and merged
    repair_queue.py drop ID --why "..."    not to be built (a family has it already, the evidence was wrong)
    repair_queue.py back ID                put a request back for another builder

KIND is the first that fits: app (work in decompdecomp, not a C rewrite), have (an existing family makes it already), extend (an
existing rule or module, named by --needs, must be widened), rule (a JSON rule can say it today), engine (a rule could, with the
capability --needs names), module (a real analysis, in Rust; --needs is its theme), unclear (too
little in the report). --shape names the rewrite.

The list is kept in ~/.cache/decomp-repair-requests ($DECOMP_REPAIR_REQUESTS), so it outlives sessions and restarts; it
holds a game's C, so it never goes into a repository. A request taken more than a day ago whose builder never finished is
offered again. How many builds run at once is a separate limit: `warm_repair.sh limit`. Standard library only."""
import argparse
import contextlib
import fcntl
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

TAKEN_SECONDS = 24 * 3600
NONE_WAITING = 75
ANSWERED = 3  # `add` filed nothing: today's families already reach it (answered.py's exit status too)
CHECK_SECONDS = 150  # what answered.py may spend searching
CHECK_GRACE = 90  # its imports, the draft and a last compile on a loaded machine, before it is stopped
GROUP_SIZE = 8  # requests taken at once: a theme can have fifty
KINDS = ("app", "have", "extend", "rule", "engine", "module", "unclear")
SORTING = ("kind", "needs", "shape")


def root():
    return Path(os.environ.get("DECOMP_REPAIR_REQUESTS") or Path.home() / ".cache" / "decomp-repair-requests")


@contextlib.contextmanager
def locked():
    """One process at a time changes the list: two builders never take one request."""
    root().mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(root() / "lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def save(request):
    path = root() / request["id"] / "request.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(request, indent=2))
    os.replace(temporary, path)


def requests():
    """Every request, oldest first."""
    found = []
    for path in root().glob("*/request.json"):
        with contextlib.suppress(OSError, ValueError):
            found.append(json.loads(path.read_text()))
    return sorted(found, key=lambda request: (request["at"], request["id"]))


def get(name):
    for request in requests():
        if request["id"] == name:
            return request
    sys.exit(f"no repair request {name!r}; `repair_queue.py list --all` shows them")


def waits(request, now=None):
    now = now or time.time()
    return request["state"] == "waiting" or request["state"] == "taken" and now - request["taken"] > TAKEN_SECONDS


def checker():
    """The python that has decompnet: the matcher's session's, else the checkout's, else the one running this.

    A matcher's shell rarely carries `setup.py env` from one command to the next, and `python3 .../repair_queue.py`
    then ran the check with a python without decompnet: it filed every request with a traceback for a note. So the
    session's venv is also looked for where setup.py puts it, beside the worktree these scripts are in."""
    repo = Path(__file__).resolve().parents[4]
    session = os.environ.get("UV_PROJECT_ENVIRONMENT")
    places = [Path(session) if session else None,
              repo.parent / "venv" if (repo.parent / "connection.json").exists() else None, repo / ".venv"]
    return next((str(place / "bin" / "python") for place in places if place and (place / "bin" / "python").exists()),
                sys.executable)


def check(args, out):
    """(answered, what answered.py said, or why it could not say). Never raises and never takes longer than the bound:
    a matcher must be able to file whatever happens here."""
    command = [checker(), str(Path(__file__).resolve().with_name("answered.py")), "--slug", args.project,
               "--function", args.function, "--seconds", str(CHECK_SECONDS), "--out", str(out)]
    for name in ("before", "after"):
        if getattr(args, name):
            command += [f"--{name}", getattr(args, name)]
    if shutil.which("nice"):
        command = ["nice", "-n", "5", *command]
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                                   start_new_session=True)  # (its own group: the judge worker stops with it)
    except OSError as error:
        return False, f"Not checked at filing: {error}"
    try:
        said = process.communicate(timeout=CHECK_SECONDS + CHECK_GRACE)[0]
    except subprocess.TimeoutExpired:
        return False, f"Not checked at filing: no answer within {CHECK_SECONDS + CHECK_GRACE} s"
    finally:
        if process.poll() is None:
            if hasattr(os, "killpg"):
                os.killpg(process.pid, signal.SIGKILL)  # the group this call started, nothing else
            else:
                process.kill()
            process.communicate()
    said = "\n".join(said.strip().splitlines()[-6:])
    if process.returncode == ANSWERED:
        return True, said
    return False, f"{'Checked' if process.returncode == 0 else 'Not checked'} at filing:\n{said}"


def duplicate(request):
    for other in requests():
        if other["state"] in ("waiting", "taken") and all(other[k] == request[k] for k in ("project", "function", "title")):
            return other
    return None


def add(args):
    report = Path(args.report).read_text().strip()
    if not report:
        sys.exit(f"{args.report} is empty: a builder starts from what it says")
    request = {"id": f"{int(time.time())}-{secrets.token_hex(2)}", "at": time.time(), "state": "waiting", "builder": "",
               "project": args.project, "function": args.function, "title": args.title,
               **{name: getattr(args, name) for name in SORTING if getattr(args, name)}}
    checked = ""
    if not args.anyway and not duplicate(request):
        print(f"checking whether today's families already reach it (at most {CHECK_SECONDS} s) ...", file=sys.stderr, flush=True)
        answer = Path(args.report).with_suffix(".answered.c")
        answered, said = check(args, answer)
        if answered:
            print(said)
            print("not filed: submit that C. If it asks for something else (the app never tried that step by itself), "
                  "add it again with --anyway and say so in the report.")
            return ANSWERED
        report += "\n\n" + said
        checked = said
    with locked():
        if other := duplicate(request):
            print(f"{other['id']} already asks for this ({other['state']})")
            return 0
        folder = root() / request["id"]
        folder.mkdir(mode=0o700)
        (folder / "report.md").write_text(report + "\n")
        for name in ("before", "after"):
            if getattr(args, name):
                shutil.copyfile(getattr(args, name), folder / f"{name}.c")
        save(request)  # last: a request is listed once it is whole
    print(f"queued {request['id']}: {args.title}")
    if checked:
        print(checked)
    return 0


def group(request):
    """What a request shares with others: the family, capability or theme it needs, or else the rewrite itself. '' when nobody said."""
    return request.get("needs") or request.get("shape", "")


def take(builder, name="", kind="", together=""):
    with locked():
        waiting = [request for request in requests() if waits(request)]
        ready = [r for r in waiting if name in ("", r["id"]) and kind in ("", r.get("kind", "")) and together in ("", group(r))]
        if not ready:
            print(f"{name} is not waiting" if name else "no such repair request waits" if kind or together else "no repair request waits")
            return NONE_WAITING
        taken = ready[:GROUP_SIZE] if together else ready[:1]
        for request in taken:
            request.update(state="taken", builder=builder, taken=time.time())
            save(request)
    for request in taken:
        show(request)
    same = [r["id"] for r in waiting if r not in taken and group(r) and group(r) == group(taken[0])]
    if same:
        print(f"{len(same)} more waiting need the same ({group(taken[0])}): take {builder} --group {group(taken[0])}")
    return 0


def sort(path):
    """Record what requests need, all of `path` or nothing."""
    found = []
    for number, text in enumerate(Path(path).read_text().splitlines(), 1):
        if not text.strip():
            continue
        row = json.loads(text)
        if row.get("kind") not in KINDS:
            sys.exit(f"{path}:{number}: kind {row.get('kind')!r} is not one of {', '.join(KINDS)}; nothing was changed")
        found.append(row)
    with locked():
        known = {request["id"]: request for request in requests()}
        if lost := [row["id"] for row in found if row["id"] not in known]:
            sys.exit(f"no such request: {', '.join(lost)}; nothing was changed")
        for row in found:
            save({**known[row["id"]], **{name: row.get(name) or "" for name in SORTING}})
    print(f"sorted {len(found)}")
    return 0


def groups(kind=""):
    found = {}
    for request in requests():
        if waits(request) and group(request) and kind in ("", request.get("kind", "")):
            found.setdefault(group(request), []).append(request)
    for name, members in sorted(found.items(), key=lambda item: (-len(item[1]), item[0])):
        if len(members) > 1:
            print(f"{len(members):4}  {name}  ({', '.join(sorted({r['kind'] for r in members}))}): {' '.join(r['id'] for r in members)}")
    return 0


def finish(name, state, **facts):
    with locked():
        request = get(name)
        request.update(state=state, finished=time.time(), **facts)
        save(request)
    print(f"{name}: {state}")
    return 0


def show(request):
    folder = root() / request["id"]
    print(line(request))
    print((folder / "report.md").read_text().rstrip())
    for name in ("before", "after"):
        if (folder / f"{name}.c").exists():
            print(f"{name}: {folder / f'{name}.c'}")
    return 0


def line(request, now=None):
    hours = ((now or time.time()) - request["at"]) / 3600
    state = {"taken": f"taken by {request['builder']}", "done": f"done {request.get('pr', '')}",
             "dropped": f"dropped: {request.get('why', '')}"}.get(request["state"], "waiting")
    if request["state"] == "taken" and waits(request, now):
        state += " over a day ago, offered again"
    kind = f"[{request['kind']}{': ' + group(request) if group(request) else ''}] " if request.get("kind") else ""
    return f"{request['id']}  {kind}{request['title']}  ({request['project']}/{request['function']}, {hours:.0f}h ago): {state}"


def report(everything=False, kind=""):
    found = [request for request in requests() if (everything or request["state"] in ("waiting", "taken"))
             and kind in ("", request.get("kind", ""))]
    waiting = sum(waits(request) for request in found)
    print(f"{waiting} repair request{'' if waiting == 1 else 's'} waiting, "
          f"{sum(r['state'] == 'taken' and not waits(r) for r in found)} being built")
    counts = [(name, sum(waits(r) and r.get("kind") == name for r in found)) for name in KINDS]
    if any(count for _name, count in counts):
        print("  waiting by kind: " + ", ".join(f"{count} {name}" for name, count in counts if count))
    for request in found:
        print("  " + line(request))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("add")
    for name in ("project", "function", "title", "report"):
        new.add_argument(f"--{name}", required=True)
    new.add_argument("--before")
    new.add_argument("--after")
    new.add_argument("--kind", choices=KINDS)
    new.add_argument("--needs")
    new.add_argument("--shape")
    new.add_argument("--anyway", action="store_true")
    commands.add_parser("list").add_argument("--all", action="store_true")
    commands.add_parser("groups")
    taking = commands.add_parser("take")
    taking.add_argument("builder")
    taking.add_argument("id", nargs="?", default="")
    taking.add_argument("--group", default="")
    for name in ("list", "groups", "take"):
        commands.choices[name].add_argument("--kind", choices=KINDS, default="")
    commands.add_parser("sort").add_argument("file")
    for name in ("show", "back", "done", "drop"):
        commands.add_parser(name).add_argument("id")
    commands.choices["done"].add_argument("--pr", required=True)
    commands.choices["drop"].add_argument("--why", required=True)
    args = parser.parse_args(argv)
    if args.command == "add":
        return add(args)
    if args.command == "list":
        return report(args.all, args.kind)
    if args.command == "groups":
        return groups(args.kind)
    if args.command == "sort":
        return sort(args.file)
    if args.command == "take":
        return take(args.builder, args.id, args.kind, args.group)
    if args.command == "show":
        return show(get(args.id))
    if args.command == "done":
        return finish(args.id, "done", pr=args.pr)
    if args.command == "drop":
        return finish(args.id, "dropped", why=args.why)
    return finish(args.id, "waiting", builder="")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
