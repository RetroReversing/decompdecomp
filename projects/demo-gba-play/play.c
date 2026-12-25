/* Demo Bounce: a small game that shows a picture, takes the buttons, makes sounds and waits for its interrupts, so
 * builds that play a GBA project can be checked frame by frame. Written for decompdecomp (CC0). */
#include "play.h"

struct Ball g_balls[BALLS];
struct Sprite g_sprites[128];
struct Point g_player;
volatile u32 g_vblanks;
volatile u16 g_line;
u16 g_keys, g_pressed;
u32 g_seed = 0x2A6D365A;
u32 g_score, g_sum, g_fast_sum;
u64 g_total;
u8 g_scroll;
u8 g_text[32];
const u8 g_shapes[4][8] = {
    {0x3C, 0x7E, 0xFF, 0xFF, 0xFF, 0xFF, 0x7E, 0x3C}, {0x18, 0x3C, 0x7E, 0xFF, 0xFF, 0x7E, 0x3C, 0x18},
    {0xFF, 0x81, 0xBD, 0xA5, 0xA5, 0xBD, 0x81, 0xFF}, {0x18, 0x18, 0x18, 0xFF, 0xFF, 0x18, 0x18, 0x18}};
const u16 g_notes[8] = {1046, 1155, 1253, 1297, 1379, 1452, 1517, 1546};
void (*const irq_table[3])(void) = {on_vblank, on_hblank, on_line};
#ifdef MATCHED_CASES /* build.py --cases: what the matched build's tests add (the native port's don't have it) */
u32 g_small[8], g_tally, g_cast, g_over;
struct Wide g_wide[2];
#endif

void on_vblank(void) {
    g_vblanks++;
    dma_copy(g_sprites, (void *)0x07000000, 256);
    REG16(0x010) = g_scroll >> 1;
}

void on_hblank(void) {
    g_line = VCOUNT;
}

void on_line(void) {
    REG16(0x010) = 0;
    g_line = VCOUNT;
}

u32 next_random(void) {
    g_seed = g_seed * 1103515245 + 12345;
    return (g_seed >> 16) & 0x7FFF;
}

u16 rgb(struct Color c) {
    return (c.r >> 3) | ((c.g >> 3) << 5) | ((c.b >> 3) << 10);
}

void dma_copy(const void *from, void *to, u16 words) {
    REG32(0x0D4) = (u32)from;
    REG32(0x0D8) = (u32)to;
    REG32(0x0DC) = 0x84000000 | words;
}

void load_tiles(void) {
    u16 *tile = (u16 *)0x06010020;
    s32 shape, row, x;

    for (shape = 0; shape < 4; shape++) {
        for (row = 0; row < 8; row++) {
            u32 line = 0;
            for (x = 0; x < 8; x++) {
                if (g_shapes[shape][row] & (1 << x)) {
                    line |= (row < 4 ? 1 : 2) << (x * 4);
                }
            }
            *tile++ = line;
            *tile++ = line >> 16;
        }
    }
    dma_copy((void *)0x06010020, (void *)0x06000020, 32);
}

void load_palette(void) {
    u16 *colors = (u16 *)0x05000000;
    s32 i;

    for (i = 0; i < 16; i++) {
        struct Color c;
        c.r = 40 + i * 12;
        c.g = 200 - i * 9;
        c.b = 90 + i * 7;
        colors[i * 16 + 1] = rgb(c);
        colors[256 + i * 16 + 1] = rgb(c);
        c.r = c.r / 2;
        c.b = 255 - c.b;
        colors[i * 16 + 2] = rgb(c);
        colors[256 + i * 16 + 2] = rgb(c);
    }
    colors[0] = 0x1C42;
}

void draw_board(void) {
    u16 *map = (u16 *)0x06004000;
    s32 x, y;

    for (y = 0; y < 20; y++) {
        for (x = 0; x < 32; x++) {
            map[y * 32 + x] = (x ^ y) & 1 ? 3 | ((y % 5) << 12) : 0;
        }
    }
}

/* each letter as a tile: enough to see that the text changes */
void draw_text(s32 x, s32 y, const u8 *text) {
    u16 *map = (u16 *)0x06004000 + y * 32 + x;

    while (*text != 0) {
        *map++ = (*text & 3) + 1 + ((*text >> 2 & 15) << 12);
        text++;
    }
}

u8 *write_number(u8 *to, u32 value) {
    if (value >= 10) {
        to = write_number(to, value / 10);
    }
    *to++ = '0' + value % 10;
    *to = 0;
    return to;
}

void draw_score(void) {
    u8 *end = write_number(g_text, g_score);

    *end++ = ' ';
    write_number(end, g_vblanks / 60);
    draw_text(1, 1, g_text);
    draw_text(12, 1, (const u8 *)"BOUNCE");
}

void read_keys(void) {
    u16 now = ~KEYINPUT & 0x3FF;

    g_pressed = now & ~g_keys;
    g_keys = now;
}

s32 inside(struct Box box, s32 x, s32 y) {
    return x >= box.left && x < box.right && y >= box.top && y < box.bottom;
}

void bounce_plain(struct Ball *ball) {
    ball->hits++;
}

void bounce_loud(struct Ball *ball) {
    ball->hits += 2;
    beep(g_notes[ball->hits & 7], ball->hits);
}

void place_ball(struct Ball *ball, s32 x, s32 y, s32 dx, s32 dy, u8 kind) {
    ball->at.x = x << 4;
    ball->at.y = y << 4;
    ball->speed.x = dx;
    ball->speed.y = dy;
    ball->kind = kind;
    ball->hits = 0;
    ball->age = 0;
    ball->bounce = kind == 2 ? bounce_loud : bounce_plain;
}

void make_balls(void) {
    s32 i;

    for (i = 0; i < BALLS; i++) {
        s32 dx = (s32)(next_random() % 40) - 20;
        s32 dy = (s32)(next_random() % 30) + 5;
        place_ball(&g_balls[i], 8 + next_random() % 220, 16 + next_random() % 100, dx, dy, i & 3);
    }
}

void move_ball(struct Ball *ball) {
    struct Point at = ball->at;

    at.x += ball->speed.x;
    at.y += ball->speed.y;
    if (at.x < 0 || at.x > 232 << 4) {
        ball->speed.x = -ball->speed.x;
        ball->bounce(ball);
        at.x = ball->at.x;
    }
    if (at.y > 152 << 4) {
        ball->speed.y = -ball->speed.y * 15 / 16;
        ball->bounce(ball);
        at.y = 152 << 4;
    } else {
        ball->speed.y += 1;
    }
    ball->at = at;
    ball->age++;
}

void move_player(void) {
    s32 step = g_keys & KEY_B ? 3 : 1;

    if (g_keys & KEY_LEFT) g_player.x -= step;
    if (g_keys & KEY_RIGHT) g_player.x += step;
    if (g_keys & KEY_UP) g_player.y -= step;
    if (g_keys & KEY_DOWN) g_player.y += step;
    if (g_player.x < 0) g_player.x = 0;
    if (g_player.x > 232) g_player.x = 232;
    if (g_player.y < 0) g_player.y = 0;
    if (g_player.y > 152) g_player.y = 152;
}

s32 points_for(u8 kind) {
    switch (kind) {
        case 0: return 1;
        case 1: return 5;
        case 2: return 20;
        case 3: return 50;
        case 4: return 100;
        case 5: return 250;
    }
    return 0;
}

void hit_balls(void) {
    struct Box box;
    s32 i;

    box.left = g_player.x - 40;
    box.top = g_player.y - 40;
    box.right = g_player.x + 40;
    box.bottom = g_player.y + 40;
    for (i = 0; i < BALLS; i++) {
        struct Ball *ball = &g_balls[i];
        if (g_pressed & KEY_A && inside(box, ball->at.x >> 4, ball->at.y >> 4)) {
            g_score += points_for(ball->kind);
            g_total += (u64)g_score * ball->age;
            beep(g_notes[i & 7], 40);
            ball->speed.y = -30;
        }
    }
}

void put_sprite(s32 slot, s32 x, s32 y, u8 tile, s8 palette) {
    g_sprites[slot].attr0 = y & 0xFF;
    g_sprites[slot].attr1 = x & 0x1FF;
    g_sprites[slot].attr2 = tile | (palette & 15) << 12;
}

void draw_sprites(void) {
    s32 i;

    put_sprite(0, g_player.x, g_player.y, 4, -1);
    for (i = 0; i < BALLS; i++) {
        put_sprite(i + 1, g_balls[i].at.x >> 4, g_balls[i].at.y >> 4, 1 + (g_balls[i].kind & 3), g_balls[i].hits);
    }
}

void beep(u16 note, u8 length) {
    REG16(0x084) = 0x80;
    REG16(0x080) = 0xFF77;
    REG16(0x062) = 0xF000 | (63 - (length & 63)) | 0x80;
    REG16(0x064) = 0xC000 | note;
}

/* what agbcc calls to multiply 64-bit numbers */
u64 __muldi3(u64 a, u64 b) {
    u32 al = a, bl = b, ah = a >> 32, bh = b >> 32;
    u32 low = (al & 0xFFFF) * (bl & 0xFFFF), mid = (al >> 16) * (bl & 0xFFFF), mid2 = (al & 0xFFFF) * (bl >> 16);
    u32 carry = (low >> 16) + (mid & 0xFFFF) + (mid2 & 0xFFFF);
    u32 high = (al >> 16) * (bl >> 16) + (mid >> 16) + (mid2 >> 16) + (carry >> 16);

    return ((u64)(high + al * bh + ah * bl) << 32) | (carry << 16) | (low & 0xFFFF);
}

/* waits for an interrupt's flag that nothing here says can change but `volatile` */
void wait_line(u16 line) {
    while (g_line != line) {
    }
    g_line = 0;
}

u32 checksum(const u8 *data, s32 size) {
    u32 sum = 0x1234;

    while (size-- > 0) {
        sum = (sum << 5) + (sum >> 27) + *data++;
    }
    return sum;
}

/* ---- what the matched build has to take from agbcc: struct returns, statics, 8-byte fields, casts, overlays ---- */
#ifdef MATCHED_CASES

struct Pair make_pair(u32 v) {
    struct Pair p;

    p.lo = v;
    p.hi = v >> 3;
    return p;
}

struct Word make_word(u32 v) {
    struct Word w;

    w.value = v * 5 - 9;
    return w;
}

struct Bits make_bits(u32 v) {
    struct Bits b;

    b.x = v;
    b.y = v >> 2;
    return b;
}

struct Three make_three(u32 v) {
    struct Three t;

    t.r = v;
    t.g = v >> 1;
    t.b = v >> 2;
    return t;
}

union Mix make_mix(u32 v) {
    union Mix m;

    m.word = v * 0x10003;
    return m;
}

union Bytes make_bytes(u32 v) {
    union Bytes b;

    b.word = v * 0x01030507;
    return b;
}

void small_results(u32 v) {
    struct Pair pair = make_pair(v);
    struct Word word = make_word(v + 1);
    struct Bits bits = make_bits(v + 2);
    struct Three three = make_three(v + 3);
    union Mix mix = make_mix(v + 4);
    union Bytes bytes = make_bytes(v + 5);

    g_small[0] += pair.lo + (pair.hi << 16);
    g_small[1] += word.value;
    g_small[2] += bits.x + (bits.y << 16);
    g_small[3] += three.r + (three.g << 8) + (three.b << 16);
    g_small[4] += mix.half;
    g_small[5] ^= mix.word;
    g_small[6] += bytes.b[1] + (bytes.b[3] << 8);
    g_small[7] ^= bytes.word;
}

void fill_wide(struct Wide *wide, u32 v) {
    wide->tag = v;
    wide->big = ((u64)v << 32) | (v ^ 0x5A5A5A5A);
}

u32 sum_wide(const struct Wide *wide) {
    return wide[0].tag + (u32)wide[0].big + (u32)(wide[1].big >> 32) + sizeof(struct Wide);
}

u32 tally(u32 v) {
    static u32 calls;
    static u16 last = 7;
    static const u8 weights[4] = {3, 5, 7, 11};

    calls++;
    last += weights[calls & 3];
    return calls * 65536 + last + v;
}

const u8 *label_of(u32 v) {
    static const char *const labels[3] = {"north", "south", "nowhere"};

    return (const u8 *)labels[v % 3] + 1;
}

/* casts that are assigned to, as the compilers of the time took them */
u32 recast(u32 v) {
    u32 words[6];
    u8 *p;
    u32 at;

    words[0] = words[1] = words[2] = words[3] = words[4] = words[5] = 0x11111111;
    p = (u8 *)words;
    *((u16 *)p)++ = v;
    *((u16 *)p)++ = v >> 3;
    (u32 *)p += 1;
    *((u32 *)p)++ = v * 3;
    ((u16 *)p)++;
    (u32)p = (u32)p + 2;
    *p = v;
    at = p - (u8 *)words;
    return words[0] + words[2] * 3 + words[3] * 5 + at;
}

u32 doubled(u32 v) {
    return v + v + 1;
}

u32 tripled(u32 v) {
    return v * 3 - 7;
}

void run_overlays(u32 v) {
    u32 (*at)(u32) = (u32 (*)(u32))(OVERLAY | 1);

    cpu_set((void *)((u32)doubled & ~1), (void *)OVERLAY, 0x04000000 | 32 / 4);
    g_over += at(v);
    cpu_set((void *)((u32)tripled & ~1), (void *)OVERLAY, 0x04000000 | 32 / 4);
    g_over ^= at(v + 1) << 7;
}

void extras(void) {
    small_results(g_scroll);
    fill_wide(&g_wide[0], g_seed);
    fill_wide(&g_wide[1], g_score + g_scroll);
    g_small[1] += sum_wide(g_wide);
    g_tally += tally(g_scroll);
    g_tally += *label_of(g_scroll) << 8;
    g_cast += recast(g_vblanks);
    run_overlays(g_scroll);
}
#endif /* MATCHED_CASES */

/* ---- locals it never fills, as real games have: what Check state must not blame the matched C for ---- */
#ifdef UNFILLED /* build.py --unfilled */
u32 g_memo[4];

void copy_words(u32 *to, const u32 *from, s32 count) {
    while (count-- > 0) {
        *to++ = *from++;
    }
}

/* copies four words and fills one: the other three are what an earlier call left on the stack */
void remember(u32 v) {
    u32 kept[4];

    kept[0] = v * 3;
    copy_words(g_memo, kept, 4);
}
#endif

#ifdef SCENE_TABLES
static const u8 art_star[8] = {0x18, 0x18, 0xFF, 0x7E, 0x3C, 0x7E, 0x66, 0x42};
static const u8 art_ring[8] = {0x3C, 0x66, 0xC3, 0x81, 0x81, 0xC3, 0x66, 0x3C};
static const struct Art arts[2] = {{1, art_star}, {2, art_ring}};
static const struct Scene scenes[1] = {{2, arts}};
/* numbers that happen to read as places in the ROM: added up, never read through, so they stay numbers */
static const u32 prices[2] = {0x08000400, 0x08000404};
struct Stage g_stage, *g_current;
u32 g_drawn;

/* the scene a stage shows is put in its struct while the game runs */
void open_stage(struct Stage *stage, const struct Scene *scene) {
    stage->scene = scene;
    g_current = stage;
}

/* ... and read back through another pointer, a record and a field at a time */
void draw_stage(void) {
    struct Stage *stage = g_current;
    const struct Art *art = &stage->scene->arts[stage->frame++ & 1];

    g_drawn += art->pixels[stage->frame & 7] + art->id + prices[stage->frame & 1];
}
#endif

void setup_video(void) {
    u32 zero = 0;
    s32 i;

    cpu_set(&zero, (void *)0x06000000, 0x05000000 | 0x4000 / 4);
    cpu_set((void *)((u32)checksum & ~1), (void *)FAST_CHECKSUM, 0x04000000 | 64 / 4);  /* fast memory, as games do */
    load_palette();
    load_tiles();
    draw_board();
    for (i = 0; i < 128; i++) {
        g_sprites[i].attr0 = 0x200;
    }
    REG16(0x008) = 0x0800;
    DISPCNT = 0x1140;
    DISPSTAT = 0x0028 | 40 << 8;
    IE = 5;
    IME = 1;
}

void one_frame(void) {
    vblank_intr_wait();
    read_keys();
    if (g_pressed & KEY_START) {
        make_balls();
    }
    move_player();
    hit_balls();
}

int main(void) {
    s32 i;

    setup_video();
    make_balls();
#ifdef SCENE_TABLES
    open_stage(&g_stage, &scenes[0]);
#endif
    g_player.x = 116;
    g_player.y = 76;
    for (;;) {
        one_frame();
        for (i = 0; i < BALLS; i++) {
            move_ball(&g_balls[i]);
        }
        draw_sprites();
        draw_score();
#ifdef UNFILLED
        remember(g_scroll);
#endif
        g_scroll++;
#ifdef MATCHED_CASES
        extras();
#endif
#ifdef SCENE_TABLES
        draw_stage();
#endif
        g_sum = checksum((const u8 *)g_balls, sizeof(g_balls));
        g_fast_sum = ((u32 (*)(const u8 *, s32))(FAST_CHECKSUM | 1))((const u8 *)g_sprites, sizeof(g_sprites));
        wait_line(40);
    }
}
