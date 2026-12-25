/* The hardware layer of a native GBA port (consoles/gba/native): the game's C, compiled for this computer, runs as ordinary code, and
   this stands in for the console around it. No processor is emulated and none of the ROM's code runs: the ROM is read for its data.

   The hardware itself (picture, sound, DMA, timers, interrupt flags, saves, cartridge) is mGBA's (MPL-2.0, the pinned release the
   reference emulator is built from). Its processor never runs: only its clock (cpu->cycles) and its memory functions are used.

   - Reads and writes of console addresses come here from the game's C (port_load, port_store).
   - The C says how many cycles each of its blocks takes (port_left counts down). When the hardware's next event is due, port_run
     lets it happen and calls the game's interrupt handler, as a function, if one is due.
   - Pointers: the game's own data and stack are in one block (the window). The low half of an address in it is enough to find it
     again, so 32-bit fields and registers can hold pointers. mGBA's DMA and BIOS see them as BUS addresses, which its own memory
     functions, wrapped here, turn back.

   - A function with no C for this computer is a stub that stops the game and says which, and who called it (--survey 1 goes on
     past each, returning 0, to list what else is reached; from the first on, the game isn't doing what the original does).
   - The interrupt handler is assembly in the start-up code: port_dispatch does what that one does, by what dispatch.py read from
     it.

   usage: game ROM [--save FILE] [--frames N] [--input "30:RIGHT,60:A,61:"] [--dump FRAME:FILE] [--picture FRAME:FILE] [--audio FILE]
          [--survey 1]
   A frame is a vertical blank; --input, --dump and --picture are the reference emulator's (consoles/gba/emulator). */
#include "runtime.h"

#include <mgba/core/blip_buf.h>
#include <mgba/core/core.h>
#include <mgba/core/log.h>
#include <mgba/internal/arm/arm.h>
#include <mgba/internal/gba/bios.h>
#include <mgba/internal/gba/gba.h>
#include <mgba/internal/gba/io.h>
#include <mgba/internal/gba/memory.h>
#include <mgba-util/vfs.h>

#include <dlfcn.h>
#include <execinfo.h>
#include <signal.h>
#include <fcntl.h>
#include <mach-o/dyld.h>
#include <mach-o/getsect.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define WIDTH 240
#define HEIGHT 160
#define RATE 65536
#define STACK (1 << 20)
#define BUS 0x42000000u        /* how mGBA sees the window: no console address, and what its BIOS checks accept */
#define VECTOR 0x03007FFCu     /* where the BIOS finds the game's interrupt handler */
#define FLAGS 0x03007FF8u      /* where the handler notes which interrupts came, for IntrWait */

static unsigned char stack[STACK] __attribute__((section("__GDATA,__stack"), aligned(16384))) = {1};

u64 port_base;
u32 port_low, port_size;
int32_t port_left;

static struct mCore *core;
static struct GBA *gba;
static struct ARMCore *cpu;
static struct ARMMemory bus;    /* mGBA's own memory functions */
static color_t video[256 * HEIGHT];
static char **arguments;
static u32 frames, limit, handling, findings, survey;
static const char *inputs, *audio_path;
static FILE *audio_file;
static struct { u32 frame; const char *path; int picture; } wanted[256];
static int wanted_count;

static void finish(int status) {
    if (audio_file) fclose(audio_file);
    fflush(stdout);
    _exit(status); /* the save is a mapped file: what the game wrote is in it */
}

/* ------------------------------------------------------------------ what went wrong, said once each */

/* The game's function that called here. */
static const char *caller(void *from) {
    Dl_info info;
    if (dladdr(from, &info) && info.dli_sname) return strncmp(info.dli_sname, "game__", 6) ? info.dli_sname : info.dli_sname + 6;
    return "?";
}

static int first_time(const void *key, u32 value) {
    static struct { const void *key; u32 value; } seen[512];
    for (u32 i = 0; i < findings; i++) if (seen[i].key == key && seen[i].value == value) return 0;
    if (findings == 512) return 0;
    seen[findings].key = key;
    seen[findings++].value = value;
    return 1;
}

void port_missing(const char *name, void *from) {
    if (survey) {
        if (first_time(name, 0)) printf("reached %s %s %u\n", name, caller(from), frames);
        return;
    }
    printf("reached %s %s %u\n", name, caller(from), frames);
    printf("error the game reached %s, which has no C in this port (called by %s, frame %u): it stops here\n", name, caller(from), frames);
    finish(3);
}

/* A crash in the game's C (C that isn't proven can be wrong): say where. */
static void crashed(int signal_number, siginfo_t *info, void *context) {
    void *calls[32];
    int n = backtrace(calls, 32);
    const char *where = "?";
    (void)info, (void)context;
    for (int i = 0; i < n; i++) {
        Dl_info found;
        if (dladdr(calls[i], &found) && found.dli_sname && !strncmp(found.dli_sname, "game__", 6)) { where = found.dli_sname + 6; break; }
    }
    printf("crashed %s %u\n", where, frames);
    printf("error the game crashed in %s (signal %d, frame %u)\n", where, signal_number, frames);
    finish(3);
}

static void watch_crashes(void) { /* on the game's thread, with a stack of its own for a stack that ran out */
    static char spare[1 << 16];
    stack_t other = {.ss_sp = spare, .ss_size = sizeof spare};
    struct sigaction how = {.sa_sigaction = crashed, .sa_flags = SA_SIGINFO | SA_ONSTACK};
    int signals[] = {SIGSEGV, SIGBUS, SIGILL, SIGFPE, SIGTRAP};
    sigaltstack(&other, NULL);
    for (int i = 0; i < 5; i++) sigaction(signals[i], &how, NULL);
}

/* ------------------------------------------------------------------ addresses */

static int own(u32 a) { return a - port_low < port_size; }
static void *native(u32 a) { return (void *)(port_base + (a - port_low)); }
static u32 to_bus(u32 a) { return own(a) ? BUS + (a - port_low) : a; }
static int on_bus(u32 a) { return a - BUS < port_size; }
static void *from_bus(u32 a) { return (void *)(port_base + (a - BUS)); }

static uint32_t bus_load32(struct ARMCore *c, uint32_t a, int *cycles) {
    if (!on_bus(a)) return bus.load32(c, a, cycles);
    uint32_t v; memcpy(&v, from_bus(a & ~3u), 4); return v;
}
static uint32_t bus_load16(struct ARMCore *c, uint32_t a, int *cycles) {
    if (!on_bus(a)) return bus.load16(c, a, cycles);
    uint16_t v; memcpy(&v, from_bus(a & ~1u), 2); return v;
}
static uint32_t bus_load8(struct ARMCore *c, uint32_t a, int *cycles) {
    return on_bus(a) ? *(uint8_t *)from_bus(a) : bus.load8(c, a, cycles);
}
static void bus_store32(struct ARMCore *c, uint32_t a, int32_t v, int *cycles) {
    if (on_bus(a)) memcpy(from_bus(a & ~3u), &v, 4); else bus.store32(c, a, v, cycles);
}
static void bus_store16(struct ARMCore *c, uint32_t a, int16_t v, int *cycles) {
    if (on_bus(a)) memcpy(from_bus(a & ~1u), &v, 2); else bus.store16(c, a, v, cycles);
}
static void bus_store8(struct ARMCore *c, uint32_t a, int8_t v, int *cycles) {
    if (on_bus(a)) *(int8_t *)from_bus(a) = v; else bus.store8(c, a, v, cycles);
}

/* The console's plain memory as this computer's, or NULL for what has side effects or isn't there (or not all of `size`). */
static uint8_t *plain(u32 a, u64 size) {
    u32 o;
    switch (a >> 24) {
    case 2: o = a & 0x3FFFF; return o + size <= 0x40000 ? (uint8_t *)gba->memory.wram + o : NULL;
    case 3: o = a & 0x7FFF; return o + size <= 0x8000 ? (uint8_t *)gba->memory.iwram + o : NULL;
    case 8: case 9: case 10: case 11: case 12:
        o = a & 0x1FFFFFF; return o + size <= gba->memory.romSize ? (uint8_t *)gba->memory.rom + o : NULL;
    default: return NULL;
    }
}

/* ------------------------------------------------------------------ data that lives in the port, not at its console address */

static uint32_t moved_words[(0x40000 + 0x8000) / 4 / 32 + 1];

static int ram_word(u32 a) { return a >> 24 == 2 ? (a & 0x3FFFF) >> 2 : a >> 24 == 3 ? (0x40000 + (a & 0x7FFF)) >> 2 : -1; }

static const struct port_moved *moved_at(u32 a) {
    for (u32 i = 0; i < port_moved_count; i++)
        if (a - port_moved[i].address < port_moved[i].count * port_moved[i].console_size) return &port_moved[i];
    return NULL;
}

static void check_moved(u32 a, void *from, const char *what) {
    int w = ram_word(a);
    if (w < 0 || !(moved_words[w >> 5] >> (w & 31) & 1)) return;
    const struct port_moved *m = moved_at(a);
    if (m && first_time(m, (u32)(uintptr_t)from))
        printf("finding %s %s %s by its console address %08X: the port keeps it elsewhere, with this computer's pointers\n", caller(from), what, m->name, a);
}

/* A console address in a moved datum, as the place its field has here. */
static u32 relocated(u32 a) {
    const struct port_moved *m = moved_at(a);
    if (!m) return a;
    u32 index = (a - m->address) / m->console_size, rest = (a - m->address) % m->console_size;
    for (u32 i = 0; i < m->fields; i++)
        if (rest - m->field[i].console < m->field[i].size)
            return port_low + (u32)((uintptr_t)(m->here + (u64)index * m->size + m->field[i].here + (rest - m->field[i].console)) - port_base);
    return a;
}

static void fill_moved(void) {
    for (u32 i = 0; i < port_moved_count; i++) {
        const struct port_moved *m = &port_moved[i];
        for (u32 b = 0; m->address < 0x08000000 && b < m->count * m->console_size; b += 4) {
            int w = ram_word(m->address + b);
            if (w >= 0) moved_words[w >> 5] |= 1u << (w & 31);
        }
        if (m->defined) continue; /* its C has its values */
        for (u32 n = 0; n < m->count; n++)
            for (u32 f = 0; f < m->fields; f++) {
                const struct port_field *d = &m->field[f];
                uint8_t *from = plain(m->address + n * m->console_size + d->console, d->size), *to = m->here + (u64)n * m->size + d->here;
                if (!from) continue;
                if (d->pointer) {
                    u32 v; memcpy(&v, from, 4);
                    u32 whole = relocated(v);
                    u64 p = own(whole) ? (u64)(uintptr_t)native(whole) : whole;
                    memcpy(to, &p, 8);
                } else memcpy(to, from, d->size);
            }
    }
}

/* The console address of a byte of the port's own data, where it has one: what fill_moved did, undone. */
static u32 console_address(u32 v) {
    for (u32 i = 0; i < port_moved_count; i++) {
        const struct port_moved *m = &port_moved[i];
        u32 at = v - (port_low + (u32)((uintptr_t)m->here - port_base));
        if (at >= m->count * m->size) continue;
        for (u32 f = 0; f < m->fields; f++)
            if (at % m->size - m->field[f].here < (m->field[f].pointer ? 8 : m->field[f].size))
                return m->address + at / m->size * m->console_size + m->field[f].console + (at % m->size - m->field[f].here);
    }
    return v;
}

/* EWRAM and IWRAM as the console would have them, moved data included, for a dump to compare. */
static void console_memory(uint8_t *ewram, uint8_t *iwram) {
    memcpy(ewram, gba->memory.wram, 0x40000);
    memcpy(iwram, gba->memory.iwram, 0x8000);
    for (u32 i = 0; i < port_moved_count; i++) {
        const struct port_moved *m = &port_moved[i];
        uint8_t *region = m->address >> 24 == 2 ? ewram + (m->address & 0x3FFFF) : m->address >> 24 == 3 ? iwram + (m->address & 0x7FFF) : NULL;
        if (!region || !plain(m->address, (u64)m->count * m->console_size)) continue;
        for (u32 n = 0; n < m->count; n++)
            for (u32 f = 0; f < m->fields; f++) {
                const struct port_field *d = &m->field[f];
                u32 v;
                memcpy(&v, m->here + (u64)n * m->size + d->here, 4);
                v = own(v) ? console_address(v) : v;
                memcpy(region + n * m->console_size + d->console, d->pointer ? (void *)&v : m->here + (u64)n * m->size + d->here, d->size);
            }
    }
}

/* ------------------------------------------------------------------ functions by address */

static const struct port_function *function_at(u32 a) {
    u32 low = 0, high = port_function_count;
    while (low < high) {
        u32 mid = (low + high) / 2;
        if (port_functions[mid].address < a) low = mid + 1; else high = mid;
    }
    return low < port_function_count && port_functions[low].address == a ? &port_functions[low] : NULL;
}

/* Code the game copied to RAM is known by its bytes, however it was copied. */
static const struct port_function *function_in_ram(u32 a) {
    static struct { u32 address, word; const struct port_function *is; } known[64];
    uint8_t *here = plain(a, 4), *rom = (uint8_t *)gba->memory.rom;
    u32 word;
    if (!here) return NULL;
    memcpy(&word, here, 4);
    u32 slot = (a >> 2) % 64;
    if (known[slot].address == a && known[slot].word == word) return known[slot].is;
    const struct port_function *best = NULL; /* the longest: a short function can be another's start */
    for (u32 i = 0; i < port_function_count; i++) {
        const struct port_function *f = &port_functions[i];
        if (f->size < 4 || (best && f->size <= best->size) || f->rom + f->size > gba->memory.romSize || memcmp(rom + f->rom, here, 4) || !plain(a, f->size)
            || memcmp(rom + f->rom, here, f->size)) continue;
        best = f;
    }
    if (best) known[slot].address = a, known[slot].word = word, known[slot].is = best;
    return best;
}

void *port_code(u32 v) {
    u32 a = v & ~1u;
    const struct port_function *f = a >> 24 == 2 || a >> 24 == 3 ? function_in_ram(a) : function_at(a);
    if (f && f->code) return f->code;
    printf("error the game called %08X, where the project has no function (from %s, frame %u)\n", v, caller(__builtin_return_address(0)), frames);
    finish(3);
    return NULL;
}

/* ------------------------------------------------------------------ time and interrupts */

static void out(void) { cpu->cycles = cpu->nextEvent - port_left; }
static void in(void) { port_left = cpu->nextEvent - cpu->cycles; }

static int due(void) { return gba->memory.io[REG_IME >> 1] && (gba->memory.io[REG_IE >> 1] & gba->memory.io[REG_IF >> 1]); }

static void events(void) {
    if (cpu->cycles >= cpu->nextEvent) cpu->irqh.processEvents(cpu);
}

static void interrupt(void) {
    u32 handler = bus.load32(cpu, VECTOR, 0);
    if (!handler) {
        if (first_time(interrupt, 0)) printf("finding an interrupt came before the game set its handler\n");
        return;
    }
    handling = 1;
    in();
    ((void (*)(void))port_code(handler))();
    out();
    handling = 0;
}

/* Let the hardware do what is due, then the game's interrupt handler. */
void port_run(void) {
    out();
    events();
    if (!handling && due()) {
        interrupt();
        events();
    }
    in();
    if (!handling && due()) port_left = 0; /* another one: taken at the game's next step, as the console would */
}

static void spend(int cycles) {
    port_left -= cycles;
    if (port_left < 0) port_run();
}

/* Wait with the processor asleep until an interrupt the game has switched on comes. */
static void halt(void) {
    out();
    while (!(gba->memory.io[REG_IE >> 1] & gba->memory.io[REG_IF >> 1])) {
        if (cpu->cycles < cpu->nextEvent) cpu->cycles = cpu->nextEvent;
        cpu->irqh.processEvents(cpu);
    }
    in();
    if (!handling && due()) port_run();
}

/* ------------------------------------------------------------------ the C's reads and writes */

u64 port_load(u32 a, u32 size) {
    uint8_t *p;
    u64 v = 0;
    if (own(a)) { memcpy(&v, native(a), size); return v; }
    if ((p = plain(a, size)) && !(a & (size > 4 ? 3 : size - 1))) {
        if (a >> 24 < 4) check_moved(a, __builtin_return_address(0), "reads");
        memcpy(&v, p, size);
        return v;
    }
    out();
    switch (size) {
    case 1: v = (uint8_t)bus.load8(cpu, a, 0); break;
    case 2: v = (uint16_t)bus.load16(cpu, a, 0); break;
    case 4: v = bus.load32(cpu, a, 0); break;
    default: v = bus.load32(cpu, a, 0) | (u64)bus.load32(cpu, a + 4, 0) << 32;
    }
    in();
    return v;
}

/* A DMA channel's source or destination, which the console keeps 28 bits of. */
static void dma_address(u32 a, u32 v, u32 size) {
    static u32 whole[4][2];
    u32 at = a - 0x040000B0, channel = at / 12, field = at % 12;
    if (channel > 3 || field > 7) return;
    u32 *w = &whole[channel][field / 4];
    if (size == 4) *w = v;
    else if (field & 2) *w = (*w & 0xFFFF) | v << 16;
    else *w = (*w & 0xFFFF0000) | (v & 0xFFFF);
    if (!own(*w)) return;
    if (field < 4) gba->memory.dma[channel].source = to_bus(*w);
    else gba->memory.dma[channel].dest = to_bus(*w);
}

static void dma_ran(u32 a, u32 size) { /* the processor stands still while a DMA it started runs */
    u32 at = a - 0x040000B0;
    if (at < 48 && (at + size - 1) % 12 >= 10) {
        cpu->cycles += 4;
        events();
    }
}

void port_store(u32 a, u64 v, u32 size) {
    uint8_t *p;
    if (own(a)) { memcpy(native(a), &v, size); return; }
    if (a >> 24 < 4 && (p = plain(a, size)) && !(a & (size > 4 ? 3 : size - 1))) {
        check_moved(a, __builtin_return_address(0), "writes");
        memcpy(p, &v, size);
        return;
    }
    out();
    switch (size) {
    case 1: bus.store8(cpu, a, (int8_t)v, 0); break;
    case 2: bus.store16(cpu, a, (int16_t)v, 0); break;
    case 4: bus.store32(cpu, a, (int32_t)v, 0); break;
    default: bus.store32(cpu, a, (int32_t)v, 0); bus.store32(cpu, a + 4, (int32_t)(v >> 32), 0);
    }
    if (a >> 24 == 4) {
        for (u32 o = 0; o < size; o += 4) dma_address(a + o, (u32)(v >> 8 * o), size < 4 ? size : 4);
        dma_ran(a, size);
    }
    in();
    if (due()) port_left = 0;
}

void port_store_pointer(u32 a, u64 v) {
    if (own(a)) memcpy(native(a), &v, 8);
    else port_store(a, (u32)v, 4);
}

/* Anything the C sees as an address, whole or its low half, as memory without side effects; NULL when it isn't. */
static uint8_t *memory(u64 a, u64 size) {
    if (a >> 32) return (uint8_t *)(uintptr_t)a;
    return own((u32)a) ? native((u32)a) : plain((u32)a, size);
}

static void one(u64 to, u64 from, u32 size) {
    u64 v = 0;
    uint8_t *p = memory(from, size);
    if (p) memcpy(&v, p, size); else v = port_load((u32)from, size);
    if (to >> 32) memcpy((void *)(uintptr_t)to, &v, size); else port_store((u32)to, v, size);
}

void port_copy(u64 to, u64 from, u64 size) {
    uint8_t *a = memory(to, size), *b = memory(from, size);
    if (a && b && (to >> 32 || own((u32)to) || (u32)to < 0x04000000)) { memmove(a, b, size); return; }
    u32 step = ((to | from | size) & 3) == 0 ? 4 : ((to | from | size) & 1) == 0 ? 2 : 1;
    for (u64 i = 0; i < size; i += step) one(to + i, from + i, step);
}

void port_fill(u64 to, u32 byte, u64 size) {
    u32 step = ((to | size) & 3) == 0 ? 4 : ((to | size) & 1) == 0 ? 2 : 1;
    if (to >> 32) { memset((void *)(uintptr_t)to, (int)byte, size); return; }
    for (u64 i = 0; i < size; i += step) port_store((u32)to + (u32)i, (byte & 0xFF) * 0x01010101u, step);
}

/* ------------------------------------------------------------------ the BIOS, and what the compiler's library does */

static void cpu_set(u32 from, u32 to, u32 control, int fast) {
    u32 count = control & 0x1FFFFF, word = fast || control >> 26 & 1, fixed = control >> 24 & 1, step = word ? 4 : 2;
    if (fast) count = (count + 7) & ~7u;
    from &= ~(step - 1), to &= ~(step - 1);
    int waits = 40;
    u32 held = word ? bus_load32(cpu, from, &waits) : bus_load16(cpu, from, &waits);
    for (u32 i = 0; i < count; i++, to += step) {
        if (!fixed) held = word ? bus_load32(cpu, from + i * step, &waits) : bus_load16(cpu, from + i * step, &waits);
        if (word) bus_store32(cpu, to, (int32_t)held, &waits); else bus_store16(cpu, to, (int16_t)held, &waits);
        waits += fast ? 1 : 4;
    }
    in();
    spend(waits);
}

static void interrupt_wait(u32 clear, u32 flags) {
    uint8_t *seen = plain(FLAGS, 2);
    uint16_t v;
    out();
    bus.store16(cpu, 0x04000208, 1, 0);
    in();
    memcpy(&v, seen, 2);
    if (clear) { v &= ~flags; memcpy(seen, &v, 2); }
    for (;;) {
        memcpy(&v, seen, 2);
        if (v & flags) { v &= ~flags; memcpy(seen, &v, 2); return; }
        halt();
        spend(60);
    }
}

void port_swi(int number, u64 *r) {
    u32 a[4];
    for (int i = 0; i < 4; i++) a[i] = to_bus((u32)r[i]);
    switch (number) {
    case 0x00:
#ifdef PORT_WINDOW
        execv(arguments[0], arguments); /* its variables and the hardware start over, the save stays */
#endif
        printf("error the game restarted itself (SoftReset), which only the window does (frame %u)\n", frames);
        finish(3);
    case 0x02: case 0x03: halt(); return;
    case 0x04: interrupt_wait((u32)r[0], (u32)r[1]); return;
    case 0x05: interrupt_wait(1, 1); return;
    case 0x0B: case 0x0C: out(); cpu_set(a[0], a[1], (u32)r[2], number == 0x0C); return;
    }
    out();
    for (int i = 0; i < 4; i++) cpu->gprs[i] = number >= 0x06 && number <= 0x0A ? (int32_t)r[i] : (int32_t)a[i];
    GBASwi16(cpu, number);
    if (number >= 0x06 && number <= 0x0A) cpu->cycles += gba->biosStall;
    cpu->cpsr.i = 1;
    for (int i = 0; i < 4; i++) r[i] = on_bus((u32)cpu->gprs[i]) && number > 0x0A ? r[i] : (u32)cpu->gprs[i];
    if (number == 0x01) /* the variables the port moved are RAM too */
        for (u32 i = 0; i < port_moved_count; i++)
            if ((port_moved[i].address >> 24 == 2 && (u32)r[0] & 1) || (port_moved[i].address >> 24 == 3 && (u32)r[0] & 2))
                memset(port_moved[i].here, 0, (size_t)port_moved[i].count * port_moved[i].size);
    events();
    in();
}

/* The cartridge's EEPROM, a block of eight bytes at a time, asked as a game's DMA asks the chip: a bit each time, with how many
   are left (GBATEK, "GBA Cart Backup EEPROM"). mGBA's chip then answers, and makes the save's file longer when a block is past
   the small chip's 512 bytes. A block's bits go most significant first, from the last halfword of the game's buffer to its first. */
enum { ADDRESS_BITS = 14 };

static void eeprom_ask(u32 command, u32 block, u32 after) {
    struct GBASavedata *save = &gba->memory.savedata;
    u32 left = 2 + ADDRESS_BITS + after;
    if (save->type != SAVEDATA_EEPROM && save->type != SAVEDATA_EEPROM512) GBASavedataInitEEPROM(save);
    for (int i = 1; i >= 0; i--) GBASavedataWriteEEPROM(save, command >> i & 1, left--);
    for (int i = ADDRESS_BITS - 1; i >= 0; i--) GBASavedataWriteEEPROM(save, (block & 0x3FF) >> i & 1, left--);
}

static void eeprom_get(u32 block, uint16_t *out) {
    struct GBASavedata *save = &gba->memory.savedata;
    eeprom_ask(3, block, 1);
    GBASavedataWriteEEPROM(save, 0, 1);
    for (int i = 0; i < 4; i++) GBASavedataReadEEPROM(save); /* four bits that say nothing */
    memset(out, 0, 8);
    for (int i = 0; i < 64; i++) out[3 - i / 16] |= (GBASavedataReadEEPROM(save) & 1) << (15 - i % 16);
}

u64 port_rt_eeprom_read(u64 *r) {
    uint16_t held[4];
    eeprom_get((u32)r[0], held);
    port_copy(r[1], (u64)(uintptr_t)held, 8);
    return 0;
}
u64 port_rt_eeprom_write(u64 *r) {
    uint16_t given[4];
    port_copy((u64)(uintptr_t)given, r[1], 8);
    eeprom_ask(2, (u32)r[0], 65);
    for (int i = 0; i < 64; i++) GBASavedataWriteEEPROM(&gba->memory.savedata, given[3 - i / 16] >> (15 - i % 16) & 1, 65 - i);
    GBASavedataWriteEEPROM(&gba->memory.savedata, 0, 1);
    return 0;
}
u64 port_rt_eeprom_verify(u64 *r) {
    uint16_t held[4], given[4];
    eeprom_get((u32)r[0], held);
    port_copy((u64)(uintptr_t)given, r[1], 8);
    return memcmp(held, given, 8) ? 0x8000 : 0;
}

/* What the start-up code's interrupt handler does (dispatch.py read it): the most urgent one pending is acknowledged, noted for
   the BIOS where the handler does that, and the function its table holds is called. */
void port_dispatch(void) {
    u32 pending = gba->memory.io[REG_IE >> 1] & gba->memory.io[REG_IF >> 1];
    for (u32 i = 0; i < port_irqs.count; i++) {
        u32 s = port_irqs.order[i];
        if (!(pending >> s & 1)) continue;
        u32 handled = port_irqs.clears_all ? pending : 1u << s;
        port_store(0x04000202, handled, 2);
        if (port_irqs.note[s]) port_store(FLAGS, port_load(FLAGS, 2) | handled, 2);
        if (port_irqs.slot[s]) {
            u32 to = (u32)port_load(relocated(port_irqs.slot[s]), 4);
            if (to) ((void (*)(void))port_code(to))();
        }
        return;
    }
}

u64 port_rt___divsi3(u64 *r) { int32_t a = (int32_t)r[0], b = (int32_t)r[1]; return !b ? 0 : b == -1 ? (u32)-(u32)a : (u32)(a / b); }
u64 port_rt___modsi3(u64 *r) { int32_t a = (int32_t)r[0], b = (int32_t)r[1]; return !b || b == -1 ? 0 : (u32)(a % b); }
u64 port_rt___udivsi3(u64 *r) { return (u32)r[1] ? (u32)r[0] / (u32)r[1] : 0; }
u64 port_rt___umodsi3(u64 *r) { return (u32)r[1] ? (u32)r[0] % (u32)r[1] : 0; }
static uint8_t byte_at(u64 a) { uint8_t *p = memory(a, 1); return p ? *p : (uint8_t)port_load((u32)a, 1); }
u64 port_rt_memcpy(u64 *r) { port_copy(r[0], r[1], (u32)r[2]); return r[0]; }
u64 port_rt_memmove(u64 *r) {
    if (r[0] > r[1] && r[0] < r[1] + (u32)r[2] && !memory(r[0], (u32)r[2])) {
        for (u32 i = (u32)r[2]; i--;) one(r[0] + i, r[1] + i, 1);
        return r[0];
    }
    return port_rt_memcpy(r);
}
u64 port_rt_memset(u64 *r) { port_fill(r[0], (u32)r[1] & 0xFF, (u32)r[2]); return r[0]; }
u64 port_rt_memcmp(u64 *r) {
    for (u32 i = 0; i < (u32)r[2]; i++) { int d = byte_at(r[0] + i) - byte_at(r[1] + i); if (d) return (u32)d; }
    return 0;
}
u64 port_rt_strlen(u64 *r) { u32 n = 0; while (byte_at(r[0] + n)) n++; return n; }
u64 port_rt_strcpy(u64 *r) { u64 s[4] = {r[1]}; port_copy(r[0], r[1], port_rt_strlen(s) + 1); return r[0]; }
u64 port_rt_strcat(u64 *r) { u64 s[4] = {r[0] + port_rt_strlen(r), r[1]}; port_rt_strcpy(s); return r[0]; }
u64 port_rt_strcmp(u64 *r) {
    for (u64 i = 0;; i++) { int a = byte_at(r[0] + i), b = byte_at(r[1] + i); if (a != b || !a) return (u32)(a - b); }
}

/* ------------------------------------------------------------------ frames: buttons, picture, sound, dumps */

static u32 scripted(void) {
    static const char *names[] = {"A", "B", "SELECT", "START", "RIGHT", "LEFT", "UP", "DOWN", "R", "L"};
    const char *p = inputs;
    u32 keys = 0;
    while (p && *p) {
        char *end;
        unsigned long at = strtoul(p, &end, 10);
        if (*end != ':') break;
        u32 bits = 0;
        for (p = end + 1; *p && *p != ',';) {
            size_t n = strcspn(p, "+,");
            for (int i = 0; i < 10; i++) if (strlen(names[i]) == n && !strncasecmp(p, names[i], n)) bits |= 1u << i;
            p += n;
            if (*p == '+') p++;
        }
        if (at <= frames) keys = bits;
        if (*p == ',') p++;
    }
    return keys;
}

static void words_of(FILE *f, u32 base, u32 size) {
    for (u32 o = 0; o < size; o += 2) { uint16_t v = core->rawRead16(core, base + o, -1); fwrite(&v, 2, 1, f); }
}

static void write_wanted(const char *path, int picture) {
    FILE *f = fopen(path, "wb");
    if (!f) { printf("error can't write %s\n", path); return; }
    if (picture) {
        for (int y = 0; y < HEIGHT; y++) for (int x = 0; x < WIDTH; x++) {
            u32 c = video[y * 256 + x];
            uint16_t v = (c >> 3 & 31) | (c >> 11 & 31) << 5 | (c >> 19 & 31) << 10;
            fwrite(&v, 2, 1, f);
        }
    } else {
        static uint8_t ewram[0x40000], iwram[0x8000];
        console_memory(ewram, iwram);
        fwrite(ewram, 1, sizeof ewram, f);
        fwrite(iwram, 1, sizeof iwram, f);
        words_of(f, 0x04000000, 0x400);
        fwrite(gba->video.palette, 1, 0x400, f);
        fwrite(gba->video.vram, 1, 0x18000, f);
        fwrite(gba->video.oam.raw, 1, 0x400, f);
    }
    fclose(f);
}

static void begin_frame(void) {
#ifdef PORT_WINDOW
    core->setKeys(core, port_buttons);
#else
    core->setKeys(core, scripted());
#endif
}

static void frame_ended(void *context) {
    (void)context;
    static int16_t samples[2 * 4096];
    struct blip_t *left = core->getAudioChannel(core, 0), *right = core->getAudioChannel(core, 1);
    int n = blip_samples_avail(left);
    if (n > 4096) n = 4096;
    blip_read_samples(left, samples, n, 1);
    blip_read_samples(right, samples + 1, n, 1);
    frames++;
#ifdef PORT_WINDOW
    port_window_picture(video, 256);
    port_window_sound(samples, n);
#else
    if (audio_file) fwrite(samples, 4, n, audio_file);
    for (int i = 0; i < wanted_count; i++) if (wanted[i].frame == frames) write_wanted(wanted[i].path, wanted[i].picture);
    if (frames >= limit) {
        printf("stopped %u\n", frames);
        finish(0);
    }
#endif
    begin_frame();
}

/* ------------------------------------------------------------------ starting */

static void quiet(struct mLogger *logger, int category, enum mLogLevel level, const char *format, va_list args) {
    (void)logger; (void)category; (void)level; (void)format; (void)args;
}
static struct mLogger logger = {.log = quiet};

static int fail(const char *format, ...) {
    va_list args;
    va_start(args, format);
    printf("error ");
    vprintf(format, args);
    printf("\n");
    va_end(args);
    fflush(stdout);
    return 1;
}

static const struct mach_header_64 *image(void) { return (const struct mach_header_64 *)_dyld_get_image_header(0); }

/* The game's own data and stack: one block whose addresses' low halves no console address has. */
static int find_window(void) {
    unsigned long size = 0;
    uint8_t *at = getsegmentdata(image(), "__GDATA", &size);
    u64 start = (u64)(uintptr_t)at;
    if (!at || size > 0x0C000000 || start >> 32 != (start + size) >> 32 || (u32)start < 0x10000000)
        return fail("macOS placed the program where its addresses can't be told from the console's (%llx, %lx bytes): start it again.", start, size);
    port_base = start, port_low = (u32)start, port_size = (u32)size;
    return 0;
}

/* What the console's start-up code, which is assembly, leaves in RAM (pipeline.py, start_records). */
static int start_memory(const char *program) {
    char path[4096];
    snprintf(path, sizeof path, "%s", program);
    char *slash = strrchr(path, '/');
    snprintf(slash ? slash + 1 : path, 16, "start.bin");
    FILE *f = fopen(path, "rb");
    if (!f) return fail("%s is missing: build the port again.", path);
    u32 record[4];
    while (fread(record, 4, 4, f) == 4) {
        uint8_t *to = record[0] < 2 ? plain(record[1], record[2]) : NULL, *from = record[0] == 0 ? plain(0x08000000 + record[3], record[2]) : NULL;
        if (record[0] == 2) bus.store16(cpu, record[1], (int16_t)record[2], 0);
        else if (!to || (record[0] == 0 && !from)) { fclose(f); return fail("start.bin doesn't fit this ROM: build the port again."); }
        else if (record[0] == 0) memcpy(to, from, record[2]);
        else if (fread(to, 1, record[2], f) != record[2]) break;
    }
    fclose(f);
    return 0;
}

static void *run_game(void *context) {
    (void)context;
    watch_crashes();
    in();
    begin_frame();
    port_main();
    printf("error the game's main function returned (frame %u)\n", frames);
    finish(3);
    return NULL;
}

int main(int argc, char **argv) {
    const char *rom = NULL, *save = NULL;
    setvbuf(stdout, NULL, _IOLBF, 0);
    limit = 60;
    arguments = argv;
    for (int i = 1; i < argc; i++) {
        char *end, *value = i + 1 < argc ? argv[i + 1] : NULL;
        if (strncmp(argv[i], "--", 2)) { rom = argv[i]; continue; }
        if (!value) return fail("%s needs a value", argv[i]);
        i++;
        if (!strcmp(argv[i - 1], "--save")) save = value;
        else if (!strcmp(argv[i - 1], "--frames")) limit = strtoul(value, NULL, 10);
        else if (!strcmp(argv[i - 1], "--input")) inputs = value;
        else if (!strcmp(argv[i - 1], "--audio")) audio_path = value;
        else if (!strcmp(argv[i - 1], "--survey")) survey = strtoul(value, NULL, 10);
        else if (!strcmp(argv[i - 1], "--dump") || !strcmp(argv[i - 1], "--picture")) {
            u32 frame = strtoul(value, &end, 10);
            if (*end != ':' || wanted_count == 256) return fail("%s takes FRAME:FILE", argv[i - 1]);
            wanted[wanted_count].frame = frame, wanted[wanted_count].path = end + 1;
            wanted[wanted_count++].picture = !strcmp(argv[i - 1], "--picture");
        } else return fail("no option %s", argv[i - 1]);
    }
    if (!rom) return fail("usage: game ROM [--save FILE] [--frames N] [--input SCRIPT] [--dump FRAME:FILE] [--picture FRAME:FILE] [--audio FILE]");
    mLogSetDefaultLogger(&logger);
    if (find_window()) return 1;
    struct VFile *file = VFileOpen(rom, O_RDONLY);
    if (!file) return fail("can't open %s", rom);
    core = mCoreFindVF(file);
    if (!core || !core->init(core)) return fail("%s isn't a Game Boy Advance ROM", rom);
    mCoreInitConfig(core, NULL);
    core->opts.skipBios = true;
    core->opts.useBios = false;
    core->setVideoBuffer(core, video, 256);
    core->setAudioBufferSize(core, 4096);
    if (!core->loadROM(core, file)) return fail("can't load %s", rom);
    if (save) {
        struct VFile *kept = VFileOpen(save, O_CREAT | O_RDWR);
        if (!kept || !core->loadSave(core, kept)) return fail("can't open the save %s", save);
    }
    if (audio_path && !(audio_file = fopen(audio_path, "wb"))) return fail("can't write %s", audio_path);
#ifndef PORT_WINDOW
    core->rtc.override = RTC_FAKE_EPOCH; /* a game with a clock reads the same time every run */
    core->rtc.value = 946684800000LL;
#endif
    core->reset(core);
    gba = core->board;
    cpu = core->cpu;
    if (gba->romCrc32 != port_rom_crc) return fail("%s isn't the ROM this port was built from", rom);
    for (int i = 0; i < 2; i++) blip_set_rates(core->getAudioChannel(core, i), core->frequency(core), RATE);
    cpu->cpsr.i = 1; /* the interrupts are ours to take */
    bus = cpu->memory;
    cpu->memory.load32 = bus_load32, cpu->memory.load16 = bus_load16, cpu->memory.load8 = bus_load8;
    cpu->memory.store32 = bus_store32, cpu->memory.store16 = bus_store16, cpu->memory.store8 = bus_store8;
    struct mCoreCallbacks callbacks = {.videoFrameEnded = frame_ended};
    core->addCoreCallbacks(core, &callbacks);
    if (start_memory(argv[0])) return 1;
    fill_moved();

    pthread_t game;
    pthread_attr_t how;
    pthread_attr_init(&how);
    if (pthread_attr_setstack(&how, stack, STACK) || pthread_create(&game, &how, run_game, NULL)) return fail("can't start the game's thread");
    printf("STATUS playing\n");
#ifdef PORT_WINDOW
    int status = port_window(core->dirs.baseName[0] ? core->dirs.baseName : "Game");
    finish(status);
#endif
    pthread_join(game, NULL);
    return 0;
}
