"""Hand-written assembly as C for the GBA's native port (consoles/gba/native/translate.py): random ARM and Thumb code gives the same
registers, flags and memory as it does on the reference emulator, and the shapes hand-written code has (returns through any register, tables of
places to jump to, shared tails, routines that aren't functions) are followed. Built with the pinned Zig; CI, which has none, skips those."""
import random
import subprocess
import sys

import pytest

from decompnet import toolchains
from decompnet.consoles.gba import emulator
from decompnet.consoles.gba.native import translate
from decompnet.consoles.gba.native.translate import ROM, Translator
from decompnet.port.wasm import build as wasm_build

needs_zig = pytest.mark.skipif(toolchains.installed("zig") is None, reason="needs the pinned Zig")
RAM = 0x02000000
# functions that take a small number from 0x80000000, where V is set and the pinned mGBA's isn't: its C lets the subtraction overflow,
# which a compiler may take never to happen
OVERFLOWS = {"f2", "f136", "f190"}
ROOM = 0x400  # bytes of it for each function's loads and stores
FAKE = """
#include "runtime.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static uint8_t ram[0x40000];
u64 port_base; u32 port_low = 0xF0000000u, port_size; int32_t port_left = 1 << 30;
u64 port_load(u32 a, u32 size) { u32 v = 0, o = a & 0x3FFFF & ~(size - 1); memcpy(&v, a >> 24 == 8 ? rom + o : ram + o, size); a = (a & (size - 1)) * 8; return size == 4 && a ? v >> a | v << (32 - a) : v; }
void port_store(u32 a, u64 v, u32 size) { memcpy(ram + (a & 0x3FFFF & ~(size - 1)), &v, size); }
void port_run(void) {}
void port_swi(int n, u64 *r) { r[0] = n; }
void port_lost(u32 to, const char *name) { printf("jump %08x\\n", to); exit(2); }
void port_missing(const char *name, void *from) { printf("missing %s\\n", name); exit(2); }
"""


def compiled(tmp_path, translator, main):
    source = tmp_path / "t.c"
    source.write_text(f"static const unsigned char rom[] = {{{','.join(map(str, translator.image))}}};\n" + translator.source() + FAKE + main)
    program = tmp_path / ("t.exe" if sys.platform == "win32" else "t")
    done = subprocess.run([*map(str, wasm_build.host_compiler(toolchains.binary("zig"))), "-O1", "-fwrapv", "-fno-sanitize=all", "-Wno-everything", "-I",
                           str(translate.__file__).rsplit("translate.py", 1)[0], str(source), "-o", str(program)], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-3000:]
    return subprocess.run([str(program)], capture_output=True, text=True, timeout=60)


def words(*values, size=4):
    return b"".join(v.to_bytes(size, "little") for v in values)


def functions(*codes):
    """The image and the functions of some (name, thumb, code), each at the next sixteen bytes."""
    image, out = bytearray(), []
    for name, thumb, code in codes:
        image += bytes(-len(image) % 16)
        out.append({"name": name, "vram": ROM + len(image), "size": len(code), "thumb": thumb, "code": code, "status": "asm"})
        image += code
    return bytes(image) + bytes(64), out


def random_thumb(r):
    low = lambda: r.randrange(8)  # noqa: E731
    kind = r.randrange(9)
    if kind == 0:
        return r.randrange(3) << 11 | r.randrange(32) << 6 | low() << 3 | low() % 7
    if kind == 1:
        return 0x1800 | r.randrange(4) << 9 | r.randrange(8) << 6 | low() << 3 | low() % 7
    if kind == 2:
        return 0x2000 | r.randrange(4) << 11 | low() % 7 << 8 | r.randrange(256)
    if kind in (3, 4, 5):
        return 0x4000 | r.randrange(16) << 6 | low() << 3 | low() % 7
    if kind == 6:  # add, cmp, mov with r8-r12
        return 0x4400 | r.randrange(3) << 8 | 0xC0 | low() % 5 << 3 | low() % 5
    return r.choice((0x6000, 0x6800, 0x7000, 0x7800, 0x8000, 0x8800)) | r.randrange(32) << 6 | 7 << 3 | low() % 7


def random_arm(r):
    register, condition = lambda: r.randrange(13), r.choice((14, 14, 14, r.randrange(14)))  # noqa: E731
    kind = r.randrange(8)
    if kind < 5:
        op = r.randrange(16)
        flags = 1 if 8 <= op < 12 else r.randrange(2)
        head = condition << 28 | op << 21 | flags << 20 | register() << 16 | register() % 11 << 12
        shape = r.randrange(3)
        if shape == 0:
            return head | 1 << 25 | r.randrange(4096)
        if shape == 1:
            return head | r.randrange(32) << 7 | r.randrange(4) << 5 | register()
        return head | register() << 8 | r.randrange(4) << 5 | 1 << 4 | register()
    if kind == 5:  # (multiplies that set the flags leave C as it comes, on this processor)
        d, m = r.sample(range(11), 2)
        return condition << 28 | r.randrange(2) << 21 | d << 16 | register() << 12 | register() << 8 | 0x90 | m
    if kind == 6:
        low, high, m = r.sample(range(11), 3)
        return condition << 28 | 1 << 23 | r.randrange(4) << 21 | high << 16 | low << 12 | register() << 8 | 0x90 | m
    if r.randrange(2):  # word and byte, before or after, up or down, the base (r11) kept
        return condition << 28 | 0x05000000 | r.randrange(2) << 23 | r.randrange(2) << 22 | r.randrange(2) << 20 | 11 << 16 | r.randrange(11) << 12 | r.randrange(256)
    load, sort = r.choice(((0, 1), (1, 1), (1, 2), (1, 3)))
    return condition << 28 | 0x01400090 | r.randrange(2) << 23 | load << 20 | 11 << 16 | r.randrange(11) << 12 | r.randrange(8) << 8 | sort << 5 | r.randrange(8) << 1


@needs_zig
@pytest.mark.skipif(toolchains.installed("mgba") is None, reason="needs the reference emulator")
def test_random_code_does_what_the_console_does(tmp_path, monkeypatch):
    monkeypatch.setenv("DECOMP_EMULATOR", "1")
    r = random.Random(7)
    codes, starts = [], []
    for i in range(200):
        thumb = i % 2 == 0
        codes.append((f"f{i}", thumb, words(*(random_thumb(r) for _ in range(12)), 0x4770, size=2) if thumb else
                      words(*(random_arm(r) for _ in range(12)), 0xE12FFF1E)))
        state = [r.choice((r.getrandbits(32), r.randrange(40), 0xFFFFFFFF, 0x80000000)) for _ in range(13)]
        state[7 if thumb else 11] = RAM + ROOM * i + ROOM // 2  # what its loads and stores are made from
        starts.append((state, r.randrange(16)))
    image, rows = functions(*codes)
    translator = Translator(rows, image, {f["name"] for f in rows})
    assert not translator.refused, translator.refused
    calls = "".join(f"""{{ struct port_regs g = {{{{{','.join(f'{x}u' for x in state)}, 0, 0, 0}}, {f >> 3 & 1}, {f >> 2 & 1}, {f >> 1 & 1}, {f & 1}}};
        raw__{row['name']}(&g); for (int i = 0; i < 13; i++) printf("%08x ", g.r[i]); printf("%u%u%u%u\\n", g.n, g.z, g.c, g.v); }}\n"""
                    for row, (state, f) in zip(rows, starts))
    kept = tmp_path / "ram"
    done = compiled(tmp_path, translator, f'int port_jump(u32 to, struct port_regs *g) {{ return 0; }} int main(void) {{ {calls} FILE *f = fopen("{kept.as_posix()}", "wb"); fwrite(ram, 1, sizeof ram, f); fclose(f); return 0; }}')
    ours = done.stdout.splitlines()
    assert done.returncode == 0 and len(ours) == len(rows), done.stdout[-500:]

    # the same on the console: each function is entered through lr with its registers and flags set, and returns through sp
    results = RAM + 0x38000
    rom = bytearray(words(0xEA00002E) + bytes(0xBC))
    for i, (row, (state, flags)) in enumerate(zip(rows, starts)):
        at = ROM + len(rom)
        rom += words(0xE59FE028,             # ldr lr, [the flags]
                     0xE128F00E,             # msr cpsr_f, lr
                     0xE28FE030,             # adr lr, the registers
                     0xE59FD020,             # ldr sp, [where it returns to]
                     0xE89E1FFF,             # ldmia lr, {r0-r12}
                     0xE59FE01C,             # ldr lr, [the function]
                     0xE12FFF1E,             # bx lr
                     0xE59FD018,             # ldr sp, [where the result goes]
                     0xE88D1FFF,             # stmia sp, {r0-r12}
                     0xE10F0000,             # mrs r0, cpsr
                     0xE58D0034,             # str r0, [sp, #52]
                     0xEA00000F + 1,         # to the next one
                     flags << 28, at + 28, 0, results + 56 * i, *state)
        assert len(rom) == 0xC0 + 4 * 29 * (i + 1)
    rom += words(0xEAFFFFFE)
    base_now = len(rom)
    for i, row in enumerate(rows):  # (where the functions start is known now)
        place = 0xC0 + 4 * 29 * i + 4 * 14
        rom[place:place + 4] = words(ROM + base_now + row["vram"] - ROM | int(row["thumb"]))
    code = bytearray(image)
    for row in rows:
        end = row["vram"] - ROM + row["size"]
        code[end - (2 if row["thumb"] else 4):end] = words(0x4768, size=2) if row["thumb"] else words(0xE12FFF1D)
    (tmp_path / "t.gba").write_bytes(bytes(rom + code).ljust(0x10000, b"\0"))
    emulator.run(tmp_path / "t.gba", 20, dumps={20: tmp_path / "console"})
    memory = (tmp_path / "console").read_bytes()
    for i, (row, line) in enumerate(zip(rows, ours)):
        values = [int.from_bytes(emulator.read(memory, results + 56 * i + 4 * k, 4), "little") for k in range(14)]
        theirs = " ".join(f"{v:08x}" for v in values[:13]) + f" {values[13] >> 28:04b}"
        if row["name"] in OVERFLOWS:
            line, theirs = line[:-1], theirs[:-1]
        assert line == theirs, f"{row['name']} ({'Thumb' if row['thumb'] else 'ARM'}) {row['code'].hex()}"
    used = ROOM * len(rows)
    assert kept.read_bytes()[:used] == bytes(emulator.read(memory, RAM, used)), "what they stored"


@needs_zig
def test_the_shapes_hand_written_code_has(tmp_path):
    codes = [
        # push {r4, lr}; mov r4, r0; bl two; add r0, r4, r0 (two's second result in r1); add r0, r1; pop {r4}; pop {r3}; bx r3
        ("one", True, words(0xB510, 0x1C04, 0xF000, 0xF80C, 0x1820, 0x1840, 0xBC10, 0xBC08, 0x4718, size=2)),
        # mov r0, #5; mov r1, #7; mov pc, lr
        ("two", True, words(0x2005, 0x2107, 0x46F7, size=2)),
        # a table of places in the function: add r1, pc, #8; ldr pc, [r1, r0, lsl #2]; the words; mov r0, #11; bx lr; mov r0, #22; bx lr
        ("table", False, words(0xE28F1000, 0xE791F100, ROM + 0x40 + 16, ROM + 0x40 + 24, 0xE3A0000B, 0xE12FFF1E, 0xE3A00016, 0xE12FFF1E)),
        # a row of branches: add pc, pc, r0, lsl #2; nop; b a; b b; a: mov r0, #1; mov pc, lr; b: mov r0, #2; mov pc, lr
        ("row", False, words(0xE08FF100, 0xE1A00000, 0xEA000000, 0xEA000001, 0xE3A00001, 0xE1A0F00E, 0xE3A00002, 0xE1A0F00E)),
        # distances: ldr r2, [pc, r0, lsl #2]; add pc, pc, r2; 8, 16; mov r0, #33; bx lr; mov r0, #44; bx lr
        ("away", False, words(0xE79F2100, 0xE08FF002, 4, 12, 0xE3A00021, 0xE12FFF1E, 0xE3A0002C, 0xE12FFF1E)),
        # adr r2, here; add r2, #5; mov lr, r2; bx r1; here + 4: add r0, #1; pop {pc}
        ("back", True, words(0xB500, 0x46C0, 0xA200, 0x3205, 0x4696, 0x4708, 0x3001, 0xBD00, size=2)),
        # push {r4, lr}; b end, which returns for both: add r0, #6; pop {r4, pc}
        ("shares", True, words(0xB510, 0xE005, size=2)),
        ("end", True, words(0x3006, 0xBD10, size=2)),
        # ldr r2, [its own place]; push {r2}; b leaves; the place: add r0, #1; bx lr. leaves: add r0, #50; pop {pc}
        ("hands", True, words(0x4A03, 0xB404, 0xE00C, 0x46C0, 0x3001, 0x4770, size=2) + bytes(4) + words(0)),
        ("leaves", True, words(0x3032, 0xBD00, size=2)),
        # bx r3: the compiler's own way to call its fourth argument, which a game's C may use by name
        ("via", True, words(0x4718, 0x46C0, size=2)),
        # push {lr}; mov lr, pc; bx r1; add r0, #1; pop {pc}
        ("through", True, words(0xB500, 0x46FE, 0x4708, 0x3001, 0xBD00, size=2)),
        # falls into the next function: add r0, #100
        ("falls", True, words(*[0x3010] * 8, size=2)),
        ("next", True, words(0x3001, 0x4770, size=2)),
        # bx pc; nop; ARM: add r0, r0, #3; bx lr
        ("both", True, words(0x4778, 0x46C0, size=2) + words(0xE2800003, 0xE12FFF1E)),
        # ldr r3, [sp]: the fifth argument C passes; add r0, r3; bx lr
        ("fifth", True, words(0x9B00, 0x18C0, 0x4770, size=2)),
    ]
    image, rows = functions(*codes)
    at = {f["name"]: f["vram"] for f in rows}
    assert at["table"] == ROM + 0x30, "the table's words are for where it is"
    image = image.replace(words(ROM + 0x40 + 16, ROM + 0x40 + 24), words(at["table"] + 16, at["table"] + 24))
    own = at["hands"] - ROM + 16
    image = image[:own] + words(at["hands"] + 8 | 1) + image[own + 4:]
    for f in rows:
        f["code"] = image[f["vram"] - ROM:f["vram"] - ROM + f["size"]]
    translator = Translator(rows, image, set(at))
    assert not translator.refused, translator.refused
    main = """
    int port_jump(u32 to, struct port_regs *g) { if ((to & ~1u) != %du) return 0; g->r[15] = 1; raw__two(g); return 1; }
    int main(void) { char here; port_base = (u64)(uintptr_t)&here - (1 << 19), port_low = (u32)port_base, port_size = 1 << 20;
        printf("%%u %%u %%u %%u %%u %%u %%u %%u %%u %%u %%u %%u %%u %%u %%u\\n", (u32)game__one(30, 0, 0, 0, 0, 0, 0, 0), (u32)game__table(0, 0, 0, 0, 0, 0, 0, 0),
        (u32)game__table(1, 0, 0, 0, 0, 0, 0, 0), (u32)game__row(0, 0, 0, 0, 0, 0, 0, 0), (u32)game__row(1, 0, 0, 0, 0, 0, 0, 0), (u32)game__through(0, %d, 0, 0, 0, 0, 0, 0),
        (u32)game__falls(0, 0, 0, 0, 0, 0, 0, 0), (u32)game__both(4, 0, 0, 0, 0, 0, 0, 0), (u32)game__fifth(1, 0, 0, 0, 41, 0, 0, 0),
        (u32)game__away(0, 0, 0, 0, 0, 0, 0, 0), (u32)game__away(1, 0, 0, 0, 0, 0, 0, 0), (u32)game__back(0, %d, 0, 0, 0, 0, 0, 0), (u32)game__shares(1, 0, 0, 0, 0, 0, 0, 0),
        (u32)game__hands(2, 0, 0, 0, 0, 0, 0, 0), (u32)game__via(0, 0, 0, %d, 0, 0, 0, 0)); return 0; }""" % (at["two"], at["two"] | 1, at["two"] | 1, at["two"] | 1)
    done = compiled(tmp_path, translator, main)
    assert done.stdout.split() == ["42", "11", "22", "1", "2", "6", "129", "7", "42", "33", "44", "6", "7", "53", "5"], done.stdout + done.stderr


def test_what_cant_be_followed_is_refused_with_why():
    image, rows = functions(("odd", False, words(0xE8FD8000)), ("fine", True, words(0x4770, size=2)))
    translator = Translator(rows, image, {"odd", "fine"})
    assert translator.translated == {"fine"} and "another mode's registers (at 08000000)" in translator.refused["odd"]
