/* Demo Bounce: what its functions share. Written for decompdecomp (CC0). */
typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned int u32;
typedef signed int s32;
typedef unsigned long long u64;

#define REG16(a) (*(volatile u16 *)(0x04000000 + (a)))
#define REG32(a) (*(volatile u32 *)(0x04000000 + (a)))
#define DISPCNT REG16(0x000)
#define DISPSTAT REG16(0x004)
#define VCOUNT REG16(0x006)
#define KEYINPUT REG16(0x130)
#define IE REG16(0x200)
#define IME REG16(0x208)

#define KEY_A 1
#define KEY_B 2
#define KEY_START 8
#define KEY_RIGHT 0x10
#define KEY_LEFT 0x20
#define KEY_UP 0x40
#define KEY_DOWN 0x80
#define BALLS 12
#define FAST_CHECKSUM 0x03000100  /* where setup_video copies checksum */

struct Color { u8 r, g, b; };   /* 4 bytes with agbcc, which rounds a struct up to a word */
struct Point { s16 x, y; };
struct Sprite { u16 attr0, attr1, attr2, unused; };
struct Ball { struct Point at; struct Point speed; struct Color color; u8 kind; u8 hits; u16 age; void (*bounce)(struct Ball *); };
struct Box { s32 left, top, right, bottom; };

/* structs and unions of at most a word: agbcc returns some in r0 and the others through a pointer */
struct Pair { u16 lo, hi; };             /* two fields: through a pointer */
struct Word { s32 value; };              /* one field: in r0 */
struct Bits { u16 x : 7; u16 y : 9; };   /* bit-fields after the first: in r0 */
struct Three { u8 r, g, b; };            /* through a pointer */
union Mix { u32 word; u16 half; };       /* in r0 */
union Bytes { u32 word; u8 b[4]; };      /* an array member: through a pointer */
struct Wide { u32 tag; u64 big; };       /* 12 bytes with agbcc, which aligns 8-byte fields to 4 */
#define OVERLAY 0x03000200               /* doubled and tripled take turns here, as overlays do */

extern struct Ball g_balls[BALLS];
extern struct Sprite g_sprites[128];
extern struct Point g_player;
extern volatile u32 g_vblanks;
extern volatile u16 g_line;
extern u16 g_keys, g_pressed;
extern u32 g_seed, g_score, g_sum, g_fast_sum;
extern u64 g_total;
extern u8 g_scroll;
extern u8 g_text[32];
extern const u8 g_shapes[4][8];
extern const u16 g_notes[8];
extern void (*const irq_table[3])(void);
extern u32 g_small[8], g_tally, g_cast, g_over;
extern struct Wide g_wide[2];

void vblank_intr_wait(void);
void cpu_set(const void *from, void *to, u32 control);
void on_vblank(void);
void on_hblank(void);
void on_line(void);
u32 next_random(void);
u16 rgb(struct Color c);
void dma_copy(const void *from, void *to, u16 words);
void load_tiles(void);
void load_palette(void);
void draw_board(void);
void draw_text(s32 x, s32 y, const u8 *text);
u8 *write_number(u8 *to, u32 value);
void draw_score(void);
void read_keys(void);
s32 inside(struct Box box, s32 x, s32 y);
void bounce_plain(struct Ball *ball);
void bounce_loud(struct Ball *ball);
void place_ball(struct Ball *ball, s32 x, s32 y, s32 dx, s32 dy, u8 kind);
void make_balls(void);
void move_ball(struct Ball *ball);
void move_player(void);
s32 points_for(u8 kind);
void hit_balls(void);
void put_sprite(s32 slot, s32 x, s32 y, u8 tile, s8 palette);
void draw_sprites(void);
void beep(u16 note, u8 length);
void wait_line(u16 line);
u32 checksum(const u8 *data, s32 size);
void setup_video(void);
void one_frame(void);
struct Pair make_pair(u32 v);
struct Word make_word(u32 v);
struct Bits make_bits(u32 v);
struct Three make_three(u32 v);
union Mix make_mix(u32 v);
union Bytes make_bytes(u32 v);
void small_results(u32 v);
void fill_wide(struct Wide *wide, u32 v);
u32 sum_wide(const struct Wide *wide);
u32 tally(u32 v);
const u8 *label_of(u32 v);
u32 recast(u32 v);
u32 doubled(u32 v);
u32 tripled(u32 v);
void run_overlays(u32 v);
void extras(void);
extern u32 g_memo[4];
void copy_words(u32 *to, const u32 *from, s32 count);
void remember(u32 v);
int main(void);

#ifdef SCENE_TABLES /* build.py --tables: records that hold pointers, reached through a pointer a struct holds */
struct Art { u32 id; const u8 *pixels; };
struct Scene { u32 count; const struct Art *arts; };
struct Stage { u32 frame; const struct Scene *scene; };
extern struct Stage g_stage;
extern struct Stage *g_current;
extern u32 g_drawn;
void open_stage(struct Stage *stage, const struct Scene *scene);
void draw_stage(void);
#endif
