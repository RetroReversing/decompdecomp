/* decompdecomp's frontend for the GBA reference emulator (consoles/gba/emulator): mGBA's core (MPL-2.0), run
   headless with its HLE BIOS, told what to do by the environment and reporting one line per event on stdout.
   mGBA's own debugger isn't built: breakpoints are a bitmap the step loop looks in before each instruction, and
   write watchpoints wrap the CPU's store functions, which the DMA channels and the HLE BIOS use too.

   EMU_VIS      frames (vblanks since reset) to run
   EMU_INPUT    "vi:BUTTON+BUTTON,vi:..." (A B SELECT START RIGHT LEFT UP DOWN R L); the last entry at or before
                the frame wins, an empty one releases all
   EMU_DUMP     newline-separated "vi:path": memory when frame vi is done (see dump())
   EMU_PICTURE  newline-separated "vi:path": frame vi as 240x160 15-bit little-endian, red in the low bits
   EMU_WATCH    "addr:len,..." (hex): writes to these
   EMU_BREAK_FILE  a file of "addr,addr,..." (hex): execution reaching these
   EMU_FIRST    each break is reported once, then off; EMU_SCENES "vi,vi": on again at these frames
   EMU_MAX      hits reported at most; EMU_FROM: report from this frame on
   EMU_RECORD   "folder:n": at the first n hits of each execution breakpoint (from EMU_FROM), the state the call
                starts from: folder/ADDRESS_N.state ("pc r0 ... r14 cpsr frame", hex, then the ROM's path) and
                ADDRESS_N.mem (as a dump). The run stops when every breakpoint has its n.
   EMU_RECORD_PENDING  wait before recording while this many .mem files are in the folder (the caller takes and
                deletes them as it goes)
   EMU_PATCH    "addr:word,...": words held in memory (ROM once, RAM again at every frame)
   EMU_WRITES   "vi:addr:size:value,...": written once, at that frame
   EMU_AUDIO    the sound, a record a frame: three little-endian words (frame, sample rate, bytes) and that many bytes
                of 16-bit stereo, as port/sound_compare.py reads
   EMU_ADDRESSES  report each word of the ROM the run used as an address (addresses.h)
   EMU_SAVE     the save file (created when missing); without it the save is in memory and lost

   Output: "watch|break vi pc lr r0 r1 r2 r3 r0 thumb via addr value w0 w1 w2 w3" (hex but vi; via 0 CPU, 1 DMA,
   2 a BIOS routine, whose pc is the SWI that called it; a watch's last field is the bytes stored), "dumped vi path", "pictured vi path",
   "address vi origin value used pc code", "copy vi source destination bytes",
   "recorded vi n path" (the two files at path.state and path.mem), "stopped vi",
   "frame vi" (every 60th, so a run cut short says how far it got), "error text". */
#include <mgba/core/blip_buf.h>
#include <mgba/core/core.h>
#include <mgba/core/interface.h>
#include <mgba/core/log.h>
#include <mgba/internal/arm/arm.h>
#include <mgba/internal/gba/gba.h>
#include <mgba/internal/gba/memory.h>
#include <mgba-util/vfs.h>

#include <dirent.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define WIDTH 240
#define HEIGHT 160

static struct mCore *core;
static struct GBA *gba;
static struct ARMCore *cpu;
static color_t video[256 * HEIGHT];
static unsigned frames, limit, max_hits, report_from, hits, errors;

/* ------------------------------------------------------------------ addresses */

/* One address for each byte: the mirrors of EWRAM, IWRAM, VRAM, palette, OAM and ROM folded onto the first copy. */
static uint32_t canonical(uint32_t a) {
    switch (a >> 24) {
    case 0x02: return 0x02000000 | (a & 0x3FFFF);
    case 0x03: return 0x03000000 | (a & 0x7FFF);
    case 0x05: return 0x05000000 | (a & 0x3FF);
    case 0x06: { uint32_t o = a & 0x1FFFF; return 0x06000000 | (o >= 0x18000 ? o - 0x8000 : o); }
    case 0x07: return 0x07000000 | (a & 0x3FF);
    case 0x08: case 0x09: case 0x0A: case 0x0B: case 0x0C: case 0x0D: return 0x08000000 | (a & 0x01FFFFFF);
    default: return a;
    }
}

/* ------------------------------------------------------------------ breakpoints: a bit for each halfword */

enum { MAPS = 4 };
static const uint32_t map_base[MAPS] = {0x00000000, 0x02000000, 0x03000000, 0x08000000};
static const uint32_t map_size[MAPS] = {0x4000, 0x40000, 0x8000, 0x02000000};
static uint8_t *bits_set[MAPS], *bits_on[MAPS];
static unsigned breaks, first_only;

static int map_of(uint32_t a, uint32_t *halfword) {
    for (int i = 0; i < MAPS; i++) {
        if (a - map_base[i] < map_size[i]) {
            *halfword = (a - map_base[i]) >> 1;
            return i;
        }
    }
    return -1;
}

/* for EMU_RECORD: how many calls of each breakpoint are still to record (sorted by address) */
static struct Wanted { uint32_t address; unsigned long taken; } *wanted;
static size_t n_wanted, cap_wanted, recording_left;
static unsigned long record_most;
static const char *rom_path;

static void add_break(uint32_t address) {
    uint32_t h;
    int m = map_of(canonical(address & ~1u), &h);
    if (m < 0) return;
    if (n_wanted == cap_wanted) {
        cap_wanted = cap_wanted ? 2 * cap_wanted : 256;
        wanted = realloc(wanted, cap_wanted * sizeof *wanted);
    }
    wanted[n_wanted].address = canonical(address & ~1u);
    wanted[n_wanted++].taken = 0;
    if (!bits_set[m]) {
        bits_set[m] = calloc(map_size[m] >> 4, 1);
        bits_on[m] = calloc(map_size[m] >> 4, 1);
    }
    bits_set[m][h >> 3] |= 1 << (h & 7);
    bits_on[m][h >> 3] |= 1 << (h & 7);
    breaks++;
}

/* ------------------------------------------------------------------ reporting */

static int readable(uint32_t a) {
    unsigned region = a >> 24;
    return region == 2 || region == 3 || (region >= 5 && region <= 13);
}

static void report(const char *kind, uint32_t pc, int thumb, int via, uint32_t address, uint32_t value, int width) {
    if (frames < report_from || hits >= max_hits) return;
    hits++;
    uint32_t words[4] = {0, 0, 0, 0};
    uint32_t r0 = cpu->gprs[0];
    if (kind[0] == 'b' && readable(r0))
        for (int i = 0; i < 4; i++) words[i] = core->rawRead32(core, (r0 & ~3u) + 4 * i, -1);
    printf("%s %u %X %X %X %X %X %X %X %d %d %X %X %X %X %X %X %d\n", kind, frames, pc, (uint32_t)cpu->gprs[14],
           r0, (uint32_t)cpu->gprs[1], (uint32_t)cpu->gprs[2], (uint32_t)cpu->gprs[3], r0, thumb, via, address,
           value, words[0], words[1], words[2], words[3], width);
}

/* ------------------------------------------------------------------ watchpoints */

static struct { uint32_t start, end; } watches[64];
static int n_watches;
static struct ARMMemory original;

static void watched(uint32_t address, uint32_t value, int width) {
    uint32_t a = canonical(address & ~(uint32_t)(width - 1));
    for (int i = 0; i < n_watches; i++) {
        if (a < watches[i].end && a + width > watches[i].start) {
            int thumb = cpu->executionMode == MODE_THUMB;
            int size = thumb ? 2 : 4;
            uint32_t pc = (uint32_t)cpu->gprs[15] - 2 * size; /* the instruction storing (or last run, for DMA) */
            int via = gba->performingDMA ? 1 : 0;
            if (!via && pc < 0x4000) { /* a BIOS routine: say which SWI called it */
                uint32_t back = cpu->cpsr.priv == MODE_SUPERVISOR ? (uint32_t)cpu->gprs[14]
                                                                  : (uint32_t)cpu->bankedRegisters[BANK_SUPERVISOR][1];
                uint32_t spsr = cpu->cpsr.priv == MODE_SUPERVISOR ? (uint32_t)cpu->spsr.packed
                                                                  : cpu->bankedSPSRs[BANK_SUPERVISOR];
                thumb = (spsr >> 5) & 1;
                pc = back - (thumb ? 2 : 4);
                via = 2;
            }
            report("watch", pc, thumb, via, address, value, width);
            return;
        }
    }
}

#include "addresses.h"

static void store32(struct ARMCore *c, uint32_t address, int32_t value, int *cycles) {
    watched(address, value, 4);
    if (tracing) dma_store32(address, value);
    original.store32(c, address, value, cycles);
}
static void store16(struct ARMCore *c, uint32_t address, int16_t value, int *cycles) {
    watched(address, (uint16_t)value, 2);
    original.store16(c, address, value, cycles);
}
static void store8(struct ARMCore *c, uint32_t address, int8_t value, int *cycles) {
    watched(address, (uint8_t)value, 1);
    original.store8(c, address, value, cycles);
}
static uint32_t store_multiple(struct ARMCore *c, uint32_t address, int mask, enum LSMDirection direction, int *cycles) {
    int count = 0;
    for (int i = 0; i < 16; i++) count += (mask >> i) & 1;
    if (!count) count = 16;
    uint32_t base = address;
    if (direction & LSM_D) base -= (count << 2) - 4;
    if (direction & LSM_B) base += (direction & LSM_D) ? -4 : 4;
    int reg = 0;
    for (int i = 0; i < count; i++) {
        while (reg < 16 && !(mask & (1 << reg))) reg++;
        watched(base + 4 * i, reg < 16 ? (uint32_t)c->gprs[reg++] : 0, 4);
    }
    return original.storeMultiple(c, address, mask, direction, cycles);
}

/* ------------------------------------------------------------------ memory dumps and pictures */

static void put_words(FILE *out, uint32_t base, uint32_t size) {
    for (uint32_t o = 0; o < size; o += 2) {
        uint16_t v = core->rawRead16(core, base + o, -1);
        fputc(v & 0xFF, out);
        fputc(v >> 8, out);
    }
}

/* EWRAM, IWRAM, I/O registers, palette, VRAM, OAM, in that order (the package's REGIONS). */
static int dump_to(const char *path) {
    FILE *out = fopen(path, "wb");
    if (!out) { printf("error could not write %s\n", path); return 0; }
    fwrite(gba->memory.wram, 1, 0x40000, out);
    fwrite(gba->memory.iwram, 1, 0x8000, out);
    put_words(out, 0x04000000, 0x400);
    fwrite(gba->video.palette, 1, 0x400, out);
    fwrite(gba->video.vram, 1, 0x18000, out);
    fwrite(gba->video.oam.raw, 1, 0x400, out);
    fclose(out);
    return 1;
}

static void dump(const char *path) {
    if (dump_to(path)) printf("dumped %u %s\n", frames, path);
}

static void picture(const char *path) {
    FILE *out = fopen(path, "wb");
    if (!out) { printf("error could not write %s\n", path); return; }
    for (int y = 0; y < HEIGHT; y++) {
        for (int x = 0; x < WIDTH; x++) {
            uint32_t c = video[y * 256 + x]; /* 8 bits a channel, red lowest */
            uint16_t v = ((c >> 3) & 0x1F) | (((c >> 11) & 0x1F) << 5) | (((c >> 19) & 0x1F) << 10);
            fputc(v & 0xFF, out);
            fputc(v >> 8, out);
        }
    }
    fclose(out);
    printf("pictured %u %s\n", frames, path);
}

static int by_address(const void *a, const void *b) {
    uint32_t x = *(const uint32_t *)a, y = *(const uint32_t *)b;
    return x < y ? -1 : x > y;
}

/* EMU_RECORD: the state a call starts from, for running the same call elsewhere (app/behaviour.py). Returns 1 when
   this breakpoint has all its calls. */
static int record(uint32_t pc) {
    uint32_t key = canonical(pc);
    struct Wanted *w = bsearch(&key, wanted, n_wanted, sizeof *wanted, by_address);
    if (!w || w->taken >= record_most) return 1;
    const char *spec = getenv("EMU_RECORD"), *colon = strrchr(spec, ':');
    char dir[3072], path[4096];
    snprintf(dir, sizeof dir, "%.*s", colon ? (int)(colon - spec) : (int)strlen(spec), spec);
    long pending = getenv("EMU_RECORD_PENDING") ? atol(getenv("EMU_RECORD_PENDING")) : 0;
    while (pending > 0) { /* the emulation waits for the caller to take what it recorded */
        long waiting = 0;
        DIR *d = opendir(dir);
        struct dirent *e;
        while (d && (e = readdir(d)))
            if (strstr(e->d_name, ".mem")) waiting++;
        if (d) closedir(d);
        if (waiting < pending) break;
        usleep(20000);
    }
    snprintf(path, sizeof path, "%s/%08X_%lu.state", dir, pc, w->taken);
    FILE *f = fopen(path, "w");
    if (!f) { printf("error could not write %s\n", path); return 0; }
    fprintf(f, "%X", pc);
    for (int i = 0; i < 15; i++) fprintf(f, " %X", (uint32_t)cpu->gprs[i]);
    fprintf(f, " %X %u\n%s\n", (uint32_t)cpu->cpsr.packed, frames, rom_path);
    fclose(f);
    snprintf(path, sizeof path, "%s/%08X_%lu.mem", dir, pc, w->taken);
    dump_to(path);
    snprintf(path, sizeof path, "%s/%08X_%lu", dir, pc, w->taken);
    printf("recorded %u %lu %s\n", frames, w->taken, path);
    fflush(stdout);
    if (++w->taken < record_most) return 0;
    if (--recording_left == 0) {
        printf("stopped %u\n", frames);
        fflush(NULL); /* stdout, and the sound log when one is written */
        _exit(0);
    }
    return 1;
}

/* "vi:path\nvi:path": call for the paths of this frame */
static void at_frame(const char *list, void (*write)(const char *)) {
    while (list && *list) {
        char *end;
        unsigned long vi = strtoul(list, &end, 10);
        if (*end != ':') return;
        const char *path = end + 1, *stop = strchr(path, '\n');
        if (vi == frames) {
            char *name = strndup(path, stop ? (size_t)(stop - path) : strlen(path));
            write(name);
            free(name);
        }
        list = stop ? stop + 1 : NULL;
    }
}

/* ------------------------------------------------------------------ sound */

/* The rate gba-core's player writes (consoles/gba/matched/headless.py), so the two need no resampling against each other. */
#define SOUND_RATE 65536
#define SOUND_FRAMES 0x2000 /* the most one frame's samples can be, with room */
static FILE *sound;

static void put_word(FILE *out, uint32_t v) {
    for (int i = 0; i < 4; i++) fputc((v >> (8 * i)) & 0xFF, out);
}

/* What the channels made during the frame just run (number `frames - 1`). */
static void drain_sound(void) {
    static int16_t samples[SOUND_FRAMES * 2];
    struct blip_t *left = core->getAudioChannel(core, 0), *right = core->getAudioChannel(core, 1);
    int n = blip_samples_avail(left);
    if (n > SOUND_FRAMES) n = SOUND_FRAMES;
    if (n <= 0) return;
    blip_read_samples(left, samples, n, 1);
    blip_read_samples(right, samples + 1, n, 1);
    put_word(sound, frames - 1);
    put_word(sound, SOUND_RATE);
    put_word(sound, (uint32_t)n * 4);
    for (int i = 0; i < n * 2; i++) {
        fputc((uint16_t)samples[i] & 0xFF, sound);
        fputc((uint16_t)samples[i] >> 8, sound);
    }
}

/* ------------------------------------------------------------------ input, writes, patches */

static void set_keys(void) {
    static const struct { const char *name; int bit; } names[] = {{"A", 0}, {"B", 1}, {"SELECT", 2}, {"START", 3},
        {"RIGHT", 4}, {"LEFT", 5}, {"UP", 6}, {"DOWN", 7}, {"R", 8}, {"L", 9}};
    const char *p = getenv("EMU_INPUT");
    uint32_t keys = 0;
    while (p && *p) {
        char *end;
        unsigned long at = strtoul(p, &end, 10);
        if (*end != ':') break;
        p = end + 1;
        uint32_t bits = 0;
        while (*p && *p != ',') {
            size_t n = strcspn(p, "+,");
            for (size_t i = 0; i < sizeof names / sizeof *names; i++)
                if (strlen(names[i].name) == n && !strncmp(p, names[i].name, n)) bits |= 1u << names[i].bit;
            p += n;
            if (*p == '+') p++;
        }
        if (at <= frames) keys = bits;
        if (*p == ',') p++;
    }
    core->setKeys(core, keys);
}

static void poke(uint32_t address, unsigned size, uint32_t value) {
    if (size == 1) core->rawWrite8(core, address, -1, value);
    else if (size == 2) core->rawWrite16(core, address, -1, value);
    else core->rawWrite32(core, address, -1, value);
}

static void apply_patches(int rom_too) {
    const char *p = getenv("EMU_PATCH");
    while (p && *p) {
        char *end;
        uint32_t address = strtoul(p, &end, 16);
        if (*end != ':') break;
        uint32_t word = strtoul(end + 1, &end, 16);
        if (rom_too || address < 0x08000000) poke(address, 4, word);
        p = *end == ',' ? end + 1 : NULL;
    }
}

static void apply_writes(void) {
    const char *p = getenv("EMU_WRITES");
    while (p && *p) {
        char *end;
        unsigned long vi = strtoul(p, &end, 10);
        if (*end != ':') break;
        uint32_t address = strtoul(end + 1, &end, 16);
        if (*end != ':') break;
        unsigned size = strtoul(end + 1, &end, 10);
        if (*end != ':') break;
        uint32_t value = strtoul(end + 1, &end, 16);
        if (vi == frames) poke(address, size, value);
        p = *end == ',' ? end + 1 : NULL;
    }
}

/* ------------------------------------------------------------------ the frame */

/* At the start of frame `frames` (that many vblanks so far): settings for it. */
static void begin(void) {
    const char *s = getenv("EMU_SCENES");
    while (s && *s) {
        char *end;
        if (strtoul(s, &end, 10) == frames)
            for (int m = 0; m < MAPS; m++)
                if (bits_set[m]) memcpy(bits_on[m], bits_set[m], map_size[m] >> 4);
        s = *end == ',' ? end + 1 : NULL;
    }
    set_keys();
    apply_patches(0);
    apply_writes();
}

static void frame_ended(void *context) {
    (void)context;
    frames++;
    if (sound) drain_sound();
    at_frame(getenv("EMU_DUMP"), dump);
    at_frame(getenv("EMU_PICTURE"), picture);
    if (frames >= limit) {
        if (sound) fflush(sound);
        printf("stopped %u\n", frames);
        fflush(stdout);
        _exit(0); /* the save, if any, is a mapped file: what the game wrote is in it */
    }
    if (frames % 60 == 0) printf("frame %u\n", frames); /* how far a run cut short got */
    begin();
}

static void crashed(void *context) {
    (void)context;
    if (sound) fflush(sound);
    printf("error the emulated processor stopped at frame %u\n", frames);
    printf("stopped %u\n", frames);
    fflush(stdout);
    _exit(0);
}

static void quiet(struct mLogger *logger, int category, enum mLogLevel level, const char *format, va_list args) {
    (void)logger;
    if (level != mLOG_FATAL || errors++ >= 20) return;
    printf("error %s: ", mLogCategoryName(category));
    vprintf(format, args);
    printf("\n");
}
static struct mLogger logger = {.log = quiet};

/* ------------------------------------------------------------------ main */

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: mgba-frontend ROM (with EMU_VIS and friends in the environment)\n");
        return 2;
    }
    setvbuf(stdout, NULL, _IOLBF, 0);
    mLogSetDefaultLogger(&logger);
    const char *value = getenv("EMU_VIS");
    limit = value ? strtoul(value, NULL, 10) : 60;
    value = getenv("EMU_MAX");
    max_hits = value ? strtoul(value, NULL, 10) : 200;
    value = getenv("EMU_FROM");
    report_from = value ? strtoul(value, NULL, 10) : 0;
    first_only = getenv("EMU_FIRST") != NULL;

    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom) { fprintf(stderr, "error cannot open %s\n", argv[1]); return 1; }
    core = mCoreFindVF(rom);
    if (!core || !core->init(core)) { fprintf(stderr, "error that is not a Game Boy Advance ROM\n"); return 1; }
    mCoreInitConfig(core, NULL);
    core->opts.skipBios = true;
    core->opts.useBios = false; /* the HLE BIOS only: never Nintendo's */
    core->setVideoBuffer(core, video, 256);
    if (!core->loadROM(core, rom)) { fprintf(stderr, "error cannot load %s\n", argv[1]); return 1; }
    const char *save = getenv("EMU_SAVE");
    if (save) {
        struct VFile *file = VFileOpen(save, O_CREAT | O_RDWR);
        if (!file || !core->loadSave(core, file)) { fprintf(stderr, "error cannot open the save %s\n", save); return 1; }
    }
    /* a game with a clock reads the same time every run: an epoch plus the frames run */
    core->rtc.override = RTC_FAKE_EPOCH;
    core->rtc.value = 946684800000LL;
    core->reset(core);
    gba = core->board;
    cpu = core->cpu;
    gba->idleOptimization = IDLE_LOOP_IGNORE; /* every loop really runs, so every breakpoint in it is reached */

    struct mCoreCallbacks callbacks = {0};
    callbacks.videoFrameEnded = frame_ended;
    callbacks.coreCrashed = crashed;
    core->addCoreCallbacks(core, &callbacks);

    value = getenv("EMU_AUDIO");
    if (value) {
        sound = fopen(value, "wb");
        if (!sound) { fprintf(stderr, "error cannot write %s\n", value); return 1; }
        core->setAudioBufferSize(core, SOUND_FRAMES);
        blip_set_rates(core->getAudioChannel(core, 0), core->frequency(core), SOUND_RATE);
        blip_set_rates(core->getAudioChannel(core, 1), core->frequency(core), SOUND_RATE);
    }
    value = getenv("EMU_WATCH");
    while (value && *value && n_watches < 64) {
        char *end;
        uint32_t address = strtoul(value, &end, 16);
        if (*end != ':') break;
        uint32_t length = strtoul(end + 1, &end, 16);
        watches[n_watches].start = canonical(address);
        watches[n_watches].end = canonical(address) + (length ? length : 4);
        n_watches++;
        value = *end == ',' ? end + 1 : NULL;
    }
    tracing = getenv("EMU_ADDRESSES") != NULL;
    if (tracing) {
        rom_end = ROM_BASE + (uint32_t)gba->memory.romSize;
        reported = calloc(ROM_MOST >> 5, 1);
    }
    if (n_watches || tracing) {
        original = cpu->memory;
        if (tracing) cpu->memory.load32 = dma_load32;
        cpu->memory.store32 = store32;
        cpu->memory.store16 = store16;
        cpu->memory.store8 = store8;
        cpu->memory.storeMultiple = store_multiple;
    }
    value = getenv("EMU_BREAK_FILE");
    if (value) {
        FILE *list = fopen(value, "r");
        unsigned address;
        while (list && fscanf(list, "%x", &address) == 1) {
            add_break(address);
            if (fgetc(list) == EOF) break;
        }
        if (list) fclose(list);
    }
    rom_path = argv[1];
    value = getenv("EMU_RECORD");
    if (value && strrchr(value, ':')) {
        record_most = strtoul(strrchr(value, ':') + 1, NULL, 10);
        qsort(wanted, n_wanted, sizeof *wanted, by_address);
        size_t kept = 0; /* an address named twice is one */
        for (size_t i = 0; i < n_wanted; i++)
            if (!kept || wanted[kept - 1].address != wanted[i].address) wanted[kept++] = wanted[i];
        n_wanted = recording_left = kept;
    }
    apply_patches(1);
    begin();

    for (;;) {
        if (!breaks && !tracing) { /* the fast path: a block of instructions up to the next event */
            core->runLoop(core);
            continue;
        }
        while (cpu->cycles >= cpu->nextEvent) cpu->irqh.processEvents(cpu);
        int thumb = cpu->executionMode == MODE_THUMB;
        uint32_t pc = (uint32_t)cpu->gprs[15] - (thumb ? 2 : 4); /* of the instruction about to run */
        if (tracing) {
            if (thumb) trace_thumb((uint16_t)cpu->prefetch[0], pc);
            else trace_arm(cpu->prefetch[0], pc);
        }
        uint32_t h;
        int m = map_of(canonical(pc), &h);
        if (m >= 0 && bits_on[m] && (bits_on[m][h >> 3] & (1 << (h & 7)))) {
            if (first_only) bits_on[m][h >> 3] &= ~(1 << (h & 7));
            report("break", pc, thumb, 0, pc, 0, 0);
            if (record_most && frames >= report_from && record(pc)) bits_on[m][h >> 3] &= ~(1 << (h & 7));
        }
        ARMRun(cpu);
    }
}
