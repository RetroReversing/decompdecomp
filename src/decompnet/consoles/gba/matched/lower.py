"""One matched GBA function's LLVM IR (wasm32, unoptimised) made to run inside the machine (consoles/gba/matched).

The GBA and wasm32 share their byte order, pointer size and most of their struct layout, so the function's own work
needs nothing. What does:

- **Names** become the numbers they are on the console: data at its address, a function whose address is taken as that
  address (bit 0 set for Thumb).
- **Calls** go through the ARM's registers, whatever the C on either side declares: the arguments' words into
  gba_w(slot, word), then gba_call(address, words), whose result is r0 and r1. The runtime (runtime.c) runs the callee's C
  or lets the machine run the ROM's code. An argument the callee didn't expect, or a result a `void` function left
  in r0, is then exactly as wrong as on the console, and no prototype has to agree with another.
- **The entry** (`gba_entry_<address>`) reads the function's own arguments from the registers and the stack the same way.
- **Memory** reads and writes stay in the order and size the C has them (volatile): they may be hardware registers, or a
  flag an interrupt sets.
- **Time**: each basic block says how many of the machine's cycles it stands for (gba_tick): the original function's cost shared
  out over its blocks. The runtime delivers interrupts there, so a loop waiting for one ends.
- A shift by 32 or more gives 0 (or the sign) as the ARM's register shifts do, and a division by zero gives 0 as
  libgcc's does, where WebAssembly takes the shift modulo 32 and stops the program.

Data the C defines itself (a string, a constant table, a static variable) is used where the game keeps it: where the
project says, else where the matched object's references into it, linked at the function's address, point
(`placed`; placed.py), else, for constants, where the ROM holds those bytes. So the ROM's own code and the DMA see it
too. A function whose data can't be placed is refused, and runs as the ROM's own code.

A struct returned by value goes where agbcc puts it (abi.py): in r0, or through a pointer in r0.
"""
from __future__ import annotations

import re
from collections import Counter

from ....port.wasm import beir
from . import abi


class Refused(ValueError):
    """Why a function can't run from its C: it runs as the ROM's own code instead."""


class NeedsPacking(Refused):
    """It has a struct with an 8-byte field, which agbcc aligns to 4 and wasm32 to 8: compile it packed to 4."""


HEAD = """target datalayout = "e-m:e-p:32:32-p10:8:8-p20:8:8-i64:64-n32:64-S128-ni:1:10:20"
target triple = "wasm32-unknown-unknown-unknown"
"""
IMPORTS = {"gba_arg": "i32 @gba_arg(i32)", "gba_w": "void @gba_w(i32, i32)", "gba_call": "i64 @gba_call(i32, i32)",
           "gba_ret": "void @gba_ret(i64)", "gba_tick": "void @gba_tick(i32)", "gba_copy": "void @gba_copy(i32, i32, i32)",
           "gba_fill": "void @gba_fill(i32, i32, i32)"}
HELPERS = """
define internal i32 @arm.shl(i32 %a, i32 %n) alwaysinline {
  %b = and i32 %n, 255
  %big = icmp ugt i32 %b, 31
  %m = and i32 %b, 31
  %s = shl i32 %a, %m
  %r = select i1 %big, i32 0, i32 %s
  ret i32 %r
}
define internal i32 @arm.lshr(i32 %a, i32 %n) alwaysinline {
  %b = and i32 %n, 255
  %big = icmp ugt i32 %b, 31
  %m = and i32 %b, 31
  %s = lshr i32 %a, %m
  %r = select i1 %big, i32 0, i32 %s
  ret i32 %r
}
define internal i32 @arm.ashr(i32 %a, i32 %n) alwaysinline {
  %b = and i32 %n, 255
  %big = icmp ugt i32 %b, 31
  %m = select i1 %big, i32 31, i32 %b
  %r = ashr i32 %a, %m
  ret i32 %r
}
""" + "".join(f"""define internal {t} @arm.{op}.{t}({t} %a, {t} %b) alwaysinline {{
  %zero = icmp eq {t} %b, 0
{f'''  %least = icmp eq {t} %a, {least}
  %minus = icmp eq {t} %b, -1
  %over = and i1 %least, %minus
  %bad = or i1 %zero, %over
''' if op[0] == "s" else '''  %bad = or i1 %zero, false
'''}  %d = select i1 %bad, {t} 1, {t} %b
  %q = {op} {t} %a, %d
  %r = select i1 %zero, {t} 0, {t} %q
  ret {t} %r
}}
""" for op in ("sdiv", "udiv", "srem", "urem") for t, least in (("i32", -1 << 31), ("i64", -1 << 63)))

_NAME = r'@(?:"[^"]+"|[\w.$]+)'
_GLOBAL = re.compile(rf"^({_NAME}) = ((?:[a-z_]+(?:\([^)]*\))? )*?)(global|constant) (.*)$")
_DEFINE = re.compile(rf"^define ([^@]*)({_NAME})\((.*)\)([^()]*(?:\([^()]*\)[^()]*)*)\{{$")
_CALL = re.compile(r"^  (?:(%[\w.]+) = )?(?:tail |musttail |notail )?call (.*)$")
_ARITH = re.compile(r"^  (%[\w.]+) = (shl|lshr|ashr|sdiv|udiv|srem|urem) (?:nuw |nsw |exact )*(i32|i64) (.+), (\S+)$")
_ACCESS = re.compile(r"^(  (?:%[\w.]+ = load|store)) (?!volatile|atomic)")
_LABEL = re.compile(r'^("[^"]+"|[\w.$-]+):')
_REF = re.compile(rf"({_NAME})")
_ATTRIBUTE = re.compile(r"\b(?:noundef|nonnull|noalias|nocapture|readonly|readnone|writeonly|returned|inreg|nofree|immarg|"
                        r"nest|dead_on_unwind|writable|align \d+|dereferenceable(?:_or_null)?\(\d+\)|captures\([^)]*\))(?=\s|$)")
_KEPT_INTRINSICS = ("llvm.va_", "llvm.stack", "llvm.abs", "llvm.ctlz", "llvm.cttz", "llvm.fshl", "llvm.fshr", "llvm.umul",
                    "llvm.smax", "llvm.smin", "llvm.umax", "llvm.umin", "llvm.bswap", "llvm.fmuladd", "llvm.fabs")


def _bare(name: str) -> str:
    return name[1:].strip('"')


def parameter(text: str) -> dict:
    """One parameter or argument: {"type", "value", "byval", "sret", "signed"}."""
    out = {"byval": None, "sret": None, "signed": bool(re.search(r"\bsignext\b", text))}
    if text.strip() == "...":
        return {**out, "type": "...", "value": ""}
    kind, rest = beir.take_type(text)
    for word in ("byval", "sret"):
        if m := re.search(rf"\b{word}\(", rest):
            depth, i = 0, m.end() - 1
            while True:
                depth += {"(": 1, ")": -1}.get(rest[i], 0)
                i += 1
                if not depth:
                    break
            out[word] = rest[m.end():i - 1]
            rest = rest[:m.start()] + rest[i:]
    rest = _ATTRIBUTE.sub("", re.sub(r"\b(?:zeroext|signext)\b", "", rest))
    return {**out, "type": kind.strip(), "value": rest.strip()}


def _arguments(text: str) -> tuple[str, str]:
    """(inside the parentheses, what follows them) of `text`, which starts with one."""
    depth, quoted = 0, False
    for i, ch in enumerate(text):
        if ch == '"':
            quoted = not quoted
        elif not quoted:
            depth += {"(": 1, ")": -1}.get(ch, 0)
            if not depth:
                return text[1:i], text[i + 1:]
    raise Refused("its compiled form couldn't be read")


class Function:
    """Lowers one function's module. `address` and `is_thumb` answer for the project's names; `find_data(bytes, align,
    near)` says where the ROM holds some bytes (None: nowhere), one of the addresses `near` first. `placed()` is
    {"names": {static or constant: address}, "constants": [address]} from the matched object (placed.py), `records()`
    the module's record layouts and `convention` the compiler's struct rule (abi.py). `packed`: compiled with
    -fpack-struct=4."""

    def __init__(self, text: str, name: str, vram: int, cost: tuple[int, int], address, is_thumb, find_data, *,
                 placed=None, records=None, convention: str | None = None, packed: bool = False, entry_name: str | None = None,
                 code: bytes = b""):
        self.entry_name = entry_name
        # the aligned words of the function's own bytes, the addresses its literal pool holds among them
        self.literals = {int.from_bytes(code[i:i + 4], "little") for i in range(-vram % 4, len(code) - 3, 4)}
        self.text, self.name, self.vram, self.cost = text, name, vram, cost
        self.address, self.is_thumb, self.find_data = address, is_thumb, find_data
        self.placed, self.records, self.convention, self.packed = placed, records, convention, packed
        self._placed: dict | None = None
        self.types = beir.Types(text)
        self.fresh = 0
        self.values: dict[str, int] = {}  # a global's name -> its address
        self.calls: list[dict] = []  # {"address", "callee", "passed", "result", "variadic"}, for calls.json
        self.intrinsics: set[str] = set()
        self.defined = {_bare(m[2]) for line in text.split("\n") if (m := _DEFINE.match(line))}
        self.functions = self.defined | {_bare(m[1]) for m in re.finditer(rf"^declare [^@\n]*({_NAME})\(", text, re.M)}
        self.signature: dict | None = None
        self.uses: Counter = Counter()  # how often the function being lowered names each value (once: a result it drops)

    def tmp(self) -> str:
        self.fresh += 1
        return f"%gba.{self.fresh}"

    def size(self, kind: str) -> int:
        return self.types.layout(kind)[0]

    def kind(self, p: dict) -> str:
        """A parameter's kind as the call check compares it: its type, or "struct N" for N bytes by value."""
        return f"struct {self.size(p['byval'])}" if p["byval"] else p["type"]

    # ---- names ----

    def number(self, name: str) -> int:
        """The address a name stands for, bit 0 set for a Thumb function."""
        if name in self.values:
            return self.values[name]
        if name in self.defined and name != self.name:
            raise Refused(f"it takes the address of {name}, which is only in its own C")
        at = self.vram if name == self.name else self.address(name)
        if at is None:
            raise Refused(f"the project doesn't say where {name} is")
        thumb = self.is_thumb(at)
        if thumb == "both" and name in self.functions:
            raise Refused(f"it takes the address of {name}, where code of the other mode is loaded too")
        if thumb and name not in self.functions:
            # a function the C declares as data (`extern u8 f[];`) still links with its Thumb bit: the ROM's own
            # word says which was meant, and without one it is the linker's rule, the bit set
            thumb = at | 1 in self.literals or (thumb is True and at not in self.literals)
        self.values[name] = at | 1 if thumb else at
        return self.values[name]

    def pin(self, line: str, keep: set[str] = frozenset()) -> str:
        """The line with every name a number; the functions of this module in `keep` stay."""
        def swap(m):
            name = _bare(m[1])
            if name in keep or name.startswith(("llvm.", "gba_", "arm.")):
                return m[0]
            return f"inttoptr (i32 {self.number(name)} to ptr)"
        return _REF.sub(swap, line)

    def known_places(self) -> dict:
        """Where the matched object puts its data (placed.py); why it can't say is kept for a variable that needs it."""
        if self._placed is None:
            self._placed = {"names": {}, "constants": [], "why": None}
            if self.placed is not None:
                try:
                    self._placed.update(self.placed())
                except Refused as why:
                    self._placed["why"] = str(why)
        return self._placed

    def own_name(self, name: str) -> str:
        """The C name of one of clang's: `function.variable.1` is `variable`."""
        return re.sub(r"(?:\.\d+)+$", "", name.removeprefix(f"{self.name}."))

    def globals(self, lines: list[str]) -> None:
        """Data the module declares or defines, each at its console address."""
        own = []
        for line in lines:
            if not (m := _GLOBAL.match(line)) or m[1].startswith("@llvm."):
                continue
            name, words = _bare(m[1]), m[2].split()
            if "external" in words:
                continue
            if "private" not in words and "." not in name and (at := self.address(name)) is not None:
                self.values[name] = at  # the project knows this datum, a static too: the game's copy is the one in use
                continue
            own.append((name, m[3], m[4], "private" in words))
        named = Counter(self.own_name(name) for name, _, _, private in own if not private)
        left = []
        for name, kind, rest, private in own:
            at = None
            if not private:
                shown = self.own_name(name)
                places = self.known_places()
                if named[shown] == 1:  # two statics of one name: which is which isn't told
                    at = places["names"].get(shown)
                if kind != "constant":
                    if at is None:
                        why = places["why"] or "nothing in the matched code shows it"
                        raise Refused(f"it keeps a variable of its own ({shown}) whose place in RAM isn't known ({why})")
                    self.values[name] = at
                    continue
            left.append((name, kind, rest, at))
        while left:  # a table can point at a string placed after it
            waiting = {n for n, *_ in left}
            again = []
            for name, kind, rest, at in left:
                try:
                    self.values[name] = self.constant(name, rest, waiting, at)
                except LookupError:
                    again.append((name, kind, rest, at))
            if len(again) == len(left):
                raise Refused("its constants point at each other")
            left = again

    def constant(self, name: str, rest: str, waiting: set[str], at: int | None) -> int:
        """The address of constant data: `at` (where the matched object puts it) when the ROM there is what the C says,
        else a place in the ROM that is."""
        if {_bare(r) for r in _REF.findall(rest)} & (waiting - {name}):
            raise LookupError(name)
        kind, value = beir.take_type(rest)
        items = beir.split_list(self.pin(value))
        image = beir.Image("little")
        beir.emit(self.types, image, kind, items[0])
        if any(isinstance(part, tuple) for part in image.parts):
            raise Refused(f"its constant data ({name}) has a value only a linker knows")
        data = b"".join(bytes(p) for p in image.parts)
        aligned = next((int(m[1]) for i in items[1:] if (m := re.match(r"align (\d+)", i))), 1)
        aligned = min(aligned, 4)
        if at is not None:
            if self.find_data(data, aligned, [at], only=True) is None:
                raise Refused(f"its constant data ({self.own_name(name)}) isn't in the ROM as its C has it")
            return at
        found = self.find_data(data, aligned, self.known_places()["constants"])
        if found is None:
            raise Refused(f"its constant data ({name}) isn't in the ROM as its C has it")
        return found

    # ---- calls ----

    def in_register(self, sret: str) -> bool:
        """Whether agbcc returns this struct, which clang returns through a pointer, in r0 instead (abi.py)."""
        size = self.size(sret)
        if size > 4:
            return False
        known = self.records() if self.records is not None and self.convention in ("thumb", "arm") else {}
        answer = abi.returned_in_register(sret, size, known, self.convention)
        if answer is None:
            raise Refused("it returns or takes back a small struct by value, and how its compiler returns that one "
                          "isn't known here")
        return answer

    def words(self, p: dict) -> tuple[list[str], list[str]]:
        """(instructions, the i32 words) that carry one argument."""
        kind, value = p["type"], p["value"]
        if p["byval"]:
            size = self.size(p["byval"])
            if size % 4:
                raise Refused("it passes a packed struct by value")
            out, words = [], []
            for off in range(0, size, 4):
                at, word = self.tmp(), self.tmp()
                out += [f"  {at} = getelementptr i8, ptr {value}, i32 {off}", f"  {word} = load volatile i32, ptr {at}, align 1"]
                words.append(word)
            return out, words
        if kind == "i32":
            return [], [value]
        word = self.tmp()
        if kind in ("i1", "i8", "i16"):
            return [f"  {word} = {'sext' if p['signed'] else 'zext'} {kind} {value} to i32"], [word]
        if kind == "ptr":
            return [f"  {word} = ptrtoint ptr {value} to i32"], [word]
        if kind == "float":
            return [f"  {word} = bitcast float {value} to i32"], [word]
        if kind in ("i64", "double"):
            out, whole, low, up, high = [], value, self.tmp(), self.tmp(), self.tmp()
            if kind == "double":
                whole = word
                out = [f"  {whole} = bitcast double {value} to i64"]
            out += [f"  {low} = trunc i64 {whole} to i32", f"  {up} = lshr i64 {whole}, 32", f"  {high} = trunc i64 {up} to i32"]
            # agbcc keeps a double's high word first (FLOAT_WORDS_BIG_ENDIAN)
            return out, [high, low] if kind == "double" else [low, high]
        raise Refused(f"it passes a value of a kind the port doesn't carry ({kind})")

    def from_words(self, kind: str, low: str, high: str, into: str) -> list[str]:
        """Instructions that make a value of `kind` in `into` from one or two i32 words."""
        if kind == "i32":
            return [f"  {into} = add i32 {low}, 0"]
        if kind in ("i1", "i8", "i16"):
            return [f"  {into} = trunc i32 {low} to {kind}"]
        if kind == "ptr":
            return [f"  {into} = inttoptr i32 {low} to ptr"]
        if kind == "float":
            return [f"  {into} = bitcast i32 {low} to float"]
        if kind in ("i64", "double"):
            if kind == "double":
                low, high = high, low
            a, b, c, whole = self.tmp(), self.tmp(), self.tmp(), into if kind == "i64" else self.tmp()
            out = [f"  {a} = zext i32 {low} to i64", f"  {b} = zext i32 {high} to i64", f"  {c} = shl i64 {b}, 32",
                   f"  {whole} = or i64 {c}, {a}"]
            return out if kind == "i64" else [*out, f"  {into} = bitcast i64 {whole} to double"]
        raise Refused(f"it takes a value of a kind the port doesn't carry ({kind})")

    def call(self, result: str | None, rest: str) -> list[str]:
        """One call line, lowered."""
        rest = re.sub(r"^(?:fast |nnan |ninf |nsz |arcp |contract |afn |reassoc |fastcc |ccc )*", "", rest)
        rest = re.sub(r"^(?:(?:zeroext|signext|noundef|nonnull|noalias|align \d+|range\([^)]*\)|dereferenceable\(\d+\)) )*", "", rest)
        line = f"  {result + ' = ' if result else ''}call {rest}"
        kind, rest = ("void", rest[5:]) if rest.startswith("void ") else beir.take_type(rest)
        rest, variadic = rest.lstrip(), False
        if rest.startswith("("):  # a variadic callee's type
            inside, rest = _arguments(rest)
            variadic, rest = inside.rstrip().endswith("..."), rest.lstrip()
        if rest.startswith("asm "):
            return [self.pin(line)]
        if m := re.match(rf"({_NAME}|%[\w.]+)", rest):
            target, rest = m[1], rest[m.end():]
        elif m := re.match(r"inttoptr \(i32 (-?\d+) to ptr\)", rest):
            target, rest = m[0], rest[m.end():]
        else:
            raise Refused("it calls something the port couldn't read")
        inside, _ = _arguments(rest.lstrip())
        args = [parameter(a) for a in beir.split_list(inside)]
        name = _bare(target) if target.startswith("@") else ""
        if name.startswith("llvm."):
            return self.intrinsic(name, args, line)
        if name in self.defined:
            return [self.pin(line, self.defined)]
        if name == "abs" and len(args) == 1 and self.address(name) is None:
            # agbcc writes abs() as instructions of its own, so no function of the game has the name: the same here
            if not result:
                return []
            value, less, negative = self.pin(args[0]["value"]), self.tmp(), self.tmp()
            return [f"  {negative} = sub i32 0, {value}", f"  {less} = icmp slt i32 {value}, 0",
                    f"  {result} = select i1 {less}, i32 {negative}, i32 {value}"]
        out, words, buffer = [], [], None
        for p in args:
            p["value"] = self.pin(p["value"])
            if p["sret"] and self.in_register(p["sret"]):
                buffer = (p["value"], self.size(p["sret"]))  # no pointer goes: the struct comes back in r0
                continue
            more, own = self.words(p)
            out += more
            words += own
        if name:
            where = str(self.number(name))
            self.calls.append({"address": self.number(name) & ~1, "callee": name,
                               "passed": [self.kind(p) for p in args if not (buffer and p["sret"])],
                               "result": kind if result and self.uses[result] > 1 else "void", "variadic": variadic})
        elif target.startswith("%"):
            where = self.tmp()
            out.append(f"  {where} = ptrtoint ptr {target} to i32")
        else:
            where = re.search(r"-?\d+", target.split("i32", 1)[1])[0]
        out += [f"  call void @gba_w(i32 {i}, i32 {w})" for i, w in enumerate(words)]
        both = self.tmp()
        out.append(f"  {both} = call i64 @gba_call(i32 {where}, i32 {len(words)})")
        if buffer:
            low = self.tmp()
            out.append(f"  {low} = trunc i64 {both} to i32")
            for off in range(buffer[1]):  # byte by byte: a packed one can be 2 or 3 bytes, anywhere
                shifted, byte, at = self.tmp(), self.tmp(), self.tmp()
                out += [f"  {shifted} = lshr i32 {low}, {8 * off}", f"  {byte} = trunc i32 {shifted} to i8",
                        f"  {at} = getelementptr i8, ptr {buffer[0]}, i32 {off}",
                        f"  store volatile i8 {byte}, ptr {at}, align 1"]
        if result and kind != "void":
            low, up, high = self.tmp(), self.tmp(), self.tmp()
            out += [f"  {low} = trunc i64 {both} to i32", f"  {up} = lshr i64 {both}, 32", f"  {high} = trunc i64 {up} to i32",
                    *self.from_words(kind, low, high, result)]
        return out

    def intrinsic(self, name: str, args: list[dict], line: str) -> list[str]:
        if name.startswith(("llvm.lifetime", "llvm.dbg", "llvm.assume", "llvm.experimental.noalias")):
            return []
        if name.startswith(("llvm.memcpy", "llvm.memmove", "llvm.memset")):
            fill = name.startswith("llvm.memset")
            out, words = [], []
            for p in args[:3]:
                p["value"] = self.pin(p["value"])
                more, own = self.words(p)
                out += more
                words.append(own[0])
            return [*out, f"  call void @gba_{'fill' if fill else 'copy'}(" + ", ".join(f"i32 {w}" for w in words) + ")"]
        if not name.startswith(_KEPT_INTRINSICS):
            raise Refused(f"it needs {name}, which the port doesn't have")
        self.intrinsics.add(name)
        return [self.pin(line)]

    # ---- the module ----

    @staticmethod
    def blocks(lines: list[str]) -> list[tuple[list[str], int]]:
        """A function's basic blocks, each with about how much of its work it is: one for an operation, two for one that
        goes to memory. Moving a local in or out of its slot is nothing: agbcc keeps locals in registers."""
        slots = {m[1] for line in lines if (m := re.match(r"  (%[\w.]+) = alloca ", line))}

        def work(line: str) -> int:
            if not line.startswith("  ") or re.search(r" = (?:alloca|zext|sext|trunc|bitcast|ptrtoint|inttoptr|phi) |@gba_w", line):
                return 0
            if "@gba_call" in line:
                return 3
            if m := re.search(r"(?: = load|^  store) .*ptr (%[\w.]+|inttoptr)", line):
                return 0 if m[1] in slots else 2
            return 1

        blocks = [[]]
        for line in lines:
            if _LABEL.match(line):
                blocks.append([])
            blocks[-1].append(line)
        return [(b, sum(map(work, b))) for b in blocks]

    def timed(self, lines: list[str], once: int, rate: float) -> list[str]:
        """gba_tick at the start of every basic block: `rate` cycles for each unit of its work, and `once` more in the first."""
        out = []
        for block, work in self.blocks(lines):
            at = 0
            while at < len(block) and (not block[at].strip() or _LABEL.match(block[at]) or " = alloca " in block[at]
                                       or " = phi " in block[at]):
                at += 1
            out += [*block[:at], f"  call void @gba_tick(i32 {max(1, round(once + rate * work))})", *block[at:]]
            once = 0
        return out

    def lower(self) -> str:
        """The module, ready to compile: only gba_entry_<address> is seen outside it."""
        if not self.packed and any(re.search(r"\b(?:i64|double)\b", body) for body in self.types.named.values()):
            raise NeedsPacking("it has a struct with an 8-byte field, which agbcc places differently")
        lines = self.text.split("\n")
        if self.name not in self.defined:
            raise Refused("its C doesn't define it under its own name")
        self.globals(lines)
        body, out, inside = [], [], None
        bodies: list[tuple[str, str, list[str]]] = []  # (name, its define line, its lines)
        for at, line in enumerate(lines):
            if m := _DEFINE.match(line):
                inside = m
                self.uses = Counter(re.findall(r"%[\w.]+", "\n".join(lines[at:lines.index("}", at)])))
                own = _bare(m[2])
                if own == self.name:
                    self.signature = {"returns": m[1], "params": [parameter(p) for p in beir.split_list(m[3])]}
                head = re.sub(r"\b(?:dso_local|hidden|internal|weak|linkonce_odr|available_externally|protected)\s+", "", m[1])
                params = m[3]
                attributes = " noinline" if own == self.name else ""
                bodies.append((own, f"define internal {head}{m[2]}({params}){attributes} nounwind \"no-builtins\" {{", []))
                body = bodies[-1][2]
            elif inside is not None and line == "}":
                inside = None
            elif inside is not None:
                body += self.instruction(line)
            elif re.match(r"^%[\w.$\"-]+ = type ", line):
                out.append(line)
        # the original's cost shared over its C; a function inlined into the original is C of the same speed
        once, rate = self.cost[0], self.cost[1] / max(1, sum(work for own, _, body in bodies if own == self.name for _, work in self.blocks(body)))
        for own, define, body in bodies:
            out += [define, *self.timed(body, once if own == self.name else 0, rate), "}"]
        declared = [f"declare {re.search(rf'^declare ([^\n]*@{re.escape(n)}\([^\n]*?\))', self.text, re.M)[1]}"
                    for n in sorted(self.intrinsics)]
        out = [HEAD, *out, HELPERS, self.entry(), *declared,
               *(f'declare {how} "wasm-import-module"="gba" "wasm-import-name"="{n[4:]}"' for n, how in IMPORTS.items())]
        return "\n".join(out) + "\n"

    def instruction(self, line: str) -> list[str]:
        line = re.sub(r"(?:, ![\w.]+ ![\w.]+)+$|, !srcloc !\d+", "", line)
        if m := _CALL.match(line):
            return self.call(m[1], re.sub(r"\s+#\d+$", "", m[2]))
        line = self.pin(line)
        if m := _ARITH.match(line):
            shift = m[2] in ("shl", "lshr", "ashr")
            constant = re.fullmatch(r"-?\d+", m[5]) and (0 <= int(m[5]) < 32 if shift else int(m[5]) not in (0, -1))
            if not constant and not (shift and m[3] == "i64"):
                return [f"  {m[1]} = call {m[3]} @arm.{m[2]}{'' if shift else '.' + m[3]}({m[3]} {m[4]}, {m[3]} {m[5]})"]
        return [_ACCESS.sub(r"\1 volatile ", line)]

    def entry(self) -> str:
        """gba_entry_<address>: the arguments from the registers and the stack, the call, the result into r0 and r1."""
        params, code, passed, slot = self.signature["params"], [], [], 0

        def word() -> str:
            nonlocal slot
            value = self.tmp()
            code.append(f"  {value} = call i32 @gba_arg(i32 {slot})")
            slot += 1
            return value

        variadic = bool(params) and params[-1]["type"] == "..."
        pointer = in_r0 = None
        for p in params:
            if p["type"] == "...":
                # the function walks these by itself: hand it the next words the caller may have passed
                passed += [f"i32 {word()}" for _ in range(16)]
                continue
            into = self.tmp()
            if p["sret"] and self.in_register(p["sret"]):
                size = self.size(p["sret"])
                code.insert(0, f"  {into} = alloca [4 x i8], align 4")
                code.append(f"  store volatile i32 0, ptr {into}, align 4")
                in_r0 = into
                passed.append(f"ptr sret({p['sret']}) align 4 {into}")
                continue
            if p["byval"]:
                size = self.size(p["byval"])
                if size % 4:
                    raise Refused("it takes a packed struct by value")
                code.insert(0, f"  {into} = alloca [{size} x i8], align 4")
                for off in range(0, size, 4):
                    value, at = word(), self.tmp()
                    code += [f"  {at} = getelementptr i8, ptr {into}, i32 {off}", f"  store volatile i32 {value}, ptr {at}, align 4"]
                passed.append(f"ptr byval({p['byval']}) align 4 {into}")
                continue
            low = word()
            high = word() if p["type"] in ("i64", "double") else "0"
            code += self.from_words(p["type"], low, high, into)
            if p["sret"]:
                pointer = into
                passed.append(f"ptr sret({p['sret']}) align 4 {into}")
            else:
                passed.append(f"{p['type']}{' signext' if p['signed'] else ' zeroext' if p['type'] in ('i1', 'i8', 'i16') else ''} {into}")
        returns = self.signature["returns"]
        kind = "void" if re.search(r"\bvoid\s*$", returns) else re.search(r"(\S+)\s*$", returns)[1]
        signed = "signext" in returns
        callee = f"{kind} " + (f"({', '.join(p['type'] for p in params)}) " if variadic else "") + f"@{self.name}({', '.join(passed)})"
        if kind == "void":
            code.append(f"  call {callee}")
            if pointer:
                code += self.returned("ptr", pointer, signed)
            elif in_r0:
                value = self.tmp()
                code += [f"  {value} = load volatile i32, ptr {in_r0}, align 4", *self.returned("i32", value, False)]
        else:
            value = self.tmp()
            code += [f"  {value} = call {callee}", *self.returned(kind, value, signed)]
        return "\n".join([f"define void @gba_entry_{self.entry_name or format(self.vram, '08x')}() nounwind \"no-builtins\" {{", *code, "  ret void", "}"])

    def returned(self, kind: str, value: str, signed: bool) -> list[str]:
        more, words = self.words({"type": kind, "value": value, "byval": None, "sret": None, "signed": signed})
        low, high = self.tmp(), self.tmp()
        out = [*more, f"  {low} = zext i32 {words[0]} to i64"]
        if len(words) == 1:
            return [*out, f"  call void @gba_ret(i64 {low})"]
        up, both = self.tmp(), self.tmp()
        return [*out, f"  {high} = zext i32 {words[1]} to i64", f"  {up} = shl i64 {high}, 32", f"  {both} = or i64 {up}, {low}",
                f"  call void @gba_ret(i64 {both})"]
