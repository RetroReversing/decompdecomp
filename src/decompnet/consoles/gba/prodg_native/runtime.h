/* What translated code (recompile.py) is written in: registers, memory, flags and the x87 stack. */
#include <stdint.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
typedef int8_t s8; typedef int16_t s16; typedef int32_t s32; typedef int64_t s64;
typedef u16 __attribute__((aligned(1), may_alias)) a16;
typedef u32 __attribute__((aligned(1), may_alias)) a32;
typedef u64 __attribute__((aligned(1), may_alias)) a64;

#define MEMORY 0x10000000000ull /* the program's 4 GB start here: free on macOS and Linux (macOS keeps 64 to 448 GB) */
#define TIB 0x7ffd0000u        /* fs:0, the thread's block */
#define M8(a) (*(u8 *)(MEMORY + (u32)(a)))
#define M16(a) (*(a16 *)(MEMORY + (u32)(a)))
#define M32(a) (*(a32 *)(MEMORY + (u32)(a)))
#define M64(a) (*(a64 *)(MEMORY + (u32)(a)))

struct cpu { u32 eax, ecx, edx, ebx, esp, ebp, esi, edi, back, top, sw; u16 cw; double st[8]; };
extern struct cpu cpu;
struct function { u32 address; void (*run)(void); };
struct section { u32 va, vsize, offset, size; };
struct import { u32 slot; const char *name; void (*run)(void); };
extern const struct function functions[];
extern const struct section sections[];
extern const struct import imports[];
extern const u32 function_count, section_count, import_count, entry_point, program_size;
extern const u64 program_digest;
void indirect(u32 address);
_Noreturn void trap(u32 address);
#define TRAP(a) trap(a)

#define PF (!__builtin_parity(pr & 0xff))
#define FLAGS(n) zf = r == 0; sf = (r >> (n - 1)) & 1; pr = r
#define ADD(n) r = a + b; cf = r < a; of = (((a ^ r) & (b ^ r)) >> (n - 1)) & 1; FLAGS(n)
#define SUB(n) r = a - b; cf = a < b; of = (((a ^ b) & (a ^ r)) >> (n - 1)) & 1; FLAGS(n)
#define ADC(n) u64 w = (u64)a + b + cf; r = w; cf = (w >> n) & 1; of = (((a ^ r) & (b ^ r)) >> (n - 1)) & 1; FLAGS(n)
#define SBB(n) u64 w = (u64)a - b - cf; r = w; cf = (w >> n) & 1; of = (((a ^ b) & (a ^ r)) >> (n - 1)) & 1; FLAGS(n)
#define AND(n) r = a & b; cf = of = 0; FLAGS(n)
#define OR(n) r = a | b; cf = of = 0; FLAGS(n)
#define XOR(n) r = a ^ b; cf = of = 0; FLAGS(n)
#define INC(n) r = a + 1; of = r == (u##n)(1u << (n - 1)); FLAGS(n)
#define DEC(n) r = a - 1; of = a == (u##n)(1u << (n - 1)); FLAGS(n)
#define NEG(n) r = -a; cf = a != 0; of = a == (u##n)(1u << (n - 1)); FLAGS(n)
#define SHL(n) u64 w = (u64)a << c; r = w; cf = (w >> n) & 1; of = ((r >> (n - 1)) & 1) ^ cf; FLAGS(n)
#define SHR(n) r = (u32)a >> c; cf = ((u32)a >> (c - 1)) & 1; of = (a >> (n - 1)) & 1; FLAGS(n)
#define SAR(n) r = (s32)(s##n)a >> c; cf = ((s32)(s##n)a >> (c - 1)) & 1; of = 0; FLAGS(n)
#define ROL(n) c %= n; r = c ? (u32)a << c | (u32)a >> (n - c) : a; cf = r & 1; of = 0
#define ROR(n) c %= n; r = c ? (u32)a >> c | (u32)a << (n - c) : a; cf = (r >> (n - 1)) & 1; of = 0
#define RCR(n) if (c != 1) TRAP(2); r = (u32)a >> 1 | cf << (n - 1); cf = a & 1; of = 0
#define SHLD(n) r = a << c | b >> (32 - c); cf = (a >> (32 - c)) & 1; of = 0; FLAGS(n)
#define SHRD(n) r = a >> c | b << (32 - c); cf = (a >> (c - 1)) & 1; of = 0; FLAGS(n)
#define MUL32(at) u64 t = (u64)eax * b; eax = t; edx = t >> 32; cf = of = edx != 0
#define IMUL32(at) s64 t = (s64)(s32)eax * (s32)b; eax = t; edx = (u64)t >> 32; cf = of = t != (s32)t
#define DIV32(at) u64 t = (u64)edx << 32 | eax; if (!b || t / b >> 32) TRAP(at); eax = t / b; edx = t % b
#define IDIV32(at) s64 t = (s64)((u64)edx << 32 | eax); if (!b || t == INT64_MIN) TRAP(at); \
    s64 q = t / (s32)b; if (q != (s32)q) TRAP(at); edx = t % (s32)b; eax = q

#define STEP(n) (cpu.back ? (u32)-(n / 8) : (u32)(n / 8))
#define MOVS(n, rep) { u32 d = STEP(n); if (!(rep)) { M##n(edi) = M##n(esi); esi += d; edi += d; } \
    else for (; ecx; ecx--) { M##n(edi) = M##n(esi); esi += d; edi += d; } }
#define STOS(n, rep) { u32 d = STEP(n); if (!(rep)) { M##n(edi) = (u##n)eax; edi += d; } \
    else for (; ecx; ecx--) { M##n(edi) = (u##n)eax; edi += d; } }
#define LODS(n, rep) { if (rep) TRAP(3); u32 v = M##n(esi); esi += STEP(n); \
    eax = n == 32 ? v : (eax & ~(u32)((1ull << n) - 1)) | v; }
#define SCAS(n, rep) { u32 d = STEP(n); if (!(rep) || ecx) for (;;) { u##n a = eax, b = M##n(edi), r; SUB(n); \
    edi += d; if (!(rep) || !--ecx || ((rep) == 1) != zf) break; } }
#define CMPS(n, rep) { u32 d = STEP(n); if (!(rep) || ecx) for (;;) { u##n a = M##n(esi), b = M##n(edi), r; SUB(n); \
    esi += d; edi += d; if (!(rep) || !--ecx || ((rep) == 1) != zf) break; } }

/* The C runtime sets the x87 to 53-bit precision when it starts, so a double holds what a register does. */
#define ST(i) cpu.st[(cpu.top + (i)) & 7]
#define PUSH(v) (cpu.top = (cpu.top - 1) & 7, cpu.st[cpu.top] = (v))
#define POP() (cpu.top = (cpu.top + 1) & 7)
static inline double load_f32(u32 a) { float f; memcpy(&f, &M8(a), 4); return f; }
static inline double load_f64(u32 a) { double d; memcpy(&d, &M8(a), 8); return d; }
static inline void store_f32(u32 a, double d) { float f = d; memcpy(&M8(a), &f, 4); }
static inline void store_f64(u32 a, double d) { memcpy(&M8(a), &d, 8); }
static inline void compare(double b) {
    double a = ST(0);
    cpu.sw = a != a || b != b ? 0x4500 : a < b ? 0x100 : a == b ? 0x4000 : 0;
}
static inline u32 status(void) { return cpu.sw | cpu.top << 11; }
s64 to_int(double v, int bits);
