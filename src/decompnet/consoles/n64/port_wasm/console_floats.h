/*
 * How the console calculates with floats, for whatever runs the game's code on this computer: the port's host (host.c)
 * and the behaviour check's harness for the recompiled C (recomp_runtime.c). Both take it from here, so a difference
 * between them is the game's C, never the computer's float mode.
 */
#ifndef CONSOLE_FLOATS_H
#define CONSOLE_FLOATS_H
#include <stdint.h>
#include <string.h>
#if defined(__SSE2__)
#include <emmintrin.h>
#endif

#define CONSOLE_FCSR 0x01000800u /* what libultra starts each thread's FCR31 with: FS, and the invalid operation trap */

/* FCR31's FS bit (24): a result too small for a normal float is 0. libultra sets it for every thread, and a PC keeps such
   results unless told not to. The setting is the calling thread's own, as on the console. WebAssembly has none, so in the
   browser build these results stay. Only FS is taken: the rounding mode stays "nearest", since the game's C rounds a
   conversion as C says and the interpreter reads its own FCR31. */
static inline void console_float_mode(uint32_t fcsr) {
    int flush = (fcsr >> 24) & 1;
#if defined(__SSE2__)
    unsigned mode = _mm_getcsr() & ~0x8040u; /* flush to zero, denormals are zero */
    _mm_setcsr(flush ? mode | 0x8040u : mode);
#elif defined(__aarch64__)
    uint64_t mode;
    __asm__ volatile("mrs %0, fpcr" : "=r"(mode));
    mode = flush ? mode | (uint64_t)1 << 24 : mode & ~((uint64_t)1 << 24);
    __asm__ volatile("msr fpcr, %0" : : "r"(mode));
#elif defined(__arm__) && defined(__ARM_FP)
    uint32_t mode;
    __asm__ volatile("vmrs %0, fpscr" : "=r"(mode));
    mode = flush ? mode | 1u << 24 : mode & ~(1u << 24);
    __asm__ volatile("vmsr fpscr, %0" : : "r"(mode));
#else
    (void)flush;
#endif
}

/* libultra's sinf and cosf: a polynomial worked out in doubles and rounded once. Each computer's own sinf rounds some
   angles another way, so a game's rotations drifted from the console's, and from one computer's to another's. Built with
   -ffp-contract=off: a fused multiply-add (ARM's) would round once where the console rounds twice. */
static inline float console_sine_of_rest(double x, int turns) {
    double xx = x * x;
    double poly = ((2.605780637968037e-06 * xx - 0.0001980960290193795) * xx + 0.008333066246082155) * xx
                  - 0.16666659550427756;
    float sine = (float)(x + (x * xx) * poly);
    return turns & 1 ? -sine : sine;
}
static inline double console_less_half_turns(double x, double turns) { /* pi in two parts: turns times the first is exact */
    x -= turns * 3.1415926218032837;
    return x - turns * 3.178650954705639e-08;
}
#define CONSOLE_HALF_TURNS 0.3183098861837907 /* in a radian */
static inline float console_sinf(float angle) {
    uint32_t bits;
    memcpy(&bits, &angle, 4);
    bits &= 0x7FFFFFFFu;
    if (bits < 0x39800000u) return angle;                                       /* below 2^-12 */
    if (bits >= 0x4D800000u) return bits > 0x7F800000u ? angle : 0.0f;          /* 2^28 up: 0, and NaN for NaN */
    double turns = (double)angle * CONSOLE_HALF_TURNS;
    int n = (int)(turns >= 0 ? turns + 0.5 : turns - 0.5);
    return console_sine_of_rest(n ? console_less_half_turns(angle, n) : (double)angle, n);
}
static inline float console_cosf(float angle) {
    uint32_t bits;
    memcpy(&bits, &angle, 4);
    bits &= 0x7FFFFFFFu;
    if (bits >= 0x4D800000u) return bits > 0x7F800000u ? angle : 0.0f;
    memcpy(&angle, &bits, 4);
    int n = (int)((double)angle * CONSOLE_HALF_TURNS + 0.5 + 0.5);
    return console_sine_of_rest(console_less_half_turns(angle, n - 0.5), n);
}
#endif
