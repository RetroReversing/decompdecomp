"""Where everything a native GBA port's C names is, and what stands in for what has no C (consoles/gba/native).

`Placement` reads what every compiled file has and needs (lower.Module.facts), the project's names and the ROM, and says:

- **data**: at its console address, in the console's memory or the ROM, unless only the C has it (or C written for the port has it another
  way): then it is a variable of the program;
- **functions**: the C of each, the assembly translated (translate.py), the BIOS calls and compiler helpers the port supplies itself,
  and those nothing supplies;
- **what the game needs**: what `main` can reach by name, so a function without C that only unused code calls doesn't
  stop the link.
"""
from __future__ import annotations

from collections import defaultdict

from ....arch.arm import arm_b_dest, thumb_bl_dest
from ..labels import address as named
from ..sdk_library import identify
from .standins import STAND_INS
from .translate import Translator

ROM, ROM_END = 0x08000000, 0x0E000000
TABLE = 0x4000  # bytes of a table in the ROM that are searched for functions' addresses
WORDS = {"params": ["i64"] * 8, "extends": [""] * 8, "returns": "i64", "returned": "i64"}  # how C calls translated assembly
SYNTHETIC = 0x0F000000  # function addresses for C the console never had: no console memory is there
# what the compiler's own library does, which the port has in C (runtime.c, port_rt_*), by its proven name or, for a function with no
# C whose bytes the app doesn't know, never
RUNTIME = ("__divsi3", "__udivsi3", "__modsi3", "__umodsi3", "memcpy", "memmove", "memset", "memcmp", "strcpy", "strcmp", "strlen", "strcat")
NOTHING = ("__gccmain", "__main")  # what agbcc calls at main's start; nothing does here
GROUPS = {
    "asm": "assembly the port couldn't translate: the game stops at one until it has C (in the project's port/native folder)",
    "library": "library functions with no C and no stand-in: the game stops at one until it has C (in the project's port/native folder)",
    "refused": "functions whose C doesn't compile or place for this computer yet",
    "open": "functions not matched, with no saved C that will do",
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


# Calls the original compiler writes as instructions of its own, so no function of the game has the name: GCC does
# `abs` in line, while the port's compiler (which takes no builtins) calls it. A game's own function of the name wins.
BUILTINS = ("abs",)


class Placement:
    """`files`: {file: facts}; `functions`: every function of the project, each {name, vram, size, thumb, code, status, why?};
    `address(name)`, `next_after(address)` and `image` are the project's. `guesses`: the files whose C is a saved attempt
    rather than matched: one that names something the project doesn't have is left out (`rejected`: {file: why}). `written`: the files
    of C written for the port, whose data is theirs."""

    def __init__(self, files: dict[str, dict], functions: list[dict], address, next_after, image: bytes, guesses=frozenset(), written=frozenset()):
        self.files, self.address, self.next_after, self.image, self.written = files, address, next_after, image, written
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
        self.supplied: dict[str, tuple] = {}  # function -> ("bios", steps) | ("runtime", name) | ("assembly",) | ("standin", name) | ("nothing",)
        assembly = {f["name"] for f in functions if (f["status"] == "asm" or "why" in f) and f["code"] and f["name"] not in self.home
                    and self.at[f["vram"]] is f and ROM <= f["vram"] < ROM + len(image)}
        for f in functions:
            if f["name"] not in self.home and (how := self._supply(f, f["name"] in assembly)):
                self.supplied[f["name"]] = how
        for name in BUILTINS:
            if (name not in self.byname and name not in self.home and address(name) is None
                    and any(name in facts["calls"] for facts in files.values())):
                self.supplied[name] = ("runtime", name)
        self.translation = Translator(functions, image, {n for n, how in self.supplied.items() if how[0] == "assembly"})
        for name in self.translation.refused:
            del self.supplied[name]
        self.missing: dict[str, dict] = {}  # name -> {"kind", "why", "users"}
        self.values: dict[str, str] = {}
        self._place_data()
        self._check_guesses()

    @staticmethod
    def _defined(files) -> set[str]:
        return {n for facts in files.values() for n in facts["defines"]}

    def _supply(self, f: dict, assembly: bool = False):
        if steps := bios_call(f["code"], f["thumb"]):
            return "bios", steps
        known = identify(f["code"]) if f["code"] else None
        name = known["name"] if known else f["name"] if f["name"] in NOTHING else ""
        if name in RUNTIME:
            return "runtime", name
        if name in NOTHING:
            return ("nothing",)
        if assembly:  # its own code does what it did, which no stand-in for a sound library does
            return ("assembly",)
        return ("standin", name) if name in STAND_INS else None

    def in_words(self, name: str) -> bool:
        """Whether a function takes its registers' words, not what C declares: it is translated assembly."""
        return self.supplied.get(self.canonical(name), ("",))[0] == "assembly"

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
        return f"@game__{name}", WORDS if self.in_words(name) else self.signatures.get(name)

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
        return f"inttoptr (i32 {at} to ptr)" if at is not None else "null"

    def private(self, name: str) -> str:
        from .lower import Refused
        if (at := self.address(name)) is not None:
            return f"inttoptr (i32 {at} to ptr)"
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
            return "asm", "it is in assembly" + (f" that couldn't be translated: {w}" if (w := self.translation.refused.get(f["name"])) else "")
        return "open", "it isn't matched yet" + (f", and {f['guess_why']}" if f.get("guess_why") else "")

    # ---- data ----

    def data(self, name: str) -> str:
        return self.values.get(name, "null")

    def defines(self, name: str) -> bool:
        """Whether the C's own definition of this datum is the one the port uses."""
        return name in self.free

    def _place_data(self) -> None:
        seen: dict[str, list[tuple[str, dict]]] = defaultdict(list)
        for file, facts in self.files.items():
            for name, d in facts["data"].items():
                seen[name].append((file, d))
        self.free: dict[str, int] = {}  # data that is a variable of the program, and its size
        for name, uses in sorted(seen.items()):
            at = self.address(name)
            theirs = any(d["how"] == "defines" and f in self.written for f, d in uses)
            if at is not None and not theirs:
                self.values[name] = f"inttoptr (i32 {at} to ptr)"
            elif theirs or any(d["how"] != "needs" for _, d in uses):
                self.free[name] = max(d["size"] for _, d in uses)
                self.values[name] = f"@game__{name}"
            else:
                self._miss(name, "address", "the project has no address for it", [u for u, _ in uses])

    def _check_guesses(self) -> None:
        solid = {name for file, facts in self.files.items() if file not in self.guesses for name in facts["data"]}
        for file in sorted(self.guesses & set(self.files)):
            facts = self.files[file]
            for name, d in facts["data"].items():
                if name not in solid and self.address(name) is None and d["how"] == "needs":
                    self.rejected[file] = f"its saved C names {name}, which the project has no address for"
            for name in facts["calls"]:
                if self.have(name) or self.canonical(name) in self.byname:
                    continue
                if named(name) is not None:  # (an address in its name, but no function starts there)
                    self.rejected[file] = f"its saved C jumps to {name}, where no function starts"
                elif self.address(name) is None:
                    self.rejected[file] = f"its saved C calls {name}, which the project doesn't have"

    def _miss(self, name: str, kind: str, why: str, users: list[str]) -> None:
        entry = self.missing.setdefault(name, {"kind": kind, "why": why, "users": set()})
        entry["users"] |= set(users)

    # ---- what the game needs ----

    def functions_in(self, name: str) -> list[str]:
        """The functions whose addresses a datum of the ROM holds, up to the next name."""
        at = self.address(name)
        if name in self.free or at is None or not ROM <= at < ROM + len(self.image):
            return []
        end = min(self.next_after(at) or ROM_END, at + TABLE, ROM + len(self.image) - 3)
        words = {int.from_bytes(self.image[a - ROM:a - ROM + 4], "little") for a in range(at + -at % 4, end, 4)}
        return sorted(f["name"] for w in words if (f := self.at.get(w & ~1)) and w & 1 == int(f["thumb"]))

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
                have = self.have(name)
                if not have:
                    self._miss(name, *self.why_missing(name), [user])
                if name in self.byname and name not in seen and (not have or self.in_words(name)):
                    # what its C will need, or its translation does, as far as its code says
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
            todo += [(n, name) for datum in facts["data"] for n in self.functions_in(datum)]
        for entry in self.missing.values():  # data's users were every file; only the ones the game reaches count
            entry["needed"] = bool(entry["users"] & (files | seen | {"the game's start"}))
        return files
