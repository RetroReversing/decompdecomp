/* EMU_ADDRESSES: which words of the ROM the run used as addresses (consoles/gba/observed.py).

   Every register and every word of RAM remembers the ROM word it was loaded from ("its origin"), when that word held a
   number in the ROM's own range. The number is followed through moves, additions, the stack, block transfers and DMA.
   When a register that still has an origin is used as an address inside the ROM (read, written, jumped to, handed to
   a DMA channel or a BIOS call that takes a pointer), the origin word is an address: it is reported once,

       address frame origin value used pc code

   (`code` 1 when it was jumped to). Anything that can't be followed forgets the origin, and a register that no longer
   is near the number it was loaded with is not that pointer any more, so a number is only ever reported when the
   program itself treated it as an address. */

#define ROM_BASE 0x08000000u
#define ROM_MOST 0x02000000u
#define NEAR_BELOW 0x1000
#define NEAR_ABOVE 0x100000

typedef struct { uint32_t origin, value; } Source;

static int tracing;
static uint32_t rom_end; /* one past the ROM's last byte: "where the data ends" is a pointer there */
static Source in_register[16];
static Source in_ram[0x48000 / 4];
static Source in_dma;
static uint8_t *reported;

static const Source NOTHING;

/* The ROM number at a ROM address that could be a pointer into the ROM. */
static Source from_rom(uint32_t address) {
    Source s = NOTHING;
    uint32_t a = canonical(address);
    if (a - ROM_BASE >= rom_end - ROM_BASE - 3 || (a & 3)) return s;
    uint32_t v = core->rawRead32(core, a, -1);
    if (canonical(v) >= ROM_BASE && canonical(v) <= rom_end) { s.origin = a; s.value = v; }
    return s;
}

static Source *ram_word(uint32_t address) {
    uint32_t a = canonical(address & ~3u);
    if (a >> 24 == 2) return &in_ram[(a & 0x3FFFF) >> 2];
    if (a >> 24 == 3) return &in_ram[0x10000 + ((a & 0x7FFF) >> 2)];
    return NULL;
}

static Source load_word(uint32_t address) {
    if (address & 3) return NOTHING; /* (an unaligned load rotates the word) */
    if (address >> 24 >= 8 && address >> 24 <= 13) return from_rom(address);
    Source *w = ram_word(address);
    if (w && w->origin && w->value == core->rawRead32(core, canonical(address), -1)) return *w;
    return NOTHING;
}

static void store_word(uint32_t address, Source s, uint32_t value) {
    Source *w = ram_word(address);
    if (!w) return;
    *w = s.origin && s.value == value ? s : NOTHING;
}

static void forget_word(uint32_t address) {
    Source *w = ram_word(address);
    if (w) *w = NOTHING;
}

/* What a register holds, when it is still near the number it was loaded with. */
static Source held(int r) {
    Source s = in_register[r];
    if (!s.origin) return s;
    int64_t away = (int64_t)(uint32_t)cpu->gprs[r] - (int64_t)s.value;
    return away >= -NEAR_BELOW && away <= NEAR_ABOVE ? s : NOTHING;
}

/* `s`, loaded as s.value, is being used as the address `address`. */
static void used(Source s, uint32_t address, uint32_t pc, int code) {
    if (!s.origin) return;
    uint32_t a = canonical(address & (code ? ~1u : ~0u));
    if (a < ROM_BASE || a > rom_end) return;
    uint32_t slot = (s.origin - ROM_BASE) >> 2;
    if (reported[slot >> 3] & (1 << (slot & 7))) return;
    reported[slot >> 3] |= 1 << (slot & 7);
    printf("address %u %X %X %X %X %d\n", frames, s.origin, s.value, address, pc, code);
}

/* `rd = a + b`: the pointer's origin goes on with it, when exactly one side is a pointer. */
static Source summed(Source a, Source b) {
    if (a.origin && b.origin) return NOTHING;
    return a.origin ? a : b;
}

/* A copy out of the ROM the game asks for in one go: `copy frame source destination bytes`, each once. */
static struct { uint32_t source, destination, bytes; } copies[512];
static int n_copies;

static void copied(uint32_t source, uint32_t destination, uint32_t bytes) {
    uint32_t a = canonical(source);
    if (a < ROM_BASE || a >= rom_end || !bytes) return;
    for (int i = 0; i < n_copies; i++)
        if (copies[i].source == a && copies[i].destination == destination && copies[i].bytes >= bytes) return;
    if (n_copies == 512) return;
    copies[n_copies].source = a;
    copies[n_copies].destination = destination;
    copies[n_copies++].bytes = bytes;
    printf("copy %u %X %X %X\n", frames, a, destination, bytes);
}

/* A write to a DMA channel's count and control: when it starts a copy that walks up through its source. */
static void dma_started(uint32_t address, uint32_t value, int width) {
    if (address < 0x040000B8 || address >= 0x040000E0) return;
    unsigned at = (address - 0x040000B8) % 12;
    if (at != (width == 4 ? 0 : 2)) return;
    uint32_t base = address - at - 8, control = width == 4 ? value >> 16 : value & 0xFFFF;
    if (!(control & 0x8000) || (control & 0x0180)) return; /* off, or a source that doesn't go up */
    uint32_t count = width == 4 ? value & 0xFFFF : core->rawRead16(core, address - 2, -1);
    copied(core->rawRead32(core, base, -1), core->rawRead32(core, base + 4, -1),
           count * (control & 0x0400 ? 4 : 2));
}

static void bios_call(unsigned number, uint32_t pc) {
    /* the calls that take pointers, and which of r0-r2 do (pointers.py's BIOS_POINTERS) */
    static const uint8_t which[64] = {[0x0B] = 3, [0x0C] = 3, [0x0E] = 3, [0x0F] = 3, [0x10] = 7, [0x11] = 3,
        [0x12] = 3, [0x13] = 3, [0x14] = 3, [0x15] = 3, [0x16] = 3, [0x17] = 3, [0x18] = 3, [0x1A] = 1, [0x1F] = 1,
        [0x25] = 1};
    if (number >= 64) return;
    if (number == 0x0B || number == 0x0C) { /* CpuSet and CpuFastSet, unless they fill from one place */
        uint32_t control = (uint32_t)cpu->gprs[2];
        if (!(control & 0x01000000))
            copied((uint32_t)cpu->gprs[0], (uint32_t)cpu->gprs[1],
                   (control & 0x1FFFFF) * (number == 0x0C || control & 0x04000000 ? 4 : 2));
    }
    for (int r = 0; r < 3; r++)
        if (which[number] & (1 << r)) used(held(r), (uint32_t)cpu->gprs[r], pc, 0);
}

/* A word store of register `rd` to `address`. */
static void stored(uint32_t address, int rd, uint32_t pc) {
    Source s = held(rd);
    uint32_t value = (uint32_t)cpu->gprs[rd];
    if (address >= 0x040000B0 && address < 0x040000E0 && (address - 0x040000B0) % 12 < 8) used(s, value, pc, 0);
    dma_started(address, value, 4);
    store_word(address, s, value);
}

static void block(int base, int mask, int load, int down, int before, int writeback, uint32_t pc) {
    int count = 0;
    for (int i = 0; i < 16; i++) count += (mask >> i) & 1;
    if (!count) return;
    uint32_t address = (uint32_t)cpu->gprs[base] & ~3u;
    if (base != 13) used(held(base), (uint32_t)cpu->gprs[base], pc, 0);
    Source kept = held(base);
    if (down) address -= 4 * count - (before ? 0 : 4);
    else if (before) address += 4;
    Source loaded[16];
    int listed = 0;
    for (int r = 0; r < 16; r++) {
        if (!(mask & (1 << r))) continue;
        if (load) loaded[r] = load_word(address);
        else stored(address, r, pc);
        address += 4;
    }
    if (!load) return;
    for (int r = 0; r < 16; r++) {
        if (!(mask & (1 << r))) continue;
        if (r == 15) used(loaded[r], loaded[r].value, pc, 1);
        else in_register[r] = loaded[r];
        if (r == base) listed = 1;
    }
    if (writeback && !listed) in_register[base] = kept;
}

/* One load or store through `address`, computed from the register `base` (its pointer, if it holds one). */
static void access_at(uint32_t address, Source pointer, int width, int load, int rd, uint32_t pc) {
    used(pointer, address, pc, 0);
    if (load) {
        Source s = width == 4 ? load_word(address) : NOTHING;
        if (rd == 15) used(s, s.value, pc, 1);
        else in_register[rd] = s;
    } else if (width == 4) {
        stored(address, rd, pc);
    } else {
        if (width == 2) dma_started(address, (uint32_t)cpu->gprs[rd], 2);
        forget_word(address);
    }
}

static void trace_thumb(uint16_t op, uint32_t pc) {
    uint32_t *r = (uint32_t *)cpu->gprs;
    int rd = op & 7, rs = (op >> 3) & 7, rn = (op >> 6) & 7;
    switch (op >> 13) {
    case 0:
        if ((op & 0x1800) == 0x1800) { /* add, sub */
            int immediate = op & 0x0400, subtract = op & 0x0200;
            Source a = held(rs), b = immediate ? NOTHING : held(rn);
            in_register[rd] = subtract ? (b.origin ? NOTHING : a) : summed(a, b);
        } else {
            in_register[rd] = (op >> 11) == 0 && !((op >> 6) & 31) ? held(rs) : NOTHING; /* lsl #0 is mov */
        }
        return;
    case 1: { /* mov, cmp, add, sub with an immediate */
        int kind = (op >> 11) & 3, d = (op >> 8) & 7;
        if (kind == 0) in_register[d] = NOTHING;
        else if (kind != 1) in_register[d] = held(d);
        return;
    }
    default:
        break;
    }
    if ((op & 0xFC00) == 0x4000) { /* register to register */
        int kind = (op >> 6) & 15;
        if (kind == 8 || kind == 10 || kind == 11) return; /* tst, cmp, cmn */
        in_register[rd] = kind == 12 || kind == 14 ? held(rd) : NOTHING; /* orr and bic set or clear a Thumb bit */
    } else if ((op & 0xFC00) == 0x4400) { /* the high registers, bx */
        int kind = (op >> 8) & 3, d = rd | ((op >> 4) & 8), s = (op >> 3) & 15;
        Source from = s == 15 ? NOTHING : held(s);
        if (kind == 3) used(from, r[s], pc, 1);
        else if (kind == 2) {
            if (d == 15) used(from, r[s], pc, 1);
            else in_register[d] = from;
        } else if (kind == 0 && d != 15) {
            in_register[d] = summed(held(d), from);
        }
    } else if ((op & 0xF800) == 0x4800) { /* ldr rd, [pc, #] */
        int d = (op >> 8) & 7;
        in_register[d] = load_word(((pc + 4) & ~3u) + 4 * (op & 0xFF));
    } else if ((op & 0xF000) == 0x5000) { /* [rb, ro] */
        int kind = (op >> 9) & 7;
        uint32_t address = r[rs] + r[rn];
        Source pointer = summed(held(rs), held(rn));
        static const uint8_t width[8] = {4, 2, 1, 1, 4, 2, 1, 2}, load[8] = {0, 0, 0, 1, 1, 1, 1, 1};
        access_at(address, pointer, width[kind], load[kind], rd, pc);
    } else if ((op & 0xE000) == 0x6000) { /* [rb, #] word or byte */
        int byte = op & 0x1000, load = op & 0x0800;
        uint32_t address = r[rs] + ((op >> 6) & 31) * (byte ? 1 : 4);
        access_at(address, held(rs), byte ? 1 : 4, load, rd, pc);
    } else if ((op & 0xF000) == 0x8000) { /* halfword */
        access_at(r[rs] + ((op >> 6) & 31) * 2, held(rs), 2, op & 0x0800, rd, pc);
    } else if ((op & 0xF000) == 0x9000) { /* [sp, #] */
        int d = (op >> 8) & 7;
        access_at(r[13] + 4 * (op & 0xFF), NOTHING, 4, op & 0x0800, d, pc);
    } else if ((op & 0xF000) == 0xA000) { /* add rd, pc or sp */
        in_register[(op >> 8) & 7] = NOTHING;
    } else if ((op & 0xF600) == 0xB400) { /* push, pop */
        int load = op & 0x0800, mask = op & 0xFF;
        if (op & 0x0100) mask |= load ? 0x8000 : 0x4000;
        block(13, mask, load, !load, !load, 0, pc);
    } else if ((op & 0xF000) == 0xC000) { /* stmia, ldmia */
        block((op >> 8) & 7, op & 0xFF, op & 0x0800, 0, 0, 1, pc);
    } else if ((op & 0xFF00) == 0xDF00) {
        bios_call(op & 0xFF, pc);
    } else if ((op & 0xF800) == 0xF800) {
        in_register[14] = NOTHING;
    }
}

static int passes(unsigned cond) {
    int n = cpu->cpsr.n, z = cpu->cpsr.z, c = cpu->cpsr.c, v = cpu->cpsr.v;
    switch (cond) {
    case 0: return z;
    case 1: return !z;
    case 2: return c;
    case 3: return !c;
    case 4: return n;
    case 5: return !n;
    case 6: return v;
    case 7: return !v;
    case 8: return c && !z;
    case 9: return !c || z;
    case 10: return n == v;
    case 11: return n != v;
    case 12: return !z && n == v;
    case 13: return z || n != v;
    default: return 1;
    }
}

static void trace_arm(uint32_t op, uint32_t pc) {
    if (!passes(op >> 28)) return;
    uint32_t *r = (uint32_t *)cpu->gprs;
    int rn = (op >> 16) & 15, rd = (op >> 12) & 15, rm = op & 15;
    if ((op & 0x0FFFFFF0) == 0x012FFF10) { /* bx */
        used(rm == 15 ? NOTHING : held(rm), r[rm], pc, 1);
        return;
    }
    switch ((op >> 25) & 7) {
    case 0:
        if ((op & 0x90) == 0x90) { /* multiply, swap, halfword transfers */
            if (!(op & 0x60)) {
                if ((op & 0x01B00000) == 0x01000000) in_register[rd] = NOTHING; /* swp */
                else { in_register[rn] = NOTHING; in_register[rd] = NOTHING; }
                return;
            }
            int pre = op & (1 << 24), up = op & (1 << 23), immediate = op & (1 << 22), load = op & (1 << 20);
            uint32_t offset = immediate ? ((op >> 4) & 0xF0) | (op & 15) : r[rm];
            uint32_t moved = up ? r[rn] + offset : r[rn] - offset;
            Source base = rn == 15 ? NOTHING : held(rn);
            used(base, pre ? moved : r[rn], pc, 0);
            if (load) in_register[rd] = NOTHING;
            else forget_word(pre ? moved : r[rn]);
            if ((!pre || (op & (1 << 21))) && !(load && rn == rd)) in_register[rn] = base;
            return;
        }
        /* fall through */
    case 1: {
        unsigned kind = (op >> 21) & 15, immediate = op & (1 << 25);
        if ((op & 0x01900000) == 0x01000000) { /* mrs, msr */
            if (!(op & 0x00200000)) in_register[rd] = NOTHING;
            return;
        }
        if (kind >= 8 && kind <= 11) return; /* tst, teq, cmp, cmn */
        int plain = !immediate && !(op & 0xFF0); /* the register as it is */
        Source a = rn == 15 ? NOTHING : held(rn), b = plain && rm != 15 ? held(rm) : NOTHING, out = NOTHING;
        if (kind == 13) out = b; /* mov */
        else if (kind == 4) out = immediate ? a : plain ? summed(a, b) : a; /* add */
        else if (kind == 2) out = b.origin ? NOTHING : a;                  /* sub */
        else if ((kind == 12 || kind == 14) && immediate) out = a;         /* orr, bic: a Thumb bit */
        if (rd == 15) {
            if (kind == 13 && plain) used(rm == 15 ? NOTHING : held(rm), r[rm], pc, 1);
            return;
        }
        in_register[rd] = out;
        return;
    }
    case 2:
    case 3: { /* ldr, str */
        if ((op & (1 << 25)) && (op & 0x10)) return;
        int pre = op & (1 << 24), up = op & (1 << 23), byte = op & (1 << 22), load = op & (1 << 20);
        uint32_t offset = op & 0xFFF;
        Source index = NOTHING;
        if (op & (1 << 25)) {
            unsigned amount = (op >> 7) & 31;
            offset = r[rm];
            switch ((op >> 5) & 3) {
            case 0: offset <<= amount; if (!amount) index = held(rm); break;
            case 1: offset = amount ? offset >> amount : 0; break;
            case 2: offset = (uint32_t)((int32_t)offset >> (amount ? amount : 31)); break;
            default: offset = amount ? offset >> amount | offset << (32 - amount) : offset >> 1; break;
            }
        }
        uint32_t here = rn == 15 ? pc + 8 : r[rn];
        uint32_t moved = up ? here + offset : here - offset;
        uint32_t address = pre ? moved : here;
        Source base = rn == 15 ? NOTHING : held(rn);
        access_at(address, pre ? summed(base, index) : base, byte ? 1 : 4, load, rd, pc);
        if ((!pre || (op & (1 << 21))) && !(load && rn == rd) && rn != 15) in_register[rn] = base;
        return;
    }
    case 4:
        block(rn, op & 0xFFFF, op & (1 << 20), !(op & (1 << 23)), !!(op & (1 << 24)), !!(op & (1 << 21)), pc);
        return;
    case 5:
        if (op & (1 << 24)) in_register[14] = NOTHING;
        return;
    case 7:
        if (op & (1 << 24)) bios_call((op >> 16) & 0xFF, pc);
        return;
    default:
        return;
    }
}

/* DMA copies words without an instruction touching them: what a channel reads, it writes. */
static uint32_t dma_load32(struct ARMCore *c, uint32_t address, int *cycles) {
    if (gba->performingDMA) in_dma = load_word(address);
    return original.load32(c, address, cycles);
}
static void dma_store32(uint32_t address, int32_t value) {
    if (gba->performingDMA) store_word(address, in_dma, (uint32_t)value);
}
