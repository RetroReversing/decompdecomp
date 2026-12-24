/* The matched C of a Game Boy Advance game inside gba-recomp's machine (consoles/gba/matched).

   gba-recomp plays a game with a library of translated blocks: a table of {address, function}, the function given the
   machine and what it may ask of it (RtApi, gba-core's capi.rs). This library's blocks are the project's matched
   functions, compiled from their C. The machine looks an address up before it runs an instruction there, so the ROM's
   own code reaches a matched function by calling it as it always did; everything not in the table the machine interprets
   from the user's ROM. Memory, video, sound, DMA, timers, interrupts and saves are the machine's.

   A C function can't return to the machine in the middle, and has to: to run a function that has no C, to take an interrupt
   while it waits for one, at the end of a frame. So each C function the machine enters runs on a stack of its own (a fiber).
   To leave, it sets the ARM's registers, says which address runs next and switches back; its own next address is one
   nothing else uses (RESUME + 4 * fiber), which is in the table too and switches to it again. The ROM's code returns
   there because it is in the link register, an interrupt because it is what was interrupted.

   The C's own stack is the game's (locals in IWRAM, at the ARM's stack pointer): a function without C, or the DMA, may
   be given their address.

   Settings, from the environment (matched/__init__.py): DECOMP_GBA_ORIGINAL, addresses to run as the ROM's own code;
   DECOMP_GBA_ONLY, the one address to run from C (the behaviour check, so what differs is that function's);
   DECOMP_GBA_COUNTS, the file the calls of each function are written to at the end; DECOMP_GBA_RECORD, an address whose every
   call goes by the machine, so the headless program sees it. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "game.h"

typedef struct {
    uint32_t (*interp_one)(void *);
    uint32_t (*read8)(void *, uint32_t);
    uint32_t (*read16)(void *, uint32_t);
    uint32_t (*read32)(void *, uint32_t);
    void (*write8)(void *, uint32_t, uint32_t);
    void (*write16)(void *, uint32_t, uint32_t);
    void (*write32)(void *, uint32_t, uint32_t);
    void (*tick)(void *, uint32_t);
    uint32_t (*guard)(void *, uint32_t, uint32_t, uint64_t);
    uint32_t (*chain_gate)(void *);
} RtApi;
typedef uint32_t (*Block)(const RtApi *, void *);
typedef struct { uint32_t key; Block fn; } RcgBlock;
#ifdef DECOMP_ROM_BLOCKS
/* The ROM's own code translated by gba-recomp (rom_code.py): derived from the user's ROM, so only ever in their own build */
extern const RcgBlock rom_blocks[];
extern const uint64_t rom_block_count;
#else
#define DECOMP_ROM_BLOCKS 0
static const RcgBlock rom_blocks[1];
static const uint64_t rom_block_count = 0;
#endif

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

/* length and hash: the ROM's code of a function that runs from RAM, checked there before its C stands in for it, since
   another function may be loaded at the same address (0: it's in the ROM, always there) */
typedef struct { uint32_t key, length; uint64_t hash; const char *name; void (*body)(w2c_game *); } Function;
static const Function functions[] = {
#include "functions.inc"
};
#define COUNT ((int)(sizeof functions / sizeof *functions))
/* every other function of the game (and the matched ones too, for when they're switched off): counted as the ROM's code
   runs it, to say what a game still needs from the ROM. RAM ones are told apart by their code, as above */
typedef struct { uint32_t key, length; uint64_t hash; const char *name; } Rest;
static const Rest rest[] = {
#include "rest.inc"
    {0, 0, 0, 0}
};
#define REST ((int)(sizeof rest / sizeof *rest) - 1)
static uint64_t ran[REST + 1];
static uint64_t counts[COUNT];
static uint8_t off[COUNT];

#define FIBERS 64
#define FIBER_STACK (512 << 10)
#define RESUME 0x0F000000u /* the last mirror of the save memory: never code, and not a key gba-recomp makes a table for */
#define THUMB 0x20u
#define SP cpu[13]
#define LR cpu[14]
#define PC cpu[15]
#define CPSR cpu[16]

static const RtApi *api;
static void *machine;
static uint32_t *cpu; /* r0-r15, then CPSR (the layout capi.rs promises) */
static w2c_game game;
static wasm_rt_memory_t memory;
static uint32_t *stack_pointer; /* the C's: a global of its module */

typedef struct { void *sp; void *stack; enum { FREE, RUNNING, WAITING } state; int function; uint64_t since; } Fiber;
static Fiber fibers[FIBERS];
static Fiber *current;
static uint64_t started;
static uint32_t next_key;

static void die(const char *what) {
    fprintf(stderr, "decompdecomp: %s (in %s)\n", what, current ? functions[current->function].name : "the machine");
    fflush(NULL);
    exit(70);
}

/* ---- switching stacks ---- */

#ifdef _WIN32
#include <windows.h>
static void *machine_stack;
static void swap_to(void **from, void *to) { *from = GetCurrentFiber(); SwitchToFiber(to); }
static void fiber_main(void);
static void CALLBACK fiber_start(void *unused) { (void)unused; fiber_main(); }
static void make_stack(Fiber *f) { if (f->stack) DeleteFiber(f->stack); f->sp = f->stack = CreateFiber(FIBER_STACK, fiber_start, NULL); }
static void before_switch(void) { if (!IsThreadAFiber()) ConvertThreadToFiber(NULL); }
#else
static void *machine_stack;
static void fiber_main(void) __attribute__((noreturn));
void gba_swap_stacks(void **from, void *to);
#ifdef __APPLE__
#define SYMBOL(x) "_" #x
#else
#define SYMBOL(x) #x
#endif
#if defined(__aarch64__)
__asm__(".text\n.p2align 2\n.globl " SYMBOL(gba_swap_stacks) "\n" SYMBOL(gba_swap_stacks) ":\n"
        "sub sp, sp, #160\nstp x19, x20, [sp]\nstp x21, x22, [sp, #16]\nstp x23, x24, [sp, #32]\nstp x25, x26, [sp, #48]\n"
        "stp x27, x28, [sp, #64]\nstp x29, x30, [sp, #80]\nstp d8, d9, [sp, #96]\nstp d10, d11, [sp, #112]\n"
        "stp d12, d13, [sp, #128]\nstp d14, d15, [sp, #144]\nmov x9, sp\nstr x9, [x0]\nmov sp, x1\n"
        "ldp x19, x20, [sp]\nldp x21, x22, [sp, #16]\nldp x23, x24, [sp, #32]\nldp x25, x26, [sp, #48]\n"
        "ldp x27, x28, [sp, #64]\nldp x29, x30, [sp, #80]\nldp d8, d9, [sp, #96]\nldp d10, d11, [sp, #112]\n"
        "ldp d12, d13, [sp, #128]\nldp d14, d15, [sp, #144]\nadd sp, sp, #160\nret\n");
enum { SAVED = 160, RETURN_AT = 88 };
#elif defined(__x86_64__)
__asm__(".text\n.p2align 4\n.globl " SYMBOL(gba_swap_stacks) "\n" SYMBOL(gba_swap_stacks) ":\n"
        "pushq %rbp\npushq %rbx\npushq %r12\npushq %r13\npushq %r14\npushq %r15\nmovq %rsp, (%rdi)\nmovq %rsi, %rsp\n"
        "popq %r15\npopq %r14\npopq %r13\npopq %r12\npopq %rbx\npopq %rbp\nretq\n");
enum { SAVED = 64, RETURN_AT = 48 }; /* 6 registers, the address, and 8 so the stack is aligned as after a call */
#else
#error "the matched build switches stacks on 64-bit ARM and x86 only"
#endif
static void swap_to(void **from, void *to) { gba_swap_stacks(from, to); }
static void make_stack(Fiber *f) {
    if (!f->stack && !(f->stack = malloc(FIBER_STACK))) die("out of memory");
    char *top = (char *)(((uintptr_t)f->stack + FIBER_STACK) & ~(uintptr_t)15) - SAVED;
    memset(top, 0, SAVED);
    void (*start)(void) = fiber_main;
    memcpy(top + RETURN_AT, &start, sizeof start);
    f->sp = top;
}
static void before_switch(void) {}
#endif

/* Leave the C for the machine, which runs what `key` says next; returns when the machine reaches this fiber's address. */
static void leave(uint32_t key) {
    Fiber *self = current;
    uint32_t kept = *stack_pointer;
    PC = key & ~1u;
    CPSR = key & 1 ? CPSR | THUMB : CPSR & ~THUMB;
    next_key = key;
    self->state = WAITING;
    swap_to(&self->sp, machine_stack);
    self->state = RUNNING;
    *stack_pointer = kept;
}

static uint32_t here(void) { return RESUME + 4 * (uint32_t)(current - fibers); }

/* ---- what the C asks for (lower.py) ---- */

static uint32_t passed[64];

u32 w2c_gba_arg(struct w2c_gba *w, u32 slot) {
    (void)w;
    return slot < 4 ? cpu[slot] : api->read32(machine, SP + 4 * (slot - 4));
}

void w2c_gba_w(struct w2c_gba *w, u32 slot, u32 word) {
    (void)w;
    if (slot >= 64) die("a call passes more than 64 words");
    passed[slot] = word;
}

void w2c_gba_ret(struct w2c_gba *w, u64 value) {
    (void)w;
    cpu[0] = (uint32_t)value;
    cpu[1] = (uint32_t)(value >> 32);
}

/* The time a block of C takes, and where interrupts, the frame's end and a sleeping processor are noticed. */
void w2c_gba_tick(struct w2c_gba *w, u32 cycles) {
    (void)w;
    api->tick(machine, cycles);
    if (api->chain_gate(machine)) {
        SP = *stack_pointer; /* an interrupt handler may use the game's stack, below the C's locals */
        leave(here());
    }
}

#define SLOTS 65536 /* a power of two, well over twice any game's functions */
static uint16_t slots[SLOTS]; /* function + 1, by address */
static uint32_t recorded;

static uint32_t slot_of(uint32_t address) { return (address >> 1) * 2654435761u >> 16; }

/* The addresses counted: the functions of `rest` there, and the translated block standing there, if any. */
typedef struct { uint32_t key; int first; Block block; } Spot;
static Spot spots[SLOTS];
static int next_rest[REST + 1];

static Spot *spot(uint32_t key) {
    uint32_t s = slot_of(key & ~1u);
    while (spots[s].key && spots[s].key != key) s = (s + 1) & (SLOTS - 1);
    return &spots[s];
}

/* The function whose C runs at this address now; -1: the ROM's own code does. */
static int function_at(uint32_t key) {
    for (uint32_t s = slot_of(key & ~1u); slots[s]; s = (s + 1) & (SLOTS - 1)) {
        const Function *f = &functions[slots[s] - 1];
        /* several can share an address in RAM (overlays): the one whose code is there now */
        if (f->key == key && !off[slots[s] - 1] && (!f->length || api->guard(machine, key & ~1u, f->length, f->hash)))
            return slots[s] - 1;
    }
    return -1;
}

/* Run a matched function: its arguments are in the ARM's registers and stack, as its result will be. */
static void run_c(int function) {
    uint32_t outer = *stack_pointer, sp = SP;
    counts[function]++;
    *stack_pointer = sp & ~15u; /* the C's compiler counts on 16 bytes; the ARM's stack has 4 */
    functions[function].body(&game);
    *stack_pointer = outer;
    SP = sp;
}

u64 w2c_gba_call(struct w2c_gba *w, u32 address, u32 words) {
    uint32_t sp = *stack_pointer, top = words > 4 ? sp - 4 * (words - 4) : sp;
    (void)w;
    for (uint32_t i = 4; i < words; i++) api->write32(machine, top + 4 * (i - 4), passed[i]);
    for (uint32_t i = 0; i < words && i < 4; i++) cpu[i] = passed[i];
    SP = top;
    LR = here() | 1;
    int function = address == recorded ? -1 : function_at(address);
    if (function >= 0) {
#ifndef _WIN32
        if ((uintptr_t)&sp - (uintptr_t)current->stack < 32 << 10) die("the C calls itself too deep for its stack");
#endif
        run_c(function);
    } else leave(address);
    SP = *stack_pointer = sp;
    return cpu[0] | (uint64_t)cpu[1] << 32;
}

void w2c_gba_copy(struct w2c_gba *w, u32 to, u32 from, u32 size) {
    (void)w;
    if (to > from && to - from < size) while (size--) api->write8(machine, to + size, api->read8(machine, from + size));
    else {
        uint32_t i = 0;
        if (!((to | from) & 3)) for (; i + 4 <= size; i += 4) api->write32(machine, to + i, api->read32(machine, from + i));
        if (!((to | from) & 1)) for (; i + 2 <= size; i += 2) api->write16(machine, to + i, api->read16(machine, from + i));
        for (; i < size; i++) api->write8(machine, to + i, api->read8(machine, from + i));
    }
}

void w2c_gba_fill(struct w2c_gba *w, u32 to, u32 value, u32 size) {
    (void)w;
    value = (value & 0xFF) * 0x01010101u;
    uint32_t i = 0;
    if (!(to & 3)) for (; i + 4 <= size; i += 4) api->write32(machine, to + i, value);
    for (; i < size; i++) api->write8(machine, to + i, value);
}

/* Loads and stores of the C (pipeline.py points wasm2c's at these): the machine's bus, which has the registers' effects and the
   video memory's 8-bit writes. An address the ARM would round is rounded; a double's words are in agbcc's order. */
void gba_load(void *result, uint32_t address, unsigned size, int is_double) {
    if (size == 1) { uint8_t v = (uint8_t)api->read8(machine, address); memcpy(result, &v, 1); }
    else if (size == 2) { uint16_t v = (uint16_t)api->read16(machine, address & ~1u); memcpy(result, &v, 2); }
    else if (size == 4) { uint32_t v = api->read32(machine, address & ~3u); memcpy(result, &v, 4); }
    else { uint32_t v[2]; address &= ~3u; v[is_double] = api->read32(machine, address); v[!is_double] = api->read32(machine, address + 4); memcpy(result, v, 8); }
}

void gba_store(uint32_t address, const void *value, unsigned size, int is_double) {
    if (size == 1) { uint8_t v; memcpy(&v, value, 1); api->write8(machine, address, v); }
    else if (size == 2) { uint16_t v; memcpy(&v, value, 2); api->write16(machine, address & ~1u, v); }
    else if (size == 4) { uint32_t v; memcpy(&v, value, 4); api->write32(machine, address & ~3u, v); }
    else { uint32_t v[2]; address &= ~3u; memcpy(v, value, 8); api->write32(machine, address, v[is_double]); api->write32(machine, address + 4, v[!is_double]); }
}

void wasm_rt_trap(wasm_rt_trap_t trap) {
    (void)trap;
    die("the C reached code its compiler took for impossible");
    abort();
}

bool wasm_rt_is_initialized(void) { return true; }
wasm_rt_memory_t *w2c_env_memory(struct w2c_env *env) { (void)env; return &memory; }

/* ---- what the machine runs ---- */

static void fiber_main(void) {
    for (;;) {
        Fiber *self = current;
        uint32_t back = LR;
        run_c(self->function);
        PC = back & ~1u;
        CPSR = back & 1 ? CPSR | THUMB : CPSR & ~THUMB;
        next_key = back;
        self->state = FREE;
        swap_to(&self->sp, machine_stack);
    }
}

static uint32_t enter(Fiber *f) {
    before_switch();
    current = f;
    swap_to(&machine_stack, f->sp);
    current = NULL;
    return next_key;
}

static const char *counts_file;

static void write_counts(void) {
    FILE *out = counts_file && *counts_file ? fopen(counts_file, "w") : NULL;
    if (!out) return;
    for (int i = 0; i < COUNT; i++) fprintf(out, "%08x %llu %s\n", functions[i].key, (unsigned long long)counts[i], functions[i].name);
    fclose(out);
    char path[4096];
    if (snprintf(path, sizeof path, "%s.rom", counts_file) >= (int)sizeof path || !(out = fopen(path, "w"))) return;
    for (int i = 0; i < REST; i++) if (ran[i]) fprintf(out, "%08x %llu %s\n", rest[i].key, (unsigned long long)ran[i], rest[i].name);
    fclose(out);
}

/* Stop ends the game at once, so the counts are written as it plays */
static void write_counts_soon(void) {
    static time_t written;
    static uint32_t calls;
    if (counts_file && !(calls++ & 1023) && time(NULL) - written >= 5) written = time(NULL), write_counts();
}

/* The ROM's code at an address this library looks at: its translation, or one instruction of it. */
static uint32_t rom_code(const RtApi *a, void *m) {
    api = a, machine = m, cpu = m;
    uint32_t key = PC | (CPSR & THUMB ? 1 : 0);
    const Spot *at = spot(key);
    if (at->key == key)
        for (int i = at->first; i; i = next_rest[i - 1]) {
            const Rest *f = &rest[i - 1];
            if (f->length && !api->guard(machine, key & ~1u, f->length, f->hash)) continue;
            ran[i - 1]++;
            write_counts_soon();
            break;
        }
    return at->key == key && at->block ? at->block(a, m) : api->interp_one(machine);
}

static uint32_t run_function(const RtApi *a, void *m) {
    api = a, machine = m, cpu = m;
    int function = function_at(PC | (CPSR & THUMB ? 1 : 0));
    if (function < 0) return rom_code(a, m); /* other code is loaded there now */
    Fiber *f = NULL, *oldest = &fibers[0];
    for (int i = 0; i < FIBERS; i++) {
        if (fibers[i].state == FREE) { f = &fibers[i]; break; }
        if (fibers[i].since < oldest->since) oldest = &fibers[i];
    }
    if (!f) f = oldest; /* a function the game left for good (a restart, a longjmp) keeps its fiber waiting: the oldest goes */
    write_counts_soon();
    make_stack(f);
    f->state = RUNNING, f->function = function, f->since = ++started;
    return enter(f);
}

static uint32_t resume(const RtApi *a, void *m) {
    api = a, machine = m, cpu = m;
    Fiber *f = &fibers[(PC - RESUME) / 4];
    if (f->state != WAITING) die("the game returned into a function that had already ended");
    return enter(f);
}

EXPORT RcgBlock rcg_blocks[COUNT + 2 * FIBERS + DECOMP_ROM_BLOCKS + REST + 1];
EXPORT uint64_t rcg_block_count;

/* whether a function at this address runs from C */
static int covered(uint32_t key) {
    for (uint32_t s = slot_of(key & ~1u); slots[s]; s = (s + 1) & (SLOTS - 1))
        if (functions[slots[s] - 1].key == key && !off[slots[s] - 1]) return 1;
    return 0;
}

__attribute__((constructor)) static void load(void) {
    const char *names = getenv("DECOMP_GBA_ORIGINAL"), *record = getenv("DECOMP_GBA_RECORD"), *only = getenv("DECOMP_GBA_ONLY");
    int used = 0;
    counts_file = getenv("DECOMP_GBA_COUNTS");
    recorded = record ? (uint32_t)strtoul(record, NULL, 16) : 0;
    for (int i = 0; i < COUNT; i++) {
        uint32_t s = slot_of(functions[i].key & ~1u);
        while (slots[s]) s = (s + 1) & (SLOTS - 1);
        slots[s] = (uint16_t)(i + 1);
    }
    while (names && *names) {
        char *end;
        uint32_t address = (uint32_t)strtoul(names, &end, 16);
        if (end == names) break;
        for (int i = 0; i < COUNT; i++) if ((functions[i].key & ~1u) == (address & ~1u)) off[i] = 1;
        names = *end ? end + 1 : end;
    }
    if (only && *only) {
        uint32_t address = (uint32_t)strtoul(only, NULL, 16);
        for (int i = 0; i < COUNT; i++) if ((functions[i].key & ~1u) != (address & ~1u)) off[i] = 1;
    }
    for (int i = 0; i < COUNT; i++) {
        int listed = 0; /* overlays: one block answers for every function at the address */
        if (off[i]) continue;
        used++;
        for (int j = 0; j < i; j++) listed |= !off[j] && functions[j].key == functions[i].key;
        if (!listed) rcg_blocks[rcg_block_count++] = (RcgBlock){functions[i].key, run_function};
    }
    /* Without a counts file (an export) nothing is counted, and nothing stands where there is no C to stand */
    for (int i = REST - 1; counts_file && *counts_file && i >= 0; i--) {
        Spot *at = spot(rest[i].key);
        at->key = rest[i].key;
        next_rest[i] = at->first;
        at->first = i + 1;
    }
    /* The translated blocks stand in everywhere C doesn't: where a function runs from C, or is counted, its block waits
       at its spot */
    for (uint64_t b = 0; b < rom_block_count; b++) {
        uint32_t key = rom_blocks[b].key;
        Spot *at = spot(key);
        if (at->key == key || covered(key)) at->key = key, at->block = rom_blocks[b].fn;
        else rcg_blocks[rcg_block_count++] = rom_blocks[b];
    }
    for (int i = 0; counts_file && *counts_file && i < REST; i++) {
        const Spot *at = spot(rest[i].key);
        if (at->first == i + 1 && !covered(rest[i].key)) rcg_blocks[rcg_block_count++] = (RcgBlock){rest[i].key, rom_code};
    }
    for (uint32_t i = 0; i < 2 * FIBERS; i++) rcg_blocks[rcg_block_count++] = (RcgBlock){RESUME + 4 * (i / 2) + (i & 1), resume};
    memory.size = 1ull << 32;
    wasm2c_game_instantiate(&game, NULL, NULL);
    stack_pointer = w2c_game_0x5F_stack_pointer(&game);
    atexit(write_counts);
    fprintf(stderr, "decompdecomp: %d functions run from the project's C\n", used);
    fflush(stderr);
}
