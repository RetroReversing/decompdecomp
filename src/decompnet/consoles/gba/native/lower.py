"""One GBA function's LLVM IR made to run as this computer's own code and to reach the console's memory (consoles/gba/native).

Clang reads the C for a 32-bit target (wasm32, as the matched build does: matched/pipeline.py), so every struct, `sizeof` and offset is
the console's. The code that comes out is this computer's, with its 64-bit registers and pointers. What lies between is put
right here, in the compiler's own form of it rather than in the text:

- **A pointer in memory** is four bytes, as on the console, whoever reads it: C with another idea of the struct, raw offsets, assembly,
  a DMA register or a block the game's own allocator handed out. It is the low half of the address, and whole again when it is
  loaded: all the game's own data and its stack are inside one 4 GB block (the game's window), so the low half says which byte it is
  (`port.widen`). In a register, or a local that is only ever a pointer, it stays whole.
- **Addresses below 4 GB** are the console's memory (0x04000000 is a display register), which no 64-bit Mac program can
  map. Every read and write whose address isn't known to be the function's own goes through `port.load`/`port.store`:
  one comparison when the address is the program's own, a call into runtime.c when it is the console's.
- **A function's address** is its address on the console, bit 0 set for Thumb, as C that copies code to RAM, compares or stores
  it expects; calling through a pointer looks the function up (`port.code`).
- **Data** is at its console address. What only the C has (a string, a table with no address in the project) is in this program.
- **Calls** give the callee what its own C declares: a missing argument is 0, a wider or narrower one is converted, as the
  ARM's registers made them agree. Translated assembly (translate.py) takes its registers' words.
- **Time**: each basic block says how many cycles the original spends in it; the hardware moves on, and interrupts are
  taken, there. So a loop that waits for one ends.
- Shifts by 32 or more and divisions by zero give what the ARM's do (matched/lower.py's helpers).
"""
from __future__ import annotations

import re

from ....port.wasm import beir
from ..matched import lower as shared
from ..matched.lower import (
    _ARITH,
    _CALL,
    _DEFINE,
    _GLOBAL,
    _KEPT_INTRINSICS,
    _LABEL,
    _REF,
    Refused,
    _arguments,
    _bare,
    parameter,
)

SCALARS = {"i8": 1, "i16": 2, "i32": 4, "i64": 8, "float": 4, "double": 8, "ptr": 4}
_NUMBER = {"float": "i32", "double": "i64"}
_LOAD = re.compile(r"^  (%[\w.]+) = load (?:volatile )?(.*)$")
_STORE = re.compile(r"^  store (?:volatile )?(.*)$")
_TO_POINTER = re.compile(r"^  (%[\w.]+) = inttoptr (i\d+) (%[\w.]+) to ptr$")
_ELEMENT = re.compile(r"^  (%[\w.]+) = getelementptr .*?, ptr (%[\w.]+)(?:,|$)")


def _helpers() -> str:
    """The accessors every module carries, small enough to be put in line."""
    out = [shared.HELPERS, "@port_base = external global i64\n@port_low = external global i32\n@port_size = external global i32\n"
           "@port_left = external global i32\ndeclare i64 @port_load(i32, i32)\ndeclare void @port_store(i32, i64, i32)\n"
           "declare ptr @port_code(i32)\ndeclare void @port_run()\n"
           "declare void @port_copy(i64, i64, i64)\ndeclare void @port_fill(i64, i32, i64)\n", """
define internal ptr @port.widen(i64 %whole) alwaysinline {
  %v = trunc i64 %whole to i32
  %low = load i32, ptr @port_low
  %size = load i32, ptr @port_size
  %base = load i64, ptr @port_base
  %off = sub i32 %v, %low
  %own = icmp ult i32 %off, %size
  %z = zext i32 %off to i64
  %native = add i64 %base, %z
  %console = zext i32 %v to i64
  %r = select i1 %own, i64 %native, i64 %console
  %p = inttoptr i64 %r to ptr
  ret ptr %p
}
define internal ptr @port.code(ptr %p) alwaysinline {
  %a = ptrtoint ptr %p to i64
  %v = trunc i64 %a to i32
  %f = call ptr @port_code(i32 %v)
  ret ptr %f
}
define internal void @port.tick(i32 %n) alwaysinline {
  %left = load i32, ptr @port_left
  %now = sub i32 %left, %n
  store i32 %now, ptr @port_left
  %due = icmp slt i32 %now, 0
  br i1 %due, label %run, label %go, !prof !{!"branch_weights", i32 1, i32 64}
run:
  call void @port_run()
  br label %go
go:
  ret void
}
"""]
    test = ("  %a = ptrtoint ptr %p to i64\n  %h = lshr i64 %a, 32\n  %own = icmp ne i64 %h, 0\n"
            "  br i1 %own, label %fast, label %slow\n")
    for kind in ("i8", "i16", "i32", "i64"):
        size = SCALARS[kind]
        cut = "  %w = add i64 %v, 0\n" if kind == "i64" else f"  %w = trunc i64 %v to {kind}\n"
        grow = "  %w = add i64 %v, 0\n" if kind == "i64" else f"  %w = zext {kind} %v to i64\n"
        out.append(f"define internal {kind} @port.load.{kind}(ptr %p) alwaysinline {{\n{test}fast:\n  %f = load {kind}, ptr %p, align 1\n"
                   f"  ret {kind} %f\nslow:\n  %s = trunc i64 %a to i32\n  %v = call i64 @port_load(i32 %s, i32 {size})\n{cut}  ret {kind} %w\n}}\n"
                   f"define internal void @port.store.{kind}(ptr %p, {kind} %v) alwaysinline {{\n{test}fast:\n"
                   f"  store {kind} %v, ptr %p, align 1\n  ret void\nslow:\n  %s = trunc i64 %a to i32\n{grow}"
                   f"  call void @port_store(i32 %s, i64 %w, i32 {size})\n  ret void\n}}\n")
    out.append("define internal ptr @port.load.ptr(ptr %p) alwaysinline {\n  %v = call i32 @port.load.i32(ptr %p)\n"
               "  %w = zext i32 %v to i64\n  %r = call ptr @port.widen(i64 %w)\n  ret ptr %r\n}\n"
               "define internal void @port.store.ptr(ptr %p, ptr %v) alwaysinline {\n  %n = ptrtoint ptr %v to i32\n"
               "  call void @port.store.i32(ptr %p, i32 %n)\n  ret void\n}\n")
    return "".join(out)


def in_memory(kind: str) -> str:
    """A type as it lies in memory: a pointer is four bytes."""
    return re.sub(r"\bptr\b", "i32", kind)


def _strip(line: str) -> str:
    line = re.sub(r"(?:, ![\w.]+ ![\w.]+)+$|, !srcloc !\d+", "", line)
    return re.sub(r"\s+#\d+$", "", line)


def _extension(text: str) -> str:
    """How a small value fills its register: the computer's calling rules leave that to the caller."""
    m = re.search(r"\b(zeroext|signext)\b", text)
    return m[1] + " " if m else ""


def signature_of(m) -> dict:
    """{"params": [types], "extends": [each one's extension], "returns", "returned" (the same with its extension)}."""
    params, head = beir.split_list(m[3]), m[1]
    returns = "void" if re.search(r"\bvoid\s*$", head) else re.sub(
        r"\b(?:dso_local|hidden|internal|weak|protected|zeroext|signext|noundef|nonnull|range\([^)]*\)|align \d+)\s+", "", head).strip()
    return {"params": [parameter(p)["type"] for p in params], "extends": [_extension(p) for p in params], "returns": returns,
            "returned": _extension(head) + returns}


class Module:
    """One source file's IR: `facts` says what it has and needs, `lower` writes it with everything placed.

    `own`: the functions this file is there for (a matched function's own name; every one of a file the user wrote for the
    port). Any other function it defines is its private copy."""

    def __init__(self, text: str, own: set[str] | None):
        self.text = text
        self.types = beir.Types(text)
        self.lines = text.split("\n")
        self.defined = {_bare(m[2]): m for line in self.lines if (m := _DEFINE.match(line))}
        self.own = set(self.defined) - {n for n, m in self.defined.items() if "internal " in m[1]} if own is None else own & set(self.defined)
        self.declared = {_bare(m[1]) for m in re.finditer(rf"^declare [^@\n]*({shared._NAME})\(", text, re.M)}
        self.functions = set(self.defined) | self.declared
        self.fresh = 0

    # ---- what it has and needs ----

    def globals(self):
        """(name, words, global|constant, type, initial value or None, the line's rest) of each datum."""
        for line in self.lines:
            if (m := _GLOBAL.match(line)) and not m[1].startswith("@llvm."):
                words = m[2].split()
                kind, rest = beir.take_type(m[4])
                value = None if "external" in words else beir.split_list(rest)[0]
                yield _bare(m[1]), words, m[3], kind.strip(), value

    def sites(self) -> list[list]:
        """[[callee, how many arguments it is passed]] of every call by name."""
        found = set()
        for line in self.lines:
            if (m := shared._CALL.match(line)) and (called := re.search(rf"({shared._NAME})\(", m[2])):
                inside, _ = shared._arguments(m[2][called.end() - 1:])
                if not (name := _bare(called[1])).startswith("llvm."):
                    found.add((name, len(beir.split_list(inside))))
        return sorted(map(list, found))

    def facts(self) -> dict:
        """What the placement and the link need to know, as plain values."""
        data = {}
        for name, words, sort, kind, value in self.globals():
            inside = bool({"private", "internal"} & set(words))
            if inside and ("private" in words or "." in name):
                continue  # its own string or static local
            many = kind.startswith("[") and beir.split_array(kind)[0] == 0
            zero = value is not None and (value == "zeroinitializer" or value in ("0", "null", "0.000000e+00"))
            data[name] = {"size": self.types.layout(beir.split_array(kind)[1] if many else kind)[0], "open": many,
                          "how": "needs" if value is None else "static" if inside else "tentative" if zero and sort == "global" else "defines"}
        used = set()
        for line in self.lines:
            if line.startswith(("  ", "@")):
                used |= {_bare(r) for r in _REF.findall(line[1:] if line.startswith("@") else line)}
        signatures = {name: signature_of(self.defined[name]) for name in self.own}
        return {"data": {n: d for n, d in data.items() if d["how"] != "needs" or n in used}, "defines": sorted(self.own),
                "signatures": signatures, "sites": self.sites(),
                "calls": sorted(n for n in used if n in self.functions and n not in self.defined and not n.startswith("llvm."))}

    # ---- lowering ----

    def tmp(self) -> str:
        self.fresh += 1
        return f"%port.{self.fresh}"

    def lower(self, place, cost: dict[str, tuple[int, float]], section: str, heads: list[str]) -> str:
        """The module, ready to compile. `place` is the pipeline's Placement: function(name) -> what stands for its address, link(name) ->
        (what a call names, its signature or None), data(name) -> what stands for a datum. `cost`: {function: (cycles once, cycles for each unit of work, or
        for the whole body when negative)}. `section`: where this computer's linker puts the game's own data; `heads`: the lines that say
        which computer it is."""
        self.place, out, body, bodies, inside = place, [], None, [], None
        self.addresses: list[tuple[str, int, str]] = []  # (datum, offset, what's there) of each address only a running program knows
        out += [in_memory(x) for x in self.lines if re.match(r'^%[\w.$"-]+ = type ', x)]
        for line in self.lines:
            if m := _GLOBAL.match(line):
                if made := self.datum(line, m, section):
                    out.append(made)
        self.intrinsics, self.called = set(), {}
        for line in self.lines:
            if m := _DEFINE.match(line):
                inside = m
                self.locals, self.params = set(), set(re.findall(r"ptr (?:[\w ()]+ )?(%[\w.]+)(?=,|$)", m[3]))
                body = []
            elif inside is not None and line == "}":
                bodies.append(self.function(inside, body, cost))
                inside = None
            elif inside is not None:
                body.append(_strip(line))
        kept = [f"declare {re.search(rf'^declare ([^\n]*@{re.escape(n)}\([^\n]*?\))', self.text, re.M)[1]}" for n in sorted(self.intrinsics)]
        here = {self.place.link(n)[0] for n in self.own} | {f"@own.{n}" for n in self.defined}
        needs = [f"declare void {n}()" for n in sorted(self.called) if n not in here]
        named = {n for x in (*out, *(b for b in bodies)) for n in re.findall(r"@game__[\w.$]+", x)}
        have = {m[1] for x in out if (m := re.match(r"(@game__[\w.$]+) = ", x))} | here | set(self.called)
        needs += [f"{n} = external global i8" for n in sorted(named - have)]
        return "\n".join([*heads, *out, *bodies, *kept, *needs, *self.setup(section), _helpers()]) + "\n"

    def datum(self, line: str, m, section: str) -> str | None:
        name, words = _bare(m[1]), m[2].split()
        if "external" in words:
            return None
        kind, rest = beir.take_type(m[4])
        if "private" in words or ("internal" in words and "." in name):
            target, linkage = f"@own.{name}", "internal"
        else:
            target, linkage = self.place.data(name), "weak"
            if not re.fullmatch(r"@game__[\w.$]+", target) or not self.place.defines(name):
                return None  # it's in the console's memory, or the data file has it
        image = beir.Image("little")
        beir.emit(self.types, image, kind, self.pin(beir.split_list(rest)[0]))
        data = bytearray()
        for part in image.parts:
            if isinstance(part, tuple):
                self.addresses.append((target, len(data), part[1]))
                part = bytes(4)
            data += part
        size, align = self.types.layout(kind)
        shown = "".join(f"\\{x:02X}" for x in data)
        # a constant is written once too, when it holds an address, so none is in memory the program can't write
        return f'{target} = {linkage} global [{size} x i8] c"{shown}", section "{section}", align {max(align, 4)}'

    def setup(self, section: str) -> list[str]:
        """What fills in the addresses in this file's own data, before the game starts: macOS decides where the program is."""
        if not self.addresses:
            return []
        out = ["@llvm.global_ctors = appending global [1 x { i32, ptr, ptr }] [{ i32, ptr, ptr } { i32 65535, ptr @own..setup, ptr null }]",
               "define internal void @own..setup() {"]
        for n, (target, offset, value) in enumerate(self.addresses):
            number = re.fullmatch(r"ptrtoint \(ptr (.*) to i32\)", value)
            pointer = self.typed(number[1] if number else value)
            if not pointer.startswith(("@", "getelementptr", "inttoptr")):
                raise Refused(f"its data holds an address the port can't work out ({value[:60]})")
            out += [f"  %a{n} = ptrtoint ptr {pointer} to i32", f"  store i32 %a{n}, ptr getelementptr (i8, ptr {target}, i64 {offset}), align 1"]
        return [*out, "  ret void", "}"]

    def pin(self, line: str) -> str:
        """The line with each name standing for what the placement says it does."""
        def swap(m):
            name = _bare(m[1])
            if name.startswith(("llvm.", "port", "arm.", "own.", "game__")):
                return m[0]
            if line.endswith("blockaddress(", 0, m.start()):  # where a label is, in this same function
                return self.place.link(name)[0] if name in self.own else f"@own.{name}"
            if name in self.functions:
                return self.place.function(name) if name not in self.defined or name in self.own else self.place.private(name)
            if name in self.inner():
                return f"@own.{name}"
            return self.place.data(name)
        return _REF.sub(swap, line)

    def inner(self) -> set[str]:
        """The strings and static locals this file keeps to itself."""
        if not hasattr(self, "_inner"):
            self._inner = {n for n, words, *_ in self.globals() if "private" in words or ("internal" in words and "." in n)}
        return self._inner

    def function(self, m, body: list[str], cost) -> str:
        name = _bare(m[2])
        self.slots, self.plain = [], self.pointers(body)
        for line in body:
            if a := re.match(r"  (%[\w.]+) = alloca ", line):
                self.locals.add(a[1])
            elif (e := _ELEMENT.match(line)) and e[2] in self.locals:
                self.locals.add(e[1])
        head = re.sub(r"\b(?:dso_local|hidden|internal|weak|linkonce_odr|available_externally|protected)\s+", "", m[1])
        own = name in self.own
        target = self.place.link(name)[0] if own else f"@own.{name}"
        once, rate = cost.get(name, (4, 2.0))
        blocks = shared.Function.blocks(body)
        if rate < 0:
            rate = -rate / max(1, sum(work for _, work in blocks))
        out = []
        for block, work in blocks:
            at = 0
            while at < len(block) and (not block[at].strip() or _LABEL.match(block[at]) or " = alloca " in block[at] or " = phi " in block[at]):
                at += 1
            lowered = [y for x in block[at:] for y in self.instruction(x)]
            out += [*(self.typed(self.pin(x)) for x in block[:at]), f"  call void @port.tick(i32 {max(1, round(once + rate * work))})", *lowered]
            once = 0
        first = f"define {'' if own else 'internal '}{head}{target}({m[3]}) nounwind uwtable \"no-builtins\" \"frame-pointer\"=\"non-leaf\" {{"
        return "\n".join([first, *self.slots, *out, "}"])

    @staticmethod
    def pointers(body: list[str]) -> set[str]:
        """The locals that hold one pointer and are only loaded and stored by name: nothing else can see how big it is."""
        found = {m[1] for line in body if (m := re.match(r"  (%[\w.]+) = alloca ptr,", line))}
        for line in body:
            if m := re.match(r"  (?:%[\w.]+ = load (?:volatile )?ptr|store (?:volatile )?ptr ([^,]+)), ptr (%[\w.]+), align", line):
                found -= {m[1]}
            elif " = alloca " not in line:
                found -= set(re.findall(r"%[\w.]+", line))
        return found

    def typed(self, line: str) -> str:
        """The line with the types of what is in memory as they are there: what an alloca makes and a getelementptr steps over."""
        if m := re.match(r"  (%[\w.]+) = alloca (.*)$", line):
            return line if m[1] in self.plain else f"  {m[1]} = alloca {in_memory(m[2])}"
        out, last = [], 0
        for m in re.finditer(r"getelementptr (?:inbounds |nuw |nusw )*\(?", line):
            kind, rest = beir.take_type(line[m.end():])
            out += [line[last:m.end()], in_memory(kind)]
            last = len(line) - len(rest)
        return "".join(out) + line[last:]

    def ours(self, pointer: str) -> bool:
        """Whether a pointer is known to be this program's own memory."""
        return pointer in self.locals or re.match(r"@(?:game__|own\.)", pointer) is not None \
            or re.match(r"getelementptr [^@]*@(?:game__|own\.)[^@]*$", pointer) is not None

    def access(self, kind: str, rest: str) -> tuple[str, str]:
        """(the pointer, the alignment) that follow a load's type or a store's value."""
        parts = beir.split_list(rest.lstrip(", "))
        return parts[0][4:].strip(), next((p for p in parts[1:] if p.startswith("align")), "align 1")

    def instruction(self, line: str) -> list[str]:
        if m := _CALL.match(line):
            return self.call(m[1], m[2])
        if m := _TO_POINTER.match(line):
            wide, out = m[3], []
            if m[2] != "i64":
                wide = self.tmp()
                out = [f"  {wide} = zext {m[2]} {m[3]} to i64"]
            return [*out, f"  {m[1]} = call ptr @port.widen(i64 {wide})"]
        line = self.typed(self.pin(line))
        if m := _LOAD.match(line):
            kind, rest = beir.take_type(m[2])
            kind = kind.strip()
            pointer, align = self.access(kind, rest)
            if pointer in self.plain or (kind != "ptr" and (pointer in self.locals or self.ours(pointer))):
                return [line]
            if kind in _NUMBER:
                raw = self.tmp()
                return [f"  {raw} = call {_NUMBER[kind]} @port.load.{_NUMBER[kind]}(ptr {pointer})", f"  {m[1]} = bitcast {_NUMBER[kind]} {raw} to {kind}"]
            if kind in SCALARS:
                return [f"  {m[1]} = call {kind} @port.load.{kind}(ptr {pointer})"]
            if "ptr" in kind:
                raise Refused("it reads a struct with a pointer in it in one piece")
            slot = self.slot(kind)
            return [*self.copy(slot, pointer, self.types.layout(kind)[0]), f"  {m[1]} = load {kind}, ptr {slot}, align 1"]
        if m := _STORE.match(line):
            kind, rest = beir.take_type(m[1])
            kind = kind.strip()
            parts = beir.split_list(rest)
            value, (pointer, align) = parts[0].strip(), self.access(kind, ", ".join(parts[1:]))
            if kind == "ptr":
                if pointer not in self.plain:
                    return [f"  call void @port.store.ptr(ptr {pointer}, ptr {value})"]
                if value in self.params:  # a caller may have passed only its low half
                    raw, whole = self.tmp(), self.tmp()
                    return [f"  {raw} = ptrtoint ptr {value} to i64", f"  {whole} = call ptr @port.widen(i64 {raw})",
                            f"  store ptr {whole}, ptr {pointer}, {align}"]
                return [line]
            if self.ours(pointer):
                return [line]
            if "ptr" in kind:
                raise Refused("it writes a struct with a pointer in it in one piece")
            if kind in _NUMBER:
                raw = self.tmp()
                return [f"  {raw} = bitcast {kind} {value} to {_NUMBER[kind]}", f"  call void @port.store.{_NUMBER[kind]}(ptr {pointer}, {_NUMBER[kind]} {raw})"]
            if kind in SCALARS:
                return [f"  call void @port.store.{kind}(ptr {pointer}, {kind} {value})"]
            slot = self.slot(kind)
            return [f"  store {kind} {value}, ptr {slot}, align 1", *self.copy(pointer, slot, self.types.layout(kind)[0])]
        if m := _ARITH.match(line):
            shift = m[2] in ("shl", "lshr", "ashr")
            constant = re.fullmatch(r"-?\d+", m[5]) and (0 <= int(m[5]) < 32 if shift else int(m[5]) not in (0, -1))
            if not constant and not (shift and m[3] == "i64"):
                return [f"  {m[1]} = call {m[3]} @arm.{m[2]}{'' if shift else '.' + m[3]}({m[3]} {m[4]}, {m[3]} {m[5]})"]
        return [line]

    def slot(self, kind: str) -> str:
        """Room for a value of an unusual kind, made once at the function's start."""
        name = self.tmp()
        self.slots.append(f"  {name} = alloca {kind}, align 16")
        self.locals.add(name)
        return name

    def number(self, pointer: str) -> tuple[list[str], str]:
        name = self.tmp()
        return [f"  {name} = ptrtoint ptr {pointer} to i64"], name

    def copy(self, to: str, source: str, size) -> list[str]:
        a, to = self.number(to)
        b, source = self.number(source)
        return [*a, *b, f"  call void @port_copy(i64 {to}, i64 {source}, i64 {size})"]

    # ---- calls ----

    def call(self, result: str | None, rest: str) -> list[str]:
        rest = re.sub(r"^(?:fast |nnan |ninf |nsz |arcp |contract |afn |reassoc |fastcc |ccc )*", "", rest)
        attributes = re.match(r"^(?:(?:zeroext|signext|noundef|nonnull|noalias|align \d+|range\([^)]*\)|dereferenceable\(\d+\)) )*", rest)[0]
        rest = rest[len(attributes):]
        kind, rest = ("void", rest[5:]) if rest.startswith("void ") else beir.take_type(rest)
        kind, rest, variadic = kind.strip(), rest.lstrip(), ""
        if rest.startswith("("):
            inside, rest = _arguments(rest)
            variadic, rest = f"({inside}) ", rest.lstrip()
        into = f"{result} = " if result else ""
        if rest.startswith("asm "):
            return [f"  {into}call {kind} {self.pin(rest)}"]
        if m := re.match(rf"({shared._NAME}|%[\w.]+)", rest):
            target, rest = m[1], rest[m.end():]
        elif m := re.match(r"inttoptr \(i\d+ (-?\d+) to ptr\)", rest):
            target, rest = m[0], rest[m.end():]
        elif rest.startswith("null("):  # through a variable nothing ever sets: the game would crash there, and the port stops
            target, rest = "null", rest[4:]
        else:
            raise Refused("it calls something the port couldn't read")
        inside, _ = _arguments(rest.lstrip())
        args = beir.split_list(inside)
        name = _bare(target) if target.startswith("@") else ""
        if name.startswith("llvm."):
            return self.intrinsic(name, [parameter(a) for a in args], f"  {into}call {kind} {variadic}{target}({inside})")
        args = [self.typed(self.pin(a)) for a in args]
        if name in self.defined and name not in self.own:
            return [f"  {into}call {attributes}{kind} {variadic}@own.{name}({', '.join(args)})"]
        if not name:
            code = self.tmp()
            out = [f"  {code} = call ptr @port.code(ptr {target})"]
            # what an argument's other half holds matters when the callee takes a pointer there
            more, args = zip(*(self.wide(a) if not variadic and len(args) <= 6 else ([], a) for a in args)) if args else ((), ())
            out += [x for m in more for x in m]
            if kind == "ptr" and result:  # what is there may give only its low half back
                whole, bits = self.tmp(), self.tmp()
                return [*out, f"  {whole} = call {attributes}ptr {variadic}{code}({', '.join(args)})", f"  {bits} = ptrtoint ptr {whole} to i64",
                        f"  {result} = call ptr @port.widen(i64 {bits})"]
            return [*out, f"  {into}call {attributes}{kind} {variadic}{code}({', '.join(args)})"]
        target, signature = self.place.link(name)
        self.called[target] = True
        if self.place.in_words(name):
            out, args = self.flat(args)
            return [*out, *self.agree(result, kind, target, args, signature)]
        if signature is None or "..." in signature["params"] or variadic:
            return [f"  {into}call {attributes}{kind} {variadic}{target}({', '.join(args)})"]
        return self.agree(result, kind, target, args, signature)

    def flat(self, args: list[str]) -> tuple[list[str], list[str]]:
        """The arguments as translated assembly finds them: a word each, two for a value of eight bytes, a struct's own words."""
        out, words = [], []
        for text in args:
            p = parameter(text)
            size = self.types.layout(p["byval"])[0] if p["byval"] else 8 if p["type"] in ("i64", "double") else 0
            if not size:
                words.append(text)
                continue
            value = p["value"]
            if not p["byval"]:
                value = self.slot("i64")
                out.append(f"  store {p['type']} {p['value']}, ptr {value}, align 8")
            for at in range(0, size, 4):
                place, word = self.tmp(), self.tmp()
                out += [f"  {place} = getelementptr i8, ptr {value}, i64 {at}", f"  {word} = call i32 @port.load.i32(ptr {place})"]
                words.append(f"i32 {word}")
        if len(words) > 8:
            raise Refused("it passes an assembly function more than the port carries")
        return out, words

    def wide(self, text: str) -> tuple[list[str], str]:
        p = parameter(text)
        if p["type"] not in ("i8", "i16", "i32") or p["byval"] or p["sret"]:
            return [], text
        name = self.tmp()
        return [f"  {name} = {'sext' if p['signed'] else 'zext'} {p['type']} {p['value']} to i64"], f"i64 {name}"

    def agree(self, result, kind, target, args, signature) -> list[str]:
        """A call with the arguments and the result converted to what the callee's own C declares."""
        given, out, passed = [parameter(a) for a in args], [], []
        for n, wanted in enumerate(signature["params"]):
            if n >= len(given):
                passed.append(f"{wanted} {'null' if wanted == 'ptr' else 'zeroinitializer' if wanted not in SCALARS or wanted in _NUMBER else '0'}")
                continue
            have, whole = given[n]["type"], given[n]["byval"] or given[n]["sret"]
            if have == wanted or whole:
                passed.append(args[n])
                continue
            more, value = self.convert(have, wanted, given[n]["value"], given[n]["signed"])
            out += more
            passed.append(f"{wanted} {signature['extends'][n]}{value}")
        returned, full = signature["returns"], signature["returned"]
        if not result or kind == "void":
            return [*out, f"  {f'{self.tmp()} = ' if returned != 'void' else ''}call {full} {target}({', '.join(passed)})"]
        if returned == kind:
            return [*out, f"  {result} = call {full} {target}({', '.join(passed)})"]
        if returned == "void":
            zero = "null" if kind == "ptr" else "zeroinitializer"
            return [*out, f"  call void {target}({', '.join(passed)})", f"  {result} = select i1 true, {kind} {zero}, {kind} {zero}"]
        value = self.tmp()
        more, _ = self.convert(returned, kind, value, full.startswith("signext"), result)
        return [*out, f"  {value} = call {full} {target}({', '.join(passed)})", *more]

    def convert(self, have: str, wanted: str, value: str, signed: bool, into: str | None = None) -> tuple[list[str], str]:
        """A value of one kind as the register it travels in gives it to code that expects another."""
        whole = {"i1", "i8", "i16", "i32", "i64", "ptr", "float", "double"}
        if have not in whole or wanted not in whole:
            raise Refused("it passes or returns a struct where the function it calls has another kind of value")
        into, bits, out = into or self.tmp(), self.tmp(), []
        if have == "ptr":
            out.append(f"  {bits} = ptrtoint ptr {value} to i64")
        elif have in _NUMBER:
            raw = self.tmp()
            out += [f"  {raw} = bitcast {have} {value} to {_NUMBER[have]}", f"  {bits} = {'add' if have == 'double' else 'zext'} {_NUMBER[have]} {raw}" + (", 0" if have == "double" else " to i64")]
        elif have == "i64":
            out.append(f"  {bits} = add i64 {value}, 0")
        else:
            out.append(f"  {bits} = {'sext' if signed else 'zext'} {have} {value} to i64")
        if wanted == "ptr":
            out.append(f"  {into} = call ptr @port.widen(i64 {bits})")
        elif wanted == "i64":
            out.append(f"  {into} = add i64 {bits}, 0")
        elif wanted == "double":
            out.append(f"  {into} = bitcast i64 {bits} to double")
        elif wanted == "float":
            low = self.tmp()
            out += [f"  {low} = trunc i64 {bits} to i32", f"  {into} = bitcast i32 {low} to float"]
        else:
            out.append(f"  {into} = trunc i64 {bits} to {wanted}")
        return out, into

    def intrinsic(self, name: str, args: list[dict], line: str) -> list[str]:
        if name.startswith(("llvm.lifetime", "llvm.dbg", "llvm.assume", "llvm.experimental.noalias")):
            return []
        for p in args:
            p["value"] = self.typed(self.pin(p["value"]))
        if name.startswith(("llvm.memcpy", "llvm.memmove")):
            more, size = self.length(args[2])
            return [*more, *self.copy(args[0]["value"], args[1]["value"], size)]
        if name.startswith("llvm.memset"):
            more, to = self.number(args[0]["value"])
            byte = self.tmp()
            longer, size = self.length(args[2])
            return [*more, *longer, f"  {byte} = zext i8 {args[1]['value']} to i32", f"  call void @port_fill(i64 {to}, i32 {byte}, i64 {size})"]
        if name.startswith("llvm.va_") or not name.startswith(_KEPT_INTRINSICS):
            self.refuse(name)
        self.intrinsics.add(name)
        return [self.pin(line)]

    def length(self, p: dict) -> tuple[list[str], str]:
        if p["type"] == "i64" or p["value"].isdigit():
            return [], p["value"]
        whole = self.tmp()
        return [f"  {whole} = zext {p['type']} {p['value']} to i64"], whole

    def refuse(self, name: str):
        raise Refused(f"it needs {name}, which the port doesn't have")
