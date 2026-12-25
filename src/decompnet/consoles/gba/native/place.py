"""Where everything a native GBA port's C names is, and what stands in for what has no C (consoles/gba/native).

`Placement` reads what every compiled file has and needs (lower.Module.facts), the project's names and the ROM, and says:

- **data**: which stays at its console address (it holds no pointer, so this computer lays it out the same), which becomes a
  variable of the port, filled at start from where the console has it with each pointer made this computer's (runtime.c), and
  which can't be placed, with why;
- **functions**: the C of each, the BIOS calls and compiler helpers the port supplies itself, and those nothing supplies;
- **what the game needs**: what `main` can reach by name, so a function without C that only unused code calls doesn't
  stop the link.
"""
from __future__ import annotations

import bisect
from collections import defaultdict

from ....arch.arm import arm_b_dest, thumb_bl_dest
from ..labels import address as named
from ..sdk_library import identify
from .standins import STAND_INS

ROM, ROM_END = 0x08000000, 0x0E000000
RAM = ((0x02000000, 0x02040000), (0x03000000, 0x03008000))
SYNTHETIC = 0x0F000000  # function addresses for C the console never had: no console memory is there
# what the compiler's own library does, which the port has in C (runtime.c, port_rt_*), by its proven name or, for a function with no
# C whose bytes the app doesn't know, never
RUNTIME = ("__divsi3", "__udivsi3", "__modsi3", "__umodsi3", "memcpy", "memmove", "memset", "memcmp", "strcpy", "strcmp", "strlen", "strcat")
NOTHING = ("__gccmain", "__main")  # what agbcc calls at main's start; nothing does here
GROUPS = {
    "asm": "functions still in assembly: the game stops at one until it has C (in the project's port/native folder, or behind #ifdef PORT)",
    "library": "library functions with no C and no stand-in: the game stops at one until it has C (in the project's port/native folder)",
    "refused": "functions whose C doesn't compile or place for this computer yet",
    "open": "functions not matched, with no saved C that will do",
    "union": "data whose union hides where its pointers are: it needs its C",
    "conflict": "data declared one way with pointers and another way without: the declarations need to agree",
    "address": "names the project has no address for",
}


def bios_call(code: bytes, thumb: bool) -> list[tuple] | None:
    """What a function that only makes a BIOS call does: [("set", register, value) | ("swi", number) | ("result",)], or None when it does
    anything else. The SDK has one such stub for each call, some setting an argument first or returning r1."""
    if not thumb:
        return None
    steps, called = [], False
    for i in range(0, min(len(code), 24) - 1, 2):
        op = int.from_bytes(code[i:i + 2], "little")
        if op == 0x4770:  # bx lr
            return steps if called else None
        if op >> 8 == 0xDF:
            steps.append(("swi", op & 0xFF))
            called = True
        elif op >> 11 == 4:  # mov rN, #imm
            steps.append(("set", op >> 8 & 7, op & 0xFF))
        elif op in (0x1C08, 0x4608):  # mov r0, r1
            steps.append(("result",))
        else:
            return None
    return None


class Placement:
    """`files`: {file: facts}; `functions`: every function of the project, each {name, vram, size, thumb, code, status, why?};
    `address(name)`, `next_after(address)` and `image` are the project's. `guesses`: the files whose C is a saved attempt
    rather than matched: where they disagree with the matched C about a datum, or name something the project doesn't have,
    they are left out (`rejected`: {file: why})."""

    def __init__(self, files: dict[str, dict], functions: list[dict], address, next_after, image: bytes, guesses=frozenset()):
        self.files, self.address, self.next_after, self.image = files, address, next_after, image
        self.guesses, self.rejected = set(guesses), {}
        self.at = {}
        for f in functions:
            if f["vram"] not in self.at or f["name"] in self._defined(files):
                self.at[f["vram"]] = f
        self.byname = {f["name"]: f for f in functions}
        self.signatures, self.home = {}, {}
        for file, facts in files.items():
            for name in facts["defines"]:
                self.signatures[name], self.home[name] = facts["signatures"][name], file
        self.synthetic = {n: SYNTHETIC + 16 * i for i, n in enumerate(sorted(n for n in self.home if n not in self.byname and address(n) is None))}
        self.supplied: dict[str, tuple] = {}  # function -> ("bios", steps) | ("runtime", name) | ("nothing",)
        for f in functions:
            if f["name"] not in self.home and (how := self._supply(f)):
                self.supplied[f["name"]] = how
        self.missing: dict[str, dict] = {}  # name -> {"kind", "why", "users"}
        self.moved: dict[str, dict] = {}  # datum -> {"at", "count", "size", "size32", "fields", "defined"}
        self.values: dict[str, str] = {}
        self._place_data()
        self._check_guesses()

    @staticmethod
    def _defined(files) -> set[str]:
        return {n for facts in files.values() for n in facts["defines"]}

    def _supply(self, f: dict):
        if steps := bios_call(f["code"], f["thumb"]):
            return "bios", steps
        known = identify(f["code"]) if f["code"] else None
        name = known["name"] if known else f["name"] if f["name"] in NOTHING else ""
        if name in RUNTIME:
            return "runtime", name
        if name in STAND_INS:
            return "standin", name
        return ("nothing",) if name in NOTHING or name.startswith("_call_via_") else None

    # ---- functions ----

    def canonical(self, name: str) -> str:
        """The name a function has now: a caller may still use an earlier one."""
        if name in self.home or name in self.supplied:
            return name
        at = self.address(name)
        if at is not None and (f := self.at.get(at & ~1)):
            return f["name"]
        return name

    def link(self, name: str) -> tuple[str, dict | None]:
        name = self.canonical(name)
        return f"@game__{name}", self.signatures.get(name)

    def token(self, name: str) -> int | None:
        """A function's address as the game sees it."""
        name = self.canonical(name)
        if f := self.byname.get(name):
            return f["vram"] | int(f["thumb"])
        if name in self.synthetic:
            return self.synthetic[name] | 1
        return self.address(name)

    def function(self, name: str) -> str:
        at = self.token(name)
        return f"inttoptr (i64 {at} to ptr)" if at is not None else "null"

    def private(self, name: str) -> str:
        from .lower import Refused
        if (at := self.address(name)) is not None:
            return f"inttoptr (i64 {at} to ptr)"
        raise Refused(f"it takes the address of {name}, which is only in its own C")

    def have(self, name: str) -> bool:
        name = self.canonical(name)
        return name in self.home or name in self.supplied

    def why_missing(self, name: str) -> tuple[str, str]:
        f = self.byname.get(self.canonical(name))
        if f is None:
            return "address", "the project has no function of this name"
        if f.get("why"):
            return "refused", f["why"]
        if known := identify(f["code"]) if f["code"] else None:
            return "library", f"{known['name']}, library code with no C"
        if f["status"] == "asm":
            return "asm", "it is in assembly"
        return "open", "it isn't matched yet" + (f", and {f['guess_why']}" if f.get("guess_why") else "")

    # ---- data ----

    def data(self, name: str) -> str:
        return self.values.get(name, "null")

    def defines(self, name: str) -> bool:
        """Whether the C's own definition of this datum is the one the port uses."""
        return self.moved.get(name, {}).get("defined", False) or name in self.free

    def _place_data(self) -> None:
        seen: dict[str, list[tuple[str, dict]]] = defaultdict(list)
        for file, facts in self.files.items():
            for name, d in facts["data"].items():
                seen[name].append((file, d))
        self.free: set[str] = set()  # data of the C's own that the console's layout has no place for
        low: dict[str, int] = {}
        for name, uses in sorted(seen.items()):
            uses = [(f, d) for f, d in uses if f not in self.guesses] or uses  # matched C says what a datum is
            users, at = [u for u, _ in uses], self.address(name)
            mine = [d for _, d in uses if d["how"] == "defines"]
            shaped = [d for _, d in uses if not d["same"]]
            if at is None:
                if any(d["how"] != "needs" for _, d in uses):
                    self.free.add(name)
                    self.values[name] = f"@game__{name}"
                else:
                    self._miss(name, "address", "the project has no address for it", users)
                continue
            if any(d["fields"] is None for d in shaped):
                self._miss(name, "union", "a union in it hides where its pointers are", users)
            elif not shaped:
                if mine and ROM <= at < ROM_END:  # its bytes are in the C: nothing of the ROM is needed
                    self.moved[name] = {**self._extent(at, mine[0]), "defined": True}
                else:
                    low[name] = at
            else:
                best = max(mine or shaped, key=lambda d: (len(d["fields"] or ()), d["size"]))
                plain = [d for _, d in uses if d["same"] and not d["open"] and d["size"] > 4]
                if plain and not mine:
                    self._miss(name, "conflict", "some C declares it with pointers and some without", users)
                    continue
                self.moved[name] = {**self._extent(at, best), "defined": bool(mine)}
        self.starts = sorted((m["at"], name) for name, m in self.moved.items())
        for name in self.moved:
            self.values[name] = f"@game__{name}"
        for name, at in low.items():
            inside = self._inside(at)
            self.values[name] = inside or f"inttoptr (i64 {at} to ptr)"
        # two names for one place, or a name for a part of another: the bigger one holds both
        for name in list(self.moved):
            if (owner := self._owner(self.moved[name]["at"], name)) and not self.moved[name]["defined"]:
                if inside := self._inside(self.moved[name]["at"], name):
                    self.values[name] = inside
                    self.moved[name]["within"] = owner
        self.moved = {n: m for n, m in self.moved.items() if "within" not in m}
        self.starts = sorted((m["at"], name) for name, m in self.moved.items())

    def _check_guesses(self) -> None:
        solid: dict[str, dict] = {}
        for file, facts in self.files.items():
            if file not in self.guesses:
                for name, d in facts["data"].items():
                    if name not in solid or not d["same"]:
                        solid[name] = d
        for file in sorted(self.guesses & set(self.files)):
            facts = self.files[file]
            for name, d in facts["data"].items():
                if name in solid:
                    theirs = solid[name]
                    if d["same"] != theirs["same"] or not d["same"] and d["fields"] != theirs["fields"]:
                        self.rejected[file] = f"its saved C declares {name} otherwise than the matched C does"
                elif self.address(name) is None and d["how"] == "needs":
                    self.rejected[file] = f"its saved C names {name}, which the project has no address for"
            for name in facts["calls"]:
                if self.have(name) or self.canonical(name) in self.byname:
                    continue
                if named(name) is not None:  # (an address in its name, but no function starts there)
                    self.rejected[file] = f"its saved C jumps to {name}, where no function starts"
                elif self.address(name) is None:
                    self.rejected[file] = f"its saved C calls {name}, which the project doesn't have"

    def _extent(self, at: int, d: dict) -> dict:
        """How many elements a datum has: what its C says, or as many as fit before the next name."""
        count = 1
        if d["open"] and d["size32"]:
            end = self.next_after(at)
            limit = ROM + len(self.image) if at >= ROM else next((hi for lo, hi in RAM if lo <= at < hi), at + d["size32"])
            count = max(1, (min(end or limit, limit) - at) // d["size32"])
        return {"at": at, "count": count, "size": d["size"], "size32": d["size32"], "fields": d["fields"] or [(0, 0, d["size"], False)]}

    def _owner(self, at: int, but: str = "") -> str | None:
        """The moved datum whose bytes on the console include `at`."""
        i = bisect.bisect_right(self.starts, (at, "\x7f")) - 1
        while i >= 0:
            start, name = self.starts[i]
            m = self.moved[name]
            if name != but and start <= at < start + m["count"] * m["size32"] and (start < at or not but or name < but
                                                                                 or m["count"] * m["size32"] > self.moved[but]["count"] * self.moved[but]["size32"]):
                return name
            if at - start > 0x40000:
                break
            i -= 1
        return None

    def _inside(self, at: int, but: str = "") -> str | None:
        """An address inside a moved datum, as the place its field has here."""
        if (name := self._owner(at, but)) is None:
            return None
        m = self.moved[name]
        index, rest = divmod(at - m["at"], m["size32"])
        for off32, off, size, _ in m["fields"]:
            if off32 <= rest < off32 + max(size, 1):
                return f"getelementptr (i8, ptr @game__{name}, i64 {index * m['size'] + off + rest - off32})"
        return None

    def _miss(self, name: str, kind: str, why: str, users: list[str]) -> None:
        entry = self.missing.setdefault(name, {"kind": kind, "why": why, "users": set()})
        entry["users"] |= set(users)

    # ---- what the game needs ----

    def pointers_in(self, name: str) -> list[int]:
        """What the console's copy of a moved datum in the ROM points at."""
        m, out = self.moved[name], []
        if m["defined"] or not ROM <= m["at"] < ROM_END:
            return out
        for i in range(m["count"]):
            for off, _, _, pointer in m["fields"]:
                if pointer:
                    at = m["at"] - ROM + i * m["size32"] + off
                    out.append(int.from_bytes(self.image[at:at + 4], "little"))
        return out

    def reached_from(self, f: dict) -> list[str]:
        """The functions a function with no C calls, or holds the address of, by its instructions."""
        code, out = f["code"], set()
        for i in range(0, len(code) - 3, 2 if f["thumb"] else 4):
            at = (thumb_bl_dest if f["thumb"] else arm_b_dest)(code, i, f["vram"] + i)
            if at is not None and at != f["vram"] and at in self.at:
                out.add(self.at[at]["name"])
            if (f["vram"] + i) % 4 == 0:
                word = int.from_bytes(code[i:i + 4], "little")
                if (g := self.at.get(word & ~1)) and word & 1 == int(g["thumb"]) and g is not f:
                    out.add(g["name"])
        return sorted(out)

    def needed(self, roots: list[str]) -> set[str]:
        """The files `roots` (functions) can reach by name, through calls, addresses taken and the tables they read. Records what
        they lack in `missing`."""
        files, todo, seen = set(), [(self.canonical(r), "the game's start") for r in roots], set()
        while todo:
            name, user = todo.pop()
            if name not in self.home:
                if not self.have(name):
                    self._miss(name, *self.why_missing(name), [user])
                    if name in self.byname and name not in seen:  # what its C will need, as far as its code says
                        seen.add(name)
                        todo += [(n, name) for n in self.reached_from(self.byname[name])]
                continue
            if name in seen:
                continue
            seen.add(name)
            file = self.home[name]
            if file in files:
                continue
            files.add(file)
            facts = self.files[file]
            todo += [(self.canonical(n), name) for n in facts["calls"]]
            for datum in facts["data"]:
                if datum in self.moved:
                    todo += [(f["name"], datum) for at in set(self.pointers_in(datum)) if (f := self.at.get(at & ~1)) and at & 1 == int(f["thumb"])]
        for entry in self.missing.values():  # data's users were every file; only the ones the game reaches count
            entry["needed"] = bool(entry["users"] & (files | seen | set(self.moved) | {"the game's start"}))
        return files
