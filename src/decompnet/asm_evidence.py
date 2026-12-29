"""An agent's evidence that a function needs a few instructions of inline assembly, checked by the app.

"I tried and couldn't" is no evidence: agents would reach for assembly instead of the last C change. So an agent names
the exact instructions and why the compiler can't print each (`offer`), and the app checks all of it itself:

- the instructions are there, and no more of them than inline_asm.py's limits;
- each is what the reason says it is (Arch.asm_forms), and no function of the project that matched in plain C has the
  same form, which would prove that the compiler does emit it;
- a C attempt of this function, compiled now, is the original everywhere else. It may hold anything where those
  instructions belong (nothing, or an ordinary call), but every other instruction is equal, each branch goes to the
  counterpart of where the original's goes, and each load gets the same value. Only the registers of the few
  instructions that do nothing but feed the covered ones may differ: the assembly's operands choose those.

What passes is kept in the function's meta (`needs_asm`), with who said so. The function stays open and unmatched; it
waits in a list of its own until the user allows assembly for it (asm_allowance.py), and then only these instructions
are accepted as assembly.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import Counter
from dataclasses import dataclass

from . import arch, inline_asm
from .arch import asm_forms
from .project import settings

KEY = "needs_asm"
WHY_MIN = 15          # characters of an explanation: fewer say nothing a reader can use
MATCHED_NEEDED = 20   # functions matched in plain C before "none of them has it" says anything about the compiler
ATTEMPTS_TRIED = 12   # the newest different C attempts compiled for one offer, after the best one
FEEDERS = 8           # instructions before covered ones that may only feed them


class NotProven(ValueError):
    """What is missing, as a sentence the agent can act on."""


def reasons(arch_id: str) -> dict[str, str]:
    return getattr(arch.get(arch_id).asm_forms, "REASONS", asm_forms.REASONS)


def saved(fn) -> dict | None:
    """The accepted evidence of this functions row, while the code it is about is the function's code."""
    text = fn["meta"] or ""
    if f'"{KEY}"' not in text:
        return None
    try:
        found = json.loads(text).get(KEY)
    except (AttributeError, ValueError):
        return None
    return found if isinstance(found, dict) and found.get("target") == _digest(fn["target"]) else None


def _digest(target: bytes | None) -> str:
    return hashlib.sha256(target or b"").hexdigest()[:16]


# ---------------------------------------------------------------------------------------------- the two codes

def target_code(net, proj, fn):
    """The original function's code: a ROM game's own bytes, a project-mode game's from its original object."""
    if settings(proj["config"]).get("kind") != "fork":
        return net._target_obj(fn, proj)
    obj = net.forks.evidence_target(proj, fn)
    if obj is None:
        raise NotProven("the app can't read this function in the project's original object file")
    return obj


def target_ops(net, proj, fn, obj=None) -> list[asm_forms.Op]:
    """The original function's instructions."""
    obj = obj or target_code(net, proj, fn)
    own = arch.get(obj.arch).asm_forms
    if own is None:
        return asm_forms.read(obj, linked=getattr(net, "is_rom", lambda _: False)(proj))
    if getattr(net, "is_rom", lambda _: False)(proj):  # (linked code: its words are addresses already)
        return own.read(obj.code, obj.arch == "thumb", {}, fn["name"], fn["vram"])
    return own.read(obj.code, obj.arch == "thumb", _names(obj), fn["name"])


def _names(obj) -> dict[int, tuple[str, int]]:
    return {r.offset: (r.symbol, r.addend) for r in obj.relocs}


def object_ops(obj, name: str) -> list[asm_forms.Op]:
    """The instructions of a function taken from an object file, relocations and all."""
    own = arch.get(obj.arch).asm_forms
    return asm_forms.read(obj) if own is None else own.read(obj.code, obj.arch == "thumb", _names(obj), name)


def candidate_ops(net, proj, fn, obj: bytes) -> list[asm_forms.Op] | None:
    """A compiled attempt's instructions, in the target's terms; None when the object has no such function."""
    target = net._target_obj(fn, proj)
    own = arch.get(target.arch).asm_forms
    if own is None or not getattr(net, "is_rom", lambda _: False)(proj):
        candidate, _, _ = net._evaluate(fn, proj, obj)
        if candidate is None:
            return None
        return asm_forms.read(candidate, linked=getattr(net, "is_rom", lambda _: False)(proj)) if own is None else \
            own.read(candidate.code, target.arch == "thumb", _names(candidate), fn["name"])
    found = own.from_object(obj, fn["name"])
    if found is None:
        return None
    candidate, defined = found
    resolve = net.symbols(proj["id"]).resolve
    names = {}
    for r in candidate.relocs:
        where = fn["vram"] if r.symbol == fn["name"] else resolve(r.symbol)
        call = r.type in CALLS
        names[r.offset] = (fn["name"], r.addend) if r.symbol == fn["name"] and not call else \
            (OWN_DATA if r.symbol in defined else r.symbol, 0) if where is None else (hex((where + (0 if call else r.addend)) & 0xFFFFFFFF), 0)
    return own.read(candidate.code, target.arch == "thumb", names, fn["name"])


OWN_DATA = "(data of its own)"  # a string or table the attempt defines: the original's is at some address
CALLS = frozenset((1, 10, 28, 29))  # ARM's relocations of calls and jumps: their addend is the instruction itself


def runs(indices: list[int]) -> list[list[int]]:
    """Sorted indices as runs of neighbours."""
    out: list[list[int]] = []
    for i in indices:
        if out and out[-1][-1] == i - 1:
            out[-1].append(i)
        else:
            out.append([i])
    return out


def feeders(ops: list[asm_forms.Op], run: list[int]) -> list[int]:
    """The instructions right before a covered run that only compute what it reads."""
    needed: set[str] = set()
    for i in reversed(run):
        needed = (needed - ops[i].writes) | ops[i].reads
    reached = {g for op in ops for g in op.goes}
    out: list[int] = []
    i = run[0]
    while i > 0 and ops[i].at not in reached and len(out) < FEEDERS:
        i -= 1
        op = ops[i]
        if not op.plain or op.goes or not op.writes or not op.writes <= needed or op.name.startswith(".") or \
                asm_forms.spelling(op.name)[0] == "nop":
            break
        needed = (needed - op.writes) | op.reads
        out.append(i)
    return out[::-1]


def _operation(op: asm_forms.Op) -> str | None:
    """What a feeding instruction computes, whatever its registers; None for a move."""
    text = re.sub(r"\b(?:r\d+|sb|sl|fp|ip)\b", "R", op.text)
    name = op.name.rstrip("s") if op.name != "lsls" else "lsl"
    if name == "mov" and "#" not in text or re.fullmatch(r"add\S* R, R, #0", text):
        return None
    return re.sub(r"^\S+", name, re.sub(r"R, R, (?=#)", "R, ", text))


def same_beside(target: list[asm_forms.Op], mine: list[asm_forms.Op], covered: set[int]) -> bool:
    """Whether `mine` is `target` but for what stands where the covered instructions do."""
    gaps = []  # (first, one past the last, how many are covered, what feeds them)
    for run in runs(sorted(covered)):
        feed = feeders(target, run)
        start = feed[0] if feed else run[0]
        if gaps and start < gaps[-1][1]:
            start, feed = run[0], []
        gaps.append((start, run[-1] + 1, len(run), Counter(o for i in feed if (o := _operation(target[i])))))
    def same(xs, ys) -> bool:
        return len(xs) == len(ys) and all(
            # (the same linked word is the same instruction, however each listing names its address; a branch's
            # word says how far, which `flows` judges)
            x.text == y.text or x.word and x.word == y.word and not x.goes or OWN_DATA in y.text and x.text.startswith(y.text.partition("=")[0] + "=") for x, y in zip(xs, ys))

    def flows(places: list[tuple[int, int]]) -> bool:
        """Each branch goes to the counterpart. places: where each gap's content is in `mine`."""
        where: dict[int, tuple[int, int]] = {}
        at = here = 0
        for (start, end, _, _), (a, b) in zip(gaps, places):
            for i in range(at, start):
                where[target[i].at] = (here + i - at,) * 2
            for i in range(start, end):
                where[target[i].at] = (a, b)
            at, here = end, b
        for i in range(at, len(target)):
            where[target[i].at] = (here + i - at,) * 2
        index = {op.at: i for i, op in enumerate(mine)}
        for op in target:
            place = where[op.at]
            if not op.goes or place[0] != place[1]:
                continue
            other = mine[place[0]]
            if len(op.goes) != len(other.goes):
                return False
            for g, h in zip(op.goes, other.goes):
                goal = where.get(g)
                if goal is None or not goal[0] <= index.get(h, -1) <= goal[1]:
                    return False
        return True

    def fit(k: int, at: int, here: int, places: list) -> bool:
        """Match the target from its instruction `at` (the end of gap k-1) with `mine` from `here`."""
        until = gaps[k][0] if k < len(gaps) else len(target)
        length = until - at
        if not same(target[at:until], mine[here:here + length]):
            return False
        here += length
        if k == len(gaps):
            return here == len(mine) and flows(places)
        _, end, count, feed = gaps[k]
        most = count + sum(feed.values()) + FEEDERS // 2
        for more in range(min(most, len(mine) - here) + 1):
            if feed and feed - Counter(o for op in mine[here:here + more] if (o := _operation(op))):
                continue
            if fit(k + 1, end, here + more, [*places, (here, here + more)]):
                return True
        return False

    return fit(0, 0, 0, [])


def elsewhere(target: list[asm_forms.Op], mine: list[asm_forms.Op], covered: set[int]) -> list[str]:
    """The target's instructions beside the covered ones that `mine` doesn't have, for the refusal."""
    from difflib import SequenceMatcher
    out = []
    named = {o.word: o.text for o in target if o.word and not o.goes}  # (the original's names for the same words)
    theirs_named = [named.get(o.word, o.text) if o.word and not o.goes else o.text for o in mine]
    for op, a, b, c, d in SequenceMatcher(None, [o.text for o in target], theirs_named, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        lines = [i for i in range(a, b) if i not in covered]
        if lines or op == "insert" and a not in covered and a - 1 not in covered:
            yours = " / ".join(o.text for o in mine[c:d][:3]) or "nothing"
            theirs = " / ".join(target[i].text for i in lines[:3]) or "nothing"
            out.append(f"+{target[min(a, len(target) - 1)].at:#x}: the original has {theirs}, the attempt {yours}")
    return out


# ------------------------------------------------------------------------------------------------ the claim

def _offsets(fn, target: list[asm_forms.Op], said) -> list[int]:
    """Indices of the instructions an agent names: addresses, offsets (+0x20) or ranges of them ("a-b", both in)."""
    if isinstance(said, (str, int)):
        said = [p for p in re.split(r"[,\s]+", str(said)) if p]
    index, base, out = {op.at: i for i, op in enumerate(target)}, fn["vram"] or 0, []
    end = target[-1].at + target[-1].size

    def one(text: str) -> int:
        try:
            value = int(str(text).strip().lstrip("+"), 16)
        except ValueError:
            raise NotProven(f"`{text}` is no instruction address: write it as the assembly shows it (0x{base + target[0].at:X}) "
                            "or as an offset into the function (+0x20)") from None
        if base <= value < base + end and not str(text).strip().startswith("+"):
            value -= base
        if value not in index:
            raise NotProven(f"no instruction of {fn['name']} starts at {text}: it has {len(target)}, from 0x{base:X} to "
                            f"0x{base + target[-1].at:X} (get_assembly shows each one's address)")
        return index[value]

    for part in said or ():
        first, dash, last = str(part).partition("-")
        a = one(first)
        b = one(last) if dash else a
        if b < a:
            raise NotProven(f"{part}: the range ends before it starts")
        out += range(a, b + 1)
    return sorted(dict.fromkeys(out))


def read_claim(net, proj, fn, items, target: list[asm_forms.Op]) -> tuple[list[dict], set[int]]:
    """The agent's items as groups the app can check: which instructions, for which named reason. NotProven says what
    is wrong with them."""
    if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
        raise NotProven("give the evidence as a list, one item for each place that needs assembly: "
                        '{"at": ["0x08001234-0x0800123A"], "reason": "...", "why": "..."}')
    known = reasons(target_code(net, proj, fn).arch)
    groups, covered = [], set()
    for item in items:
        reason, why = str(item.get("reason") or "").strip(), " ".join(str(item.get("why") or "").split())
        if reason not in known:
            raise NotProven(f"`{reason or 'no reason'}` is no reason the app can check. Those are:\n" +
                            "\n".join(f"- {name}: {text}" for name, text in known.items()) +
                            "\nHaving tried C without success is none.")
        if len(why) < WHY_MIN:
            raise NotProven("say in `why` what these instructions do and why C can't make the compiler print them")
        at = _offsets(fn, target, item.get("at"))
        if not at:
            raise NotProven("name the exact addresses of the instructions in `at`")
        if twice := covered.intersection(at):
            raise NotProven(f"0x{(fn['vram'] or 0) + target[min(twice)].at:X} is in two items: name it once")
        covered.update(at)
        groups.append({"at": at, "reason": reason, "why": why[:600]})
    most = inline_asm.limit(fn["n_insns"])
    if len(covered) > most:
        raise NotProven(f"that is {len(covered)} instructions, and at most {most} of this function may be inline assembly: "
                        "name only those the compiler can't print, and match the rest in C")
    for group in groups:
        if longest := next((r for r in runs(group["at"]) if len(r) > inline_asm.MAX_STATEMENT), None):
            raise NotProven(f"{len(longest)} instructions in a row, and a statement may have {inline_asm.MAX_STATEMENT}: "
                            "name only those the compiler can't print")
    return groups, covered


def known_in_c(net, proj, fn) -> tuple[dict, int]:
    """({(reason, form): a function matched in plain C whose code has it}, how many such functions there are)."""
    pid = proj["id"]
    store = net.project_store(pid)
    kept = net.__dict__.setdefault("_asm_forms_in_c", {}).setdefault(pid, {})
    rows = store.all("SELECT id,name,vram,fingerprint,size AS n FROM functions WHERE project_id=? AND "
                     "status='matched' AND inline_asm=0 AND id!=?", pid, fn["id"])
    out, count = {}, 0
    want = target_code(net, proj, fn).arch
    for r in rows:
        key = (r["fingerprint"], r["n"], r["vram"])
        have = kept.get(r["id"])
        if have is None or have[0] != key:
            full = store.one("SELECT * FROM functions WHERE id=?", r["id"])
            try:
                obj = target_code(net, proj, full)
                ops = target_ops(net, proj, full, obj)
                have = (key, obj.arch, frozenset(_occurs(obj.arch, ops)))
            except (ValueError, KeyError, TypeError, IndexError):  # (code its reader can't take apart proves nothing)
                have = (key, "", frozenset())
            kept[r["id"]] = have
        if have[1] == want:
            count += 1
            for form in have[2]:
                out.setdefault(form, r["name"])
    return out, count


def _occurs(arch_id: str, ops) -> set[tuple[str, str]]:
    a = arch.get(arch_id)
    if a.asm_forms is not None:
        return a.asm_forms.occurs(ops, a.register_names)
    return {(asm_forms.NEVER_EMITTED, asm_forms.shape(op, a.register_names)) for op in ops} | \
        {(asm_forms.NEVER_EMITTED, form) for _, form in _unfilled(a, ops).values()}


def _unfilled(a, ops) -> dict[int, tuple[int, str]]:
    return asm_forms.unfilled_jumps(ops, a.register_names) if a.ends_in_delay_branch is not None else {}


def _common_forms(a, target, at: list[int]) -> set[tuple[str, str]]:
    """The forms of the instructions `at`, for a processor without a reader of its own. A jump named with all the nops
    behind it is one form, and what makes its address goes with it: an N64 game's `lui $a0, 0x8030; jalr $a0; nop; nop`
    was asm("li $4,0x80300000; jalr $4; nop"), every instruction of which is common in compiled code."""
    left, out = set(at), set()
    for jump, (end, form) in _unfilled(a, target).items():
        if left.issuperset(range(jump, end)):
            left -= {*range(jump, end), *asm_forms.jump_address(target, jump, left)}
            out.add((asm_forms.NEVER_EMITTED, form))
    return out | {(asm_forms.NEVER_EMITTED, asm_forms.shape(target[i], a.register_names)) for i in left}


def check_forms(net, proj, fn, groups: list[dict], target) -> None:
    """Each group is what its reason says, and nothing matched in plain C has the same."""
    a = arch.get(target_code(net, proj, fn).arch)
    seen = None
    for group in groups:
        try:
            if a.asm_forms is not None:
                found = a.asm_forms.forms(group["reason"], target, group["at"])
            else:
                found = _common_forms(a, target, group["at"])
        except ValueError as error:
            raise NotProven(str(error)) from None
        if seen is None:
            seen = known_in_c(net, proj, fn)
        if proof := next((f for f in sorted(found) if f in seen[0]), None):
            raise NotProven(f"{seen[0][proof]} matched in plain C and has the same form ({proof[1]}): this compiler does "
                            "emit it, so C can. Read that function's source (get_function) and write it that way")
        if group["reason"] == asm_forms.NEVER_EMITTED and seen[1] < MATCHED_NEEDED:
            raise NotProven(f"only {seen[1]} functions here are matched in plain C: at least {MATCHED_NEEDED} are needed "
                            "before a form none of them has says what the compiler never emits")
        group["forms"] = sorted(form for _, form in found)


def attempts(net, fn) -> list[tuple[str, int | None]]:
    """The C to hold against the evidence: the best attempt, then the newest others that compiled."""
    rows = net.project_store(fn["project_id"]).all(
        "SELECT source,score FROM attempts WHERE function_id=? AND score IS NOT NULL AND source IS NOT NULL "
        "ORDER BY id DESC LIMIT ?", fn["id"], ATTEMPTS_TRIED * 3)
    out = {}
    for source, score in [(fn["best_source"], fn["best_score"]), *((r["source"], r["score"]) for r in rows)]:
        if source and source not in out and len(out) <= ATTEMPTS_TRIED:
            out[source] = score
    return list(out.items())


def check_attempt(net, proj, fn, target, covered: set[int], sources) -> tuple[str, int]:
    """(the first of `sources` that is plain C and the original beside the covered instructions, its score)."""
    from . import asm_allowance
    closest: list[str] | None = None
    asm = tried = 0
    for source, _ in sources:
        if asm_allowance.amount(net, proj, fn, source):
            asm += 1
            continue
        judged = net.judge_for_evidence(proj, fn, source)
        if judged is None:
            continue
        tried += 1
        mine, score = judged
        if score == 0:
            raise NotProven("one of the saved attempts matches in plain C: this function needs no assembly")
        if same_beside(target, mine, covered):
            return source, score
        far = elsewhere(target, mine, covered)
        if closest is None or len(far) < len(closest):
            closest = far
    if closest is None:
        raise NotProven("there is no plain C attempt of this function to judge" + (
            f" ({asm} of the saved ones have inline assembly)" if asm else "") + ": compile_and_diff C that matches "
            "everything but these instructions first (a call or nothing at all may stand in their place)")
    raise NotProven(f"the C attempts differ from the original beyond these instructions ({tried} judged). In the closest: " +
                    ("; ".join(closest[:5]) or "a branch goes elsewhere, or its order differs") +
                    (f"; and {len(closest) - 5} more places" if len(closest) > 5 else "") +
                    ". Match those in C first: in place of the covered instructions the attempt may have a call, or nothing")


def prove(net, proj, fn, items, sources=None) -> dict:
    """The evidence as it is kept, checked in full, or NotProven."""
    target = target_ops(net, proj, fn)
    if not target:
        raise NotProven("the app can't read this function's instructions")
    groups, covered = read_claim(net, proj, fn, items, target)
    check_forms(net, proj, fn, groups, target)
    source, score = check_attempt(net, proj, fn, target, covered, attempts(net, fn) if sources is None else sources)
    base = fn["vram"] or 0
    return {"target": _digest(fn["target"]), "insns": len(covered), "attempt": source, "score": score,
            "groups": [{"at": [base + target[i].at for i in g["at"]], "text": [target[i].listing for i in g["at"]],
                        "runs": [len(r) for r in runs(g["at"])], "reason": g["reason"], "why": g["why"],
                        "forms": g["forms"]} for g in groups]}


def items_of(evidence: dict) -> list[dict]:
    """Kept evidence as an agent would offer it: what a restore checks again."""
    return [{"at": [hex(a) for a in g["at"]], "reason": g["reason"], "why": g["why"]} for g in evidence.get("groups") or ()]


# --------------------------------------------------------------------------------------- what assembly it covers

def pieces(evidence: dict) -> list[tuple[str, ...]]:
    """The covered instructions, in the runs they stand in."""
    out = []
    for g in evidence["groups"]:
        at = 0
        for n in g["runs"]:
            out.append(tuple(g["text"][at:at + n]))
            at += n
    return out


@dataclass(frozen=True)
class Covered:
    """The check of a source's statements of assembly (inline_asm.Allowance) against the instructions that may be.
    (An object, not a closure: a compile may run in a worker process.)"""
    arch: str
    allowed: list
    what: str = "the function's evidence"

    def __call__(self, statements: list[tuple[str, ...]]) -> None:
        own = getattr(arch.get(self.arch).asm_forms, "same_instruction", None)
        same = own or (asm_forms.same_mnemonic if self.arch.startswith("x86") else asm_forms.same_instruction)
        left = [list(run) for run in self.allowed]
        for said in statements:
            if not said:
                raise inline_asm.AsmRefused(f"an empty asm statement is not in {self.what}: take it out, or write C that "
                                            "orders the code the same way")
            for run in left:
                n = len(said)
                at = next((i for i in range(len(run) - n + 1)
                           if all(same(x, y) for x, y in zip(said, run[i:i + n]))), None)
                if at is not None:
                    left.append(run[at + n:])
                    del run[at:]
                    break
            else:
                raise inline_asm.AsmRefused(
                    f"`{' / '.join(said)}` is not in {self.what}, which covers only " +
                    "; ".join(f"`{' / '.join(run)}`" for run in self.allowed) + ". Write the rest in C")


# ----------------------------------------------------------------------------------------------- agents and the user

def offer(net, agent, function: str, items, notes: str = "", project: str | None = None) -> str:
    """An agent says `function` needs inline assembly. Kept only when `prove` finds it true."""
    from . import asm_allowance
    from .network import NetworkError, model_of
    fn = net._function(function, project)
    store = net.project_store(fn["project_id"])
    proj = store.one("SELECT * FROM projects WHERE id=?", fn["project_id"])
    if fn["status"] != "open":
        raise NetworkError(f"{fn['name']} isn't open (it is {fn['status']}): only an open function can wait for inline assembly.")
    holder = store.one("SELECT agent_id FROM claims WHERE function_id=?", fn["id"])
    if holder is None or holder["agent_id"] != agent.id:
        raise NetworkError(f"you don't hold a claim on {fn['name']}: claim it by name first.")
    try:
        found = prove(net, proj, fn, items)
    except NotProven as error:
        raise NetworkError(f"Not accepted, and {fn['name']} is still yours: {str(error).rstrip('.')}.") from None
    found |= {"agent": agent.name, "model": model_of(agent.name), "t": time.time(), "notes": " ".join(notes.split())[:1000]}
    on = asm_allowance.allowed(net, proj, fn)
    with store.tx() as db:
        row = db.execute("SELECT status,meta,target FROM functions WHERE id=?", (fn["id"],)).fetchone()
        if row is None or row["status"] != "open" or _digest(row["target"]) != found["target"]:
            raise NetworkError(f"{fn['name']} changed while its evidence was checked. Look at it again.")
        meta = json.loads(row["meta"] or "{}") | {KEY: found}
        db.execute("UPDATE functions SET meta=? WHERE id=?", (json.dumps(meta), fn["id"]))
        if not on:
            db.execute("DELETE FROM claims WHERE function_id=?", (fn["id"],))
        net._event(db, fn["project_id"], agent.id, KEY,
                   f"{fn['name']}: {found['insns']} instructions need inline assembly ({', '.join(sorted({g['reason'] for g in found['groups']}))})")
    net.bump_generation(fn["project_id"])  # (a refusal of the same C is no longer its answer)
    if on:
        return (f"✅ Accepted: {fn['name']} needs inline assembly for {found['insns']} instructions, and the user allows it. You "
                f"still hold it: submit your C again with asm statements for exactly {_listed(found)}, everything else in C.")
    return (f"✅ Accepted: {fn['name']} waits with the functions that need inline assembly ({found['insns']} instructions: "
            f"{_listed(found)}). Only the user can allow it; your claim is released. Call claim_function for the next one.")


def _listed(evidence: dict) -> str:
    return "; ".join(f"`{' / '.join(run)}`" for run in pieces(evidence))


def give_back(net, function: str, project: str | None = None) -> None:
    """The user doesn't accept that a function needs assembly: agents get it as an ordinary open one again."""
    fn = net._function(function, project)
    with net.project_store(fn["project_id"]).tx() as db:
        row = db.execute("SELECT meta FROM functions WHERE id=?", (fn["id"],)).fetchone()
        meta = json.loads(row["meta"] or "{}")
        if meta.pop(KEY, None) is None:
            return
        db.execute("UPDATE functions SET meta=? WHERE id=?", (json.dumps(meta), fn["id"]))
        net._event(db, fn["project_id"], None, "reopen", f"{fn['name']}: you gave it back to the agents, to be matched in plain C")
    net.bump_generation(fn["project_id"])


def waiting(net, proj) -> list[dict]:
    """The open functions whose evidence was accepted."""
    rows = net.project_store(proj["id"]).all(
        f"SELECT id,name,n_insns,best_score,meta,target FROM functions WHERE project_id=? AND status='open' AND {WAITING} "
        "ORDER BY name", proj["id"])
    return [{"id": r["id"], "name": r["name"], "insns": r["n_insns"], "best": r["best_score"], "asm": e["insns"],
             "agent": e.get("agent"), "t": e.get("t"), "groups": e["groups"]} for r in rows if (e := saved(r))]


# An SQL condition on `functions` (as asm_type.py's partial index has it, so a poll reads those few rows alone); `saved`
# then reads what is there
WAITING = f"instr(meta,'\"{KEY}\"')>0"
NOT_WAITING = f"(meta IS NULL OR instr(meta,'\"{KEY}\"')=0)"


def any_waiting(net, proj) -> bool:
    """Whether a function may wait here at all: what the project's page asks every second, so the answer is kept until a
    function changes (project_totals.map_revision)."""
    store, kept = net.project_store(proj["id"]), net.__dict__.setdefault("_asm_waiting", {})
    row = store.one("SELECT map_revision FROM project_totals WHERE project_id=?", proj["id"])
    revision = row["map_revision"] if row is not None else None
    have = kept.get(proj["id"])
    if have is None or revision is None or have[0] != revision:
        found = store.one(f"SELECT id FROM functions WHERE project_id=? AND {WAITING} LIMIT 1", proj["id"]) is not None
        have = kept[proj["id"]] = (revision, found)
    return have[1]


def view(fn) -> dict | None:
    """The evidence for a function's page."""
    found = saved(fn)
    return found and {k: found.get(k) for k in ("agent", "model", "t", "notes", "insns", "score", "groups", "attempt")}
