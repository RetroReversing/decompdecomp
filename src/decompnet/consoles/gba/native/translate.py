"""A game's hand-written assembly as C for the native port (consoles/gba/native).

No compiler made these functions, so matching never gives them C: a sprite engine, a mixer or a memory pool in ARM or Thumb code
would stop the port for ever. `Translator` reads such a function's instructions from the user's own ROM when the port is built and
writes what each one does as C. It is only for functions the project has set aside as assembly: one that is merely not matched yet
stays a stop, so the port still shows how far the game's C goes. The result is made from the ROM, so it is never shared.

What a translated function keeps of the console is what hand-written code relies on and C can't say:

- **All sixteen registers and the flags** pass between translated functions (`struct port_regs`), so a routine that returns two
  values, or takes one in r7, works. C is called, and calls, through a wrapper that fills r0-r3 and the stack (`raw__X`, `game__X`).
- **Code that isn't a function**: a branch into the middle of another one, a part that several share, a fall into the next. The
  instructions are followed from the entry wherever they go; what two functions share, each has.
- **Jumps through a register**: a return is known by a value (RETURN) that no address has; an address inside the code goes to its label,
  any other is a function, which is called. One that is jumped to rather than called (`r[15]` is 1) keeps the link register it is given and
  may return for the one that jumped, whose frame it shares. An address no function starts at is a place in a caller's code: each
  function on the way returns with it in `r[15]`, up to the one that has it.
"""
from __future__ import annotations

import bisect

ROM = 0x08000000
RETURN = 0xFFFFFFF1  # what the link register holds on entry: it is odd, as a Thumb return address is
ROOM = 512  # words of stack for one call from C into assembly, whatever it calls in assembly
LIMIT = 12000  # instructions one function may lead to
CONDITIONS = ("z", "!z", "c", "!c", "n", "!n", "v", "!v", "c && !z", "!c || z", "n == v", "n != v", "!z && n == v", "z || n != v", "1")

PRELUDE = """#include "runtime.h"
#include <string.h>
#define OWN(a) ((a) - port_low < port_size)
#define AT(a) ((void *)(uintptr_t)(port_base + ((a) - port_low)))
static inline u32 ld1(u32 a) { return OWN(a) ? *(uint8_t *)AT(a) : (u32)port_load(a, 1); }
static inline u32 ld2(u32 a) { uint16_t v; if (!OWN(a)) return (u32)port_load(a, 2); memcpy(&v, AT(a & ~1u), 2); return v; }
static inline u32 lds1(u32 a) { return (u32)(int32_t)(int8_t)ld1(a); }
static inline u32 lds2(u32 a) { return a & 1 ? lds1(a) : (u32)(int32_t)(int16_t)ld2(a); }
static inline u32 ld4(u32 a) { u32 v; if (!OWN(a)) return (u32)port_load(a, 4); memcpy(&v, AT(a & ~3u), 4); a = (a & 3) * 8; return a ? v >> a | v << (32 - a) : v; }
static inline void st1(u32 a, u32 v) { if (OWN(a)) *(uint8_t *)AT(a) = (uint8_t)v; else port_store(a, v & 0xFF, 1); }
static inline void st2(u32 a, u32 v) { uint16_t h = (uint16_t)v; if (OWN(a)) memcpy(AT(a & ~1u), &h, 2); else port_store(a & ~1u, h, 2); }
static inline void st4(u32 a, u32 v) { if (OWN(a)) memcpy(AT(a & ~3u), &v, 4); else port_store(a & ~3u, v, 4); }
/* a shift by an amount in a register, with the carry it leaves */
static inline u32 lsl(u32 x, u32 n, u32 *c) { n &= 255; if (!n) return x; *c = n < 33 ? x >> (32 - n) & 1 : 0; return n < 32 ? x << n : 0; }
static inline u32 lsr(u32 x, u32 n, u32 *c) { n &= 255; if (!n) return x; *c = n < 33 ? x >> (n - 1) & 1 : 0; return n < 32 ? x >> n : 0; }
static inline u32 asr(u32 x, u32 n, u32 *c) { n &= 255; if (!n) return x; if (n > 31) { *c = x >> 31; return x >> 31 ? ~0u : 0; } *c = x >> (n - 1) & 1; return (u32)((int32_t)x >> n); }
static inline u32 ror(u32 x, u32 n, u32 *c) { n &= 255; if (!n) return x; n &= 31; if (n) x = x >> n | x << (32 - n); *c = x >> 31; return x; }
static inline u32 add(u32 a, u32 b, u32 in, u32 *n, u32 *z, u32 *c, u32 *v) {
    u64 whole = (u64)a + b + in; u32 r = (u32)whole;
    *n = r >> 31; *z = !r; *c = (u32)(whole >> 32); *v = (~(a ^ b) & (a ^ r)) >> 31; return r;
}
#define TICK(cycles) do { if ((port_left -= (cycles)) < 0) port_run(); } while (0)
#define NZ(x) (n = (x) >> 31, z = !(x))
#define IN (r0 = g->r[0], r1 = g->r[1], r2 = g->r[2], r3 = g->r[3], r4 = g->r[4], r5 = g->r[5], r6 = g->r[6], r7 = g->r[7], r8 = g->r[8], \\
            r9 = g->r[9], r10 = g->r[10], r11 = g->r[11], r12 = g->r[12], r13 = g->r[13], r14 = g->r[14], n = g->n, z = g->z, c = g->c, v = g->v)
#define OUT (g->r[0] = r0, g->r[1] = r1, g->r[2] = r2, g->r[3] = r3, g->r[4] = r4, g->r[5] = r5, g->r[6] = r6, g->r[7] = r7, g->r[8] = r8, \\
             g->r[9] = r9, g->r[10] = r10, g->r[11] = r11, g->r[12] = r12, g->r[13] = r13, g->r[14] = r14, g->n = n, g->z = z, g->c = c, g->v = v)
"""


class Untranslated(ValueError):
    """Why a function's instructions can't be written as C."""


def _cases(spots: set[tuple[int, bool]]) -> str:
    """The `case`s of a jump to what a register holds. A word that only looked like a place can have an address read both
    as ARM and as Thumb, and C takes one `case` an address: bit 0 of where it goes then says which."""
    modes: dict[int, list[bool]] = {}
    for address, thumb in sorted(spots):
        modes.setdefault(address, []).append(thumb)
    return "".join(f" case 0x{a:08X}u: " + (f"if (t & 1u) goto Lt{a:08X}; goto La{a:08X};" if len(m) > 1
                                           else f"goto L{'t' if m[0] else 'a'}{a:08X};") for a, m in modes.items())


def _signed(value: int, bits: int) -> int:
    return value - (1 << bits) if value >> (bits - 1) & 1 else value


class Translator:
    """`functions`: the project's, {name, vram, size, thumb, code}. `image`: the ROM. `wanted`: the names to translate. `source()` is
    the C of all that worked; `refused` says why any other didn't."""

    def __init__(self, functions: list[dict], image: bytes, wanted: set[str]):
        self.image = image
        self.at = {f["vram"]: f for f in functions}
        self.starts, self.wanted = sorted(self.at), wanted
        self.refused: dict[str, str] = {}
        self.bodies: dict[str, str] = {}
        self.uses: dict[str, set[str]] = {}  # name -> the functions it goes to by name
        self.extra: list[tuple[int, bool]] = []  # code called that no function of the project starts at
        for f in sorted((self.at[v] for v in self.at if self.at[v]["name"] in wanted), key=lambda f: f["vram"]):
            try:
                self.bodies[f["name"]] = self.function(f["name"], f["vram"], f["thumb"], f["size"])
            except Untranslated as why:
                self.refused[f["name"]] = str(why)
        done: set[int] = set()
        while self.extra:
            address, thumb = self.extra.pop()
            if address in done:
                continue
            done.add(address)
            name = self.part(address)
            try:
                self.bodies[name] = self.function(name, address, thumb, 0)
            except Untranslated as why:
                self.uses[name] = set()
                self.bodies[name] = f'void raw__{name}(struct port_regs *g) {{ (void)g; port_missing("{name}", __builtin_return_address(0)); }} /* {why} */'

    @staticmethod
    def part(address: int) -> str:
        return f"part_{address:08X}"

    @property
    def translated(self) -> set[str]:
        """The project's functions there is C for now."""
        return {n for n in self.bodies if not n.startswith("part_")}

    def source(self) -> str:
        names = sorted({*self.bodies, *(n for used in self.uses.values() for n in used)})
        return "\n".join([PRELUDE, *(f"void raw__{n}(struct port_regs *g);" for n in names), *self.bodies.values(),
                          *(self.wrapper(n) for n in sorted(self.translated)), ""])

    @staticmethod
    def wrapper(name: str) -> str:
        """What C calls: four registers, and four more words on the stack for a function that takes them."""
        return (f"u64 game__{name}(u64 a, u64 b, u64 c, u64 d, u64 e, u64 f, u64 h, u64 i) {{\n"
                f"    struct port_regs g = {{{{(u32)a, (u32)b, (u32)c, (u32)d}}}}; u32 room[{ROOM + 4}] = {{0}};\n"
                f"    room[{ROOM}] = (u32)e, room[{ROOM + 1}] = (u32)f, room[{ROOM + 2}] = (u32)h, room[{ROOM + 3}] = (u32)i;\n"
                f"    g.r[13] = (u32)(uintptr_t)&room[{ROOM}];\n    raw__{name}(&g);\n    if (g.r[15]) port_lost(g.r[15], \"{name}\");\n    return g.r[0] | (u64)g.r[1] << 32;\n}}")

    # ---- reading ----

    def word(self, address: int, size: int) -> int:
        at = address - ROM
        if not 0 <= at <= len(self.image) - size:
            raise Untranslated(f"it goes to {address:08X}, outside the cartridge")
        return int.from_bytes(self.image[at:at + size], "little")

    def function(self, name: str, entry: int, thumb: bool, size: int) -> str:
        """`raw__name`: the instructions from `entry` on, wherever they lead."""
        self.name, self.entry, self.size = name, entry, size
        self.labels, self.todo = {(entry, thumb)}, [(entry, thumb, True)]
        self.lines: dict[tuple[int, bool], tuple] = {}  # (address, thumb) -> (cycles, C, whether what follows it is next, its bytes)
        self.held: set[int] = set()  # places in this function whose addresses the code works out
        self.links = False  # whether it puts an address of its own in the link register: a jump then comes back to what follows it
        self.sure, self.swept = True, False
        self.dynamic: set[tuple[int, bool]] = set()  # labels a register may hold
        self.uses[name] = set()
        while self.todo:
            at, mode, self.sure = self.todo.pop()
            try:
                self.follow(at, mode)
            except Untranslated:
                if self.sure:
                    raise
                # a word that only looked like a place in the code: nothing should go there
                self.lines[self.here, mode] = 0, f'OUT; port_missing("{name}", __builtin_return_address(0)); return;', False, 2
        return self.write(name, thumb)

    def follow(self, at: int, thumb: bool) -> None:
        step = 2 if thumb else 4
        while (at, thumb) not in self.lines:
            if len(self.lines) > LIMIT:
                raise Untranslated("its instructions lead on and on")
            if at != self.entry and (f := self.at.get(at)) and f["thumb"] == thumb:  # it runs into the next function
                self.lines[at, thumb] = 0, self.leave(f), False, step
                return
            self.here, self.thumb = at, thumb
            op = self.word(at, step)
            try:
                cost, text, on, *longer = (self.thumb_op if thumb else self.arm_op)(op)
            except Untranslated as why:
                raise Untranslated(f"{why} (at {at:08X})") from None
            took = longer[0] if longer else step
            self.lines[at, thumb] = cost, text, on, took
            if not on:
                return
            at += took

    def label(self, address: int, thumb: bool, dynamic: bool = False) -> str:
        """The C label for code at `address`, which is then read too."""
        spot = address & ~(1 if thumb else 3), thumb
        if spot not in self.labels:
            self.labels.add(spot)
            self.todo.append((*spot, self.sure and not dynamic))
        if dynamic:
            self.dynamic.add(spot)
        return f"L{'t' if thumb else 'a'}{spot[0]:08X}"

    def goto(self, address: int, thumb: bool) -> str:
        f = self.at.get(address)
        if f and address != self.entry and f["thumb"] == thumb:
            return self.leave(f)
        return f"goto {self.label(address, thumb)};"

    def leave(self, f: dict) -> str:
        """Go to another function for good: C then returns to where the link register says, assembly has returned for this one."""
        self.uses[self.name].add(f["name"])
        return f"{{ u32 back = r14; OUT; g->r[15] = 1; raw__{f['name']}(g); IN; if (g->r[15] != 1) goto gone; g->r[15] = 0; t = back; goto jump; }}"

    def call(self, address: int, thumb: bool, back: int) -> str:
        """A `bl`. One to a `bx rN` stub is a call through that register."""
        f = self.at.get(address)
        if thumb and self.word(address, 2) & 0xFF87 == 0x4700 and (register := self.word(address, 2) >> 3 & 15) != 14:
            self.label(back, thumb, True)
            return f"r14 = 0x{back | 1:08X}u; t = r{register}; goto jump;"
        if f is None or f["thumb"] != thumb:
            f = None
            self.extra.append((address, thumb))
        name = f["name"] if f else self.part(address)
        self.uses[self.name].add(name)
        return f"r14 = 0x{back | int(thumb):08X}u; OUT; raw__{name}(g); IN; if (g->r[15]) goto gone;"

    # ---- writing ----

    def write(self, name: str, thumb: bool) -> str:
        starts = {spot for spot in self.labels if spot in self.lines}
        order = sorted(self.lines, key=lambda x: (x[1], x[0]))
        # what falls to an instruction that isn't written right after it goes there by name
        after = {}
        for i, spot in enumerate(order):
            cost, text, on, took = self.lines[spot]
            following = spot[0] + took, spot[1]
            after[spot] = following if on and (i + 1 == len(order) or order[i + 1] != following) else None
            if after[spot]:
                starts.add(following)
        out = [f"void raw__{name}(struct port_regs *g) {{", "    u32 r0, r1, r2, r3, r4, r5, r6, r7, r8, r9, r10, r11, r12, r13, r14, n, z, c, v, t;",
               "    IN;", f"    if (g->r[15]) g->r[15] = 0; else r14 = 0x{RETURN:08X}u;", f"    goto L{'t' if thumb else 'a'}{self.entry:08X};"]
        block, cost = [], 0

        def flush():
            nonlocal block, cost
            if block:
                head = [block.pop(0)] if block[0].endswith(":") else []
                out.extend([*head, *([f"    TICK({cost});"] if cost else []), *block])
            block, cost = [], 0

        for spot in order:
            took, text, _, _ = self.lines[spot]
            if spot in starts:
                flush()
                block.append(f"L{'t' if spot[1] else 'a'}{spot[0]:08X}:")
            cost += took
            block.append("    " + (text or ";"))
            if to := after[spot]:
                block.append(f"    goto L{'t' if to[1] else 'a'}{to[0]:08X};")
            if "goto" in text or "raw__" in text or "port_swi" in text:
                flush()
        flush()
        cases = _cases({spot for spot in self.dynamic if spot in self.lines})
        out += ["gone:", "    if (!(t = g->r[15])) return;", "    g->r[15] = 0;", "jump:", f"    if ((t | 1) == 0x{RETURN:08X}u) {{ OUT; return; }}", f"    switch (t & ~1u) {{{cases} default: break; }}",
                "    { u32 back = r14; OUT; if (!port_jump(t, g)) { g->r[15] = t; return; } IN; if (g->r[15] != 1) goto gone; g->r[15] = 0; t = back; goto jump; }", "}"]
        return "\n".join(out)

    # ---- Thumb ----

    def thumb_op(self, op: int):
        """(cycles, C, whether the next instruction follows, how many bytes when it isn't two)."""
        pc = self.here + 4
        d, s, o = op & 7, op >> 3 & 7, op >> 6 & 7
        top = op >> 11
        if top < 3:  # shift by a number
            return 2, self.shifted(f"r{s}", top, op >> 6 & 31, f"r{d}"), True
        if top == 3:
            other = f"{o}u" if op >> 10 & 1 else f"r{o}"
            return 2, self.sum(f"r{d}", f"r{s}", other, op >> 9 & 1), True
        if top < 8:
            r, k = op >> 8 & 7, op & 255
            return 2, (f"r{r} = {k}u; NZ(r{r});" if top == 4 else self.sum("t", f"r{r}", f"{k}u", True) if top == 5
                       else self.sum(f"r{r}", f"r{r}", f"{k}u", top == 7)), True
        if top == 8 and not op >> 10 & 1:
            return 2, self.alu(op >> 6 & 15, f"r{d}", f"r{s}"), True
        if top == 8:
            return self.high(op, pc)
        if top == 9:
            return 4, f"r{op >> 8 & 7} = {self.literal((pc & ~3) + (op & 255) * 4)};", True
        if 10 <= top < 12:
            where = f"r{s} + r{o}"
            return 4, [f"st4({where}, r{d});", f"st2({where}, r{d});", f"st1({where}, r{d});", f"r{d} = lds1({where});",
                       f"r{d} = ld4({where});", f"r{d} = ld2({where});", f"r{d} = ld1({where});", f"r{d} = lds2({where});"][op >> 9 & 7], True
        if 12 <= top < 18:
            size = 4 if top < 14 else 1 if top < 16 else 2
            where = f"r{s} + {(op >> 6 & 31) * size}u"
            return 4, f"r{d} = ld{size}({where});" if top & 1 else f"st{size}({where}, r{d});", True
        if top < 20:
            where, r = f"r13 + {(op & 255) * 4}u", f"r{op >> 8 & 7}"
            return 4, f"{r} = ld4({where});" if top & 1 else f"st4({where}, {r});", True
        if top == 20:
            return 2, f"r{op >> 8 & 7} = 0x{(pc & ~3) + (op & 255) * 4:08X}u;", True
        if top == 21:
            return 2, f"r{op >> 8 & 7} = r13 + {(op & 255) * 4}u;", True
        if op >> 8 == 0xB0:
            return 2, f"r13 {'-' if op & 0x80 else '+'}= {(op & 127) * 4}u;", True
        if op >> 9 in (0b1011010, 0b1011110):
            pop, regs = op >> 11 & 1, [i for i in range(8) if op >> i & 1]
            if op >> 8 & 1:
                regs.append(15 if pop else 14)
            if pop:
                return 3 + len(regs), self.multiple(13, regs, True, True, False, True), 15 not in regs
            return 3 + len(regs), self.multiple(13, regs, False, False, True, True), True
        if top in (24, 25):
            b, regs = op >> 8 & 7, [i for i in range(8) if op >> i & 1]
            return 3 + len(regs), self.multiple(b, regs, top == 25, True, False, True), True
        if op >> 8 == 0xDF:
            return 4, f"{{ u64 q[4] = {{r0, r1, r2, r3}}; port_swi({op & 255}, q); r0 = (u32)q[0], r1 = (u32)q[1], r3 = (u32)q[3]; }}", True
        if op >> 12 == 13 and op >> 8 & 15 != 14:
            return 2, f"if ({CONDITIONS[op >> 8 & 15]}) {self.goto(pc + _signed(op & 255, 8) * 2, True)}", True
        if top == 28:
            return 4, self.goto(pc + _signed(op & 0x7FF, 11) * 2, True), False
        if top == 30 and self.word(self.here + 2, 2) >> 11 == 31:
            low = self.word(self.here + 2, 2) & 0x7FF
            text = self.call(pc + (_signed(op & 0x7FF, 11) << 12) + low * 2, True, self.here + 4)
            return 6, text, "goto jump" not in text, 4
        raise Untranslated(f"an instruction no GBA has, {op:04X}")

    def high(self, op: int, pc: int):
        kind, d, s = op >> 8 & 3, (op & 7) | (op >> 4 & 8), op >> 3 & 15
        value = f"0x{pc:08X}u" if s == 15 else f"r{s}"
        if kind == 3:
            if s == 15:
                return 4, self.goto(pc & ~3, False), False
            self.computed(s, None)
            if self.links and s != 14:
                self.label(self.here + 2, True, True)
            return 4, f"t = {value}; goto jump;", False
        if kind == 1:
            return 2, self.sum("t", f"r{d}" if d != 15 else f"0x{pc:08X}u", value, True), True
        if d == 15:  # (a Thumb write to the program counter stays in Thumb whatever bit 0 holds: a switch's table has it clear)
            if kind == 0:
                self.anywhere()
                return 4, f"t = (0x{pc:08X}u + {value}) | 1u; goto jump;", False
            self.computed(s, True)
            return 4, f"t = {value} | 1u; goto jump;", False
        if d == 14 and s == 15 and kind == 2:  # the return address of a jump made by hand
            self.label(pc, True, True)
            return 2, f"r14 = 0x{pc:08X}u;", True
        if d == 14 and kind == 2:
            self.links = True
        return 2, f"r{d} = {value};" if kind == 2 else f"r{d} += {value};", True

    # ---- ARM ----

    def arm_op(self, op: int):
        condition = op >> 28
        if condition == 15:
            raise Untranslated(f"an instruction no GBA has, {op:08X}")
        cost, text, on = self.arm_plain(op)
        if condition == 14:
            return cost, text, on
        return cost, f"if ({CONDITIONS[condition]}) {{ {text} }}", True

    def arm_plain(self, op: int):
        pc = self.here + 8
        n, d, s, m = op >> 16 & 15, op >> 12 & 15, op >> 8 & 15, op & 15
        r = lambda i: f"0x{pc:08X}u" if i == 15 else f"r{i}"  # noqa: E731
        if op & 0x0FFFFFF0 == 0x012FFF10:
            self.computed(m, None)
            if m == 15:
                return 4, self.goto(pc, False), False
            return 4, f"t = r{m}; goto jump;", False
        if op & 0x0E000000 == 0x0A000000:
            to = pc + _signed(op & 0xFFFFFF, 24) * 4
            if op >> 24 & 1:
                return 6, self.call(to, False, self.here + 4), True
            return 4, self.goto(to, False), False
        if op & 0x0F000000 == 0x0F000000:
            return 4, f"{{ u64 q[4] = {{r0, r1, r2, r3}}; port_swi({op >> 16 & 255}, q); r0 = (u32)q[0], r1 = (u32)q[1], r3 = (u32)q[3]; }}", True
        if op & 0x0FC000F0 == 0x00000090:  # mul, mla: the destination is where rn is elsewhere
            text = f"r{n} = r{m} * r{s}" + (f" + r{d}" if op >> 21 & 1 else "") + ";"
            return 6, text + (f" NZ(r{n});" if op >> 20 & 1 else ""), True
        if op & 0x0F8000F0 == 0x00800090:
            kind = "(u64)((int64_t)(int32_t)r%d * (int32_t)r%d)" if op >> 22 & 1 else "(u64)r%d * r%d"
            text = f"{{ u64 w = {kind % (m, s)}" + (f" + (r{d} | (u64)r{n} << 32)" if op >> 21 & 1 else "") + f"; r{d} = (u32)w; r{n} = (u32)(w >> 32);"
            return 7, text + (" n = (u32)(w >> 63); z = !w; }" if op >> 20 & 1 else " }"), True
        if op & 0x0FB00FF0 == 0x01000090:
            size = 1 if op >> 22 & 1 else 4
            return 8, f"{{ u32 w = ld{size}(r{n}); st{size}(r{n}, r{m}); r{d} = w; }}", True
        if op & 0x0E000090 == 0x00000090 and op & 0x60:
            return self.arm_half(op, pc, r)
        if op & 0x0FBF0FFF == 0x010F0000:
            return 4, f"r{d} = 0x1Fu | n << 31 | z << 30 | c << 29 | v << 28;", True
        if op & 0x0DB0F000 == 0x0120F000:  # the flags; the mode and the interrupt switch are the port's own
            value = f"0x{self.turned(op):X}u" if op >> 25 & 1 else f"r{m}"
            if op >> 22 & 1 or not op >> 19 & 1:
                return 4, "", True
            return 4, f"t = {value}; n = t >> 31; z = t >> 30 & 1; c = t >> 29 & 1; v = t >> 28 & 1;", True
        if op & 0x0C000000 == 0:
            return self.arm_data(op, pc, r)
        if op & 0x0C000000 == 0x04000000:
            if op >> 25 & 1:
                offset = f"({self.shift_value(r(m), op >> 5 & 3, op >> 7 & 31)})"
            else:
                offset = f"{op & 0xFFF}u"
            if n == 15 and not op >> 25 & 1:
                if not op >> 20 & 1 or d == 15 or op >> 22 & 1:
                    raise Untranslated("it reads its own code in a way that isn't followed")
                return 6, f"r{d} = {self.literal(pc + (op & 0xFFF) * (1 if op >> 23 & 1 else -1))};", True
            size = 1 if op >> 22 & 1 else 4
            return self.arm_access(op, n, d, offset, f"ld{size}", f"st{size}", r)
        if op & 0x0E000000 == 0x08000000:
            regs = [i for i in range(16) if op >> i & 1]
            if op >> 22 & 1 or not regs:
                raise Untranslated("it moves another mode's registers")
            load = bool(op >> 20 & 1)
            return 5 + len(regs), self.multiple(n, regs, load, bool(op >> 23 & 1), bool(op >> 24 & 1), bool(op >> 21 & 1), pc), not (load and 15 in regs)
        raise Untranslated(f"an instruction no GBA has, {op:08X}")

    def arm_half(self, op: int, pc: int, r):
        n, d, kind = op >> 16 & 15, op >> 12 & 15, op >> 5 & 3
        offset = f"{(op >> 4 & 0xF0) | (op & 15)}u" if op >> 22 & 1 else r(op & 15)
        load = op >> 20 & 1
        if not load and kind != 1:
            raise Untranslated(f"an instruction no GBA has, {op:08X}")
        return self.arm_access(op, n, d, offset, ["", "ld2", "lds1", "lds2"][kind], "st2", r)

    def arm_access(self, op: int, n: int, d: int, offset: str, load: str, store: str, r):
        """One load or store, its address before or after the offset, the base kept or moved."""
        moved, before, back = f"{r(n)} {'+' if op >> 23 & 1 else '-'} {offset}", op >> 24 & 1, op >> 21 & 1
        if op >> 20 & 1:
            text = f"u32 a = {moved if before else r(n)};" + (f" r{n} = {'a' if before else moved};" if (back or not before) and n != 15 else "")
            if d == 15:
                self.anywhere()
                return 6, f"{{ {text} t = {load}(a); goto jump; }}", False
            return 6, f"{{ {text} r{d} = {load}(a); }}", True
        value = f"0x{self.here + 12:08X}u" if d == 15 else f"r{d}"
        text = f"u32 a = {moved if before else r(n)}; {store}(a, {value});"
        return 6, f"{{ {text}" + (f" r{n} = {'a' if before else moved};" if (back or not before) and n != 15 else "") + " }", True

    @staticmethod
    def turned(op: int) -> int:
        by, value = (op >> 8 & 15) * 2, op & 255
        return (value >> by | value << (32 - by)) & 0xFFFFFFFF if by else value

    def arm_data(self, op: int, pc: int, r):
        kind, flags, n, d, m = op >> 21 & 15, op >> 20 & 1, op >> 16 & 15, op >> 12 & 15, op & 15
        if 8 <= kind < 12 and not flags:
            raise Untranslated(f"an instruction no GBA has, {op:08X}")
        logical, setup = kind in (0, 1, 8, 9, 12, 13, 14, 15), ""
        known = None  # the second operand, when it is a number
        if op >> 25 & 1:
            known = self.turned(op)
            other = f"0x{known:X}u"
            if flags and logical and op >> 8 & 15:
                setup = f"c = {known >> 31}u;"
        elif op >> 4 & 1:
            if 15 in (n, m) and kind not in (13, 15):
                r = lambda i, r=r: f"0x{pc + 4:08X}u" if i == 15 else r(i)  # noqa: E731
            name = ("lsl", "lsr", "asr", "ror")[op >> 5 & 3]
            setup, other = f"u32 k = c, o = {name}({r(m)}, r{op >> 8 & 15}, &k);" + (" c = k;" if flags and logical else ""), "o"
        else:
            by, sort = op >> 7 & 31, op >> 5 & 3
            if flags and logical and (by or sort):
                setup, other = f"u32 x = {r(m)}, o = {self.shift_value('x', sort, by)}; c = {self.shift_carry('x', sort, by)};", "o"
            else:
                other = self.shift_value(r(m), sort, by)
        a, into = r(n), "t" if 8 <= kind < 12 or d == 15 else f"r{d}"
        if n == 15 and known is not None and kind in (2, 4) and d != 15:  # adr
            value = (pc + known if kind == 4 else pc - known) & 0xFFFFFFFF
            self.place(value)
            if d == 14:
                self.label(value, bool(value & 1), True)
            return 4, f"r{d} = 0x{value:08X}u;", True
        if d == 14 and kind == 13 and m == 15 and other == f"0x{pc:08X}u":  # the return address of a jump made by hand
            self.label(pc, False, True)
        if flags and d == 15 and not 8 <= kind < 12:
            if n != 14 and m != 14:
                raise Untranslated("it leaves another mode")
            flags = 0  # `movs pc, lr`, `subs pc, lr, #4`: the handler's own return
        if logical:
            value = {0: f"{a} & ({other})", 1: f"{a} ^ ({other})", 8: f"{a} & ({other})", 9: f"{a} ^ ({other})", 12: f"{a} | ({other})",
                     13: f"{other}", 14: f"{a} & ~({other})", 15: f"~({other})"}[kind]
            text = f"{into} = {value};" + (f" NZ({into});" if flags else "")
        else:
            x, y = (other, a) if kind in (3, 7) else (a, other)
            minus = kind in (2, 3, 6, 7, 10)
            carry = "c" if kind in (5, 6, 7) else "1u" if minus else "0u"
            y = f"~({y})" if minus else f"({y})"
            text = f"{into} = add({x}, {y}, {carry}, &n, &z, &c, &v);" if flags else f"{into} = {x} + {y} + {carry};"
        text = f"{{ {setup} {text}" + (" goto jump;" if into == "t" and d == 15 and not 8 <= kind < 12 else "") + " }"
        if d == 15 and not 8 <= kind < 12:
            if m != 14 or kind != 13:
                self.anywhere()
            return 4, text, False
        return 4, text, True

    # ---- shared ----

    @staticmethod
    def shift_value(x: str, sort: int, by: int) -> str:
        """An ARM operand shifted by a number (0 means 32, or with the carry, for all but a left shift)."""
        if sort == 0:
            return f"({x} << {by})" if by else x
        if sort == 1:
            return f"({x} >> {by})" if by else "0u"
        if sort == 2:
            return f"(u32)((int32_t){x} >> {by or 31})"
        return f"({x} >> {by} | {x} << {32 - by})" if by else f"({x} >> 1 | c << 31)"

    @staticmethod
    def shift_carry(x: str, sort: int, by: int) -> str:
        if sort == 0:
            return f"{x} >> {32 - by} & 1"
        return f"{x} >> {(by or 32) - 1 if sort != 3 or by else 0} & 1"

    def shifted(self, x: str, sort: int, by: int, into: str) -> str:
        if not (sort or by):
            return f"{into} = {x}; NZ({into});"
        return f"t = {x}; c = {self.shift_carry('t', sort, by)}; {into} = {self.shift_value('t', sort, by)}; NZ({into});"

    @staticmethod
    def sum(into: str, a: str, b: str, minus) -> str:
        return f"{into} = add({a}, {'~' if minus else ''}{b}, {int(bool(minus))}u, &n, &z, &c, &v);"

    def alu(self, kind: int, d: str, s: str) -> str:
        if kind in (2, 3, 4, 7):
            return f"{d} = {({2: 'lsl', 3: 'lsr', 4: 'asr', 7: 'ror'})[kind]}({d}, {s}, &c); NZ({d});"
        if kind in (5, 6, 9, 10, 11):
            a, b, carry, into = {5: (d, s, "c", d), 6: (d, f"~{s}", "c", d), 9: ("0u", f"~{s}", "1u", d), 10: (d, f"~{s}", "1u", "t"),
                                 11: (d, s, "0u", "t")}[kind]
            return f"{into} = add({a}, {b}, {carry}, &n, &z, &c, &v);"
        text = {0: f"{d} &= {s}", 1: f"{d} ^= {s}", 8: f"t = {d} & {s}", 12: f"{d} |= {s}", 13: f"{d} *= {s}", 14: f"{d} &= ~{s}", 15: f"{d} = ~{s}"}[kind]
        return f"{text}; NZ({'t' if kind == 8 else d});"

    def multiple(self, base: int, regs: list[int], load: bool, up: bool, before: bool, back: bool, pc: int = 0) -> str:
        """push, pop, ldm and stm: the lowest register at the lowest address whichever way it goes."""
        size = 4 * len(regs)
        first = (4 if before else 0) if up else (-size if before else 4 - size)
        end = f"r{base} {'+' if up else '-'} {size}u"
        out = [f"u32 a = r{base} + {first & 0xFFFFFFFF}u, e = {end};"]
        if load:
            if back:
                out.append(f"r{base} = e;")
            out += [f"{'t' if i == 15 else f'r{i}'} = ld4(a + {4 * k}u);" for k, i in enumerate(regs) if i != base]
            if base in regs:  # last, or the rest would be read through it
                out.append(f"r{base} = ld4(a + {4 * regs.index(base)}u);")
            if 15 in regs:
                out.append("goto jump;")
        else:
            # the base in the list is stored as it was when it is the first, as it will be otherwise
            value = lambda i: f"0x{pc + 4:08X}u" if i == 15 else "e" if i == base and back and i != regs[0] else f"r{i}"  # noqa: E731
            out += [f"st4(a + {4 * k}u, {value(i)});" for k, i in enumerate(regs)]
            if back:
                out.append(f"r{base} = e;")
        return "{ " + " ".join(out) + " (void)e; }" if not (load and 15 in regs) else "{ " + " ".join(out) + " }"

    def literal(self, address: int) -> str:
        value = self.word(address, 4)
        self.place(value)
        return f"0x{value:08X}u"

    def place(self, value: int) -> None:
        """An address the code works out: one inside this function may be jumped to."""
        if self.entry < value & ~1 < self.entry + self.size:
            self.held.add(value)
            if value & 1 and self.thumb:
                self.label(value, True, True)
        elif (n := bisect.bisect_right(self.starts, value & ~1)) and self.starts[n - 1] < value & ~1:
            f = self.at[self.starts[n - 1]]  # or inside another function in assembly
            if f["name"] in self.wanted and value & ~1 < f["vram"] + f["size"] and (value & 1 if f["thumb"] else not value & 3):
                self.label(value, f["thumb"], True)

    def computed(self, register: int, thumb: bool | None) -> None:
        """A jump to what a register holds: a return, a function, or a place in this one. `thumb`: the mode it stays in (None: bit 0 says)."""
        if register != 14:
            self.inside(thumb)

    def inside(self, thumb: bool | None) -> None:
        """The places in this function whose addresses are in its own bytes (a table, its literals) or worked out so far."""
        end = self.entry + self.size
        words = {self.word(at, 4) for at in range(self.entry + -self.entry % 4, end - 3, 4)}
        for value in words | self.held:
            mode = bool(value & 1) if thumb is None else thumb
            if self.entry < value & ~1 < end and (mode or not value & 3) and value & ~1 not in self.at:
                self.label(value, mode, True)

    def anywhere(self) -> None:
        """A jump worked out from the program counter or a table: what follows may be distances, a row of branches or equal pieces."""
        self.inside(self.thumb)
        if self.swept:
            return
        self.swept = True
        step, end = 2 if self.thumb else 4, self.entry + self.size
        base = self.here + 8
        for at in range(base - 4, end, 4) if not self.thumb else ():  # a table of how far each place is from here
            away = self.word(at, 4)
            if away & 3 or not at < base + away < end:
                break
            self.label(base + away, False, True)
        for at in range(self.here + step, end, step):
            if not self.thumb and self.word(at, 4) >> 28 != 14:
                break
            self.label(at, self.thumb, True)
