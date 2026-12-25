// What the C written by translate (__init__.py) is made of. The program's memory is big-endian, as on IRIX.
#include <math.h>
#include <stdint.h>
#include <string.h>

struct Cpu {
    uint32_t r[32], f[32], hi, lo, fcsr;
    int fcc;
};
typedef uint32_t (*Code)(struct Cpu* restrict, uint8_t* restrict, uint32_t);
struct Piece { uint32_t address; Code code; };
struct Section { uint32_t address, size; const uint8_t* image; };

Code piece_at(uint32_t pc);
void syscall_irix(struct Cpu* s, uint8_t* m);
_Noreturn void lost(uint32_t pc);
_Noreturn void unknown(uint32_t pc);
_Noreturn void broke(uint32_t code);

#define R(n) s->r[n]
#define F(n) s->f[n]

static inline uint32_t load32(const uint8_t* m, uint32_t a) { uint32_t v; memcpy(&v, m + a, 4); return __builtin_bswap32(v); }
static inline uint16_t load16(const uint8_t* m, uint32_t a) { uint16_t v; memcpy(&v, m + a, 2); return __builtin_bswap16(v); }
static inline void store32(uint8_t* m, uint32_t a, uint32_t v) { v = __builtin_bswap32(v); memcpy(m + a, &v, 4); }
static inline void store16(uint8_t* m, uint32_t a, uint16_t v) { v = __builtin_bswap16(v); memcpy(m + a, &v, 2); }
#define LB(a) m[(uint32_t)(a)]
#define LH(a) load16(m, a)
#define LW(a) load32(m, a)
#define SB(a, v) (m[(uint32_t)(a)] = (uint8_t)(v))
#define SH(a, v) store16(m, a, v)
#define SW(a, v) store32(m, a, v)

// A call runs until the program is back at the return address with the stack as it was. After a longjmp it never is:
// the outer function then goes on from in here, which is the same to the program, whose state is all in s and m.
void call(struct Cpu* s, uint8_t* m, Code first, uint32_t target, uint32_t back);
#define CALL_F(first, target, back) call(s, m, first, target, back)
#define CALL(target, back) call_address(s, m, target, back)
static inline void call_address(struct Cpu* s, uint8_t* m, uint32_t target, uint32_t back) {
    call(s, m, piece_at(target), target, back);
}

static inline uint32_t lwl(const uint8_t* m, uint32_t a, uint32_t old) {
    const uint32_t shift = (a & 3) * 8, word = load32(m, a & ~3u);
    return shift ? word << shift | (old & ((1u << shift) - 1)) : word;
}
static inline uint32_t lwr(const uint8_t* m, uint32_t a, uint32_t old) {
    const uint32_t shift = (3 - (a & 3)) * 8, word = load32(m, a & ~3u);
    return shift ? word >> shift | (old & ~(0xffffffffu >> shift)) : word;
}
static inline void swl(uint8_t* m, uint32_t a, uint32_t v) {
    for (uint32_t i = 0; i < 4 - (a & 3); i++) m[a + i] = v >> (24 - 8 * i);
}
static inline void swr(uint8_t* m, uint32_t a, uint32_t v) {
    for (uint32_t i = 0; i <= (a & 3); i++) m[a - i] = v >> (8 * i);
}
static inline void divide(struct Cpu* s, uint32_t a, uint32_t b) {
    if (b == 0) { // what the R3000 leaves; the program checks for 0 itself
        s->lo = (int32_t)a < 0 ? 1 : 0xffffffffu;
        s->hi = a;
    } else if (a == 0x80000000u && b == 0xffffffffu) {
        s->lo = a;
        s->hi = 0;
    } else {
        s->lo = (int32_t)a / (int32_t)b;
        s->hi = (int32_t)a % (int32_t)b;
    }
}
static inline void divideu(struct Cpu* s, uint32_t a, uint32_t b) {
    s->lo = b ? a / b : 0xffffffffu;
    s->hi = b ? a % b : a;
}

// A double is in two registers, its low word in the even one.
static inline float getf(const struct Cpu* s, int n) { float v; memcpy(&v, &s->f[n], 4); return v; }
static inline void putf(struct Cpu* s, int n, float v) { memcpy(&s->f[n], &v, 4); }
static inline double getd(const struct Cpu* s, int n) {
    const uint64_t w = (uint64_t)s->f[n + 1] << 32 | s->f[n];
    double v;
    memcpy(&v, &w, 8);
    return v;
}
static inline void putd(struct Cpu* s, int n, double v) {
    uint64_t w;
    memcpy(&w, &v, 8);
    s->f[n] = (uint32_t)w;
    s->f[n + 1] = w >> 32;
}
static inline int32_t getword(const struct Cpu* s, int n) { return (int32_t)s->f[n]; }
void set_fcsr(struct Cpu* s, uint32_t value);
static inline uint32_t to_word(double v, int mode) {
    v = mode == 0 ? __builtin_roundeven(v) : mode == 1 ? trunc(v) : mode == 2 ? ceil(v) : floor(v);
    return v >= -2147483648.0 && v <= 2147483647.0 ? (uint32_t)(int32_t)v : 0x7fffffffu;
}
