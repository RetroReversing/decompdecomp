---
title: Tied outputs, not plain inputs, put constants in r0, r1, r2 for an allowed asm bx (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-25
---

What the function looked like: a GBA flash writer that ends by jumping to a routine in work RAM and never returns:
`movs r0, #32; movs r1, #1; ldr r2, =0x3001000; bx r2`, then an epilogue nothing reaches. C through a function pointer
prints `bl _call_via_r2`, so the `bx` alone needs inline assembly (`needs_inline_asm`, `never_emitted`: the app tells a
jump to a constant address from the `pop {r0}; bx r0` every interworking function returns with).

The evidence needs plain C that is equal everywhere else, in this order too. A call through the pointer, or a direct call
given the address as a third constant, loads r2 first. An inline function around the direct call keeps the order:
`static inline void jump(s32 a, s32 b, void (*f)(void)) { jumpTo(a, b, f); }`, called `jump(0x20, 1, ADDRESS)`: only
the `bx` differs.

The statement that matched, with locals `a`, `b` and `f` set in this order just before it:

    asm volatile("bx %2" : "=r"(a), "=r"(b) : "r"(f), "0"(a), "1"(b));

Why the outputs: a local set once to a constant and used once is replaced by the constant, and reload then hands out
registers in rotation from the last one it used. `asm("bx %2" : : "r"(a), "r"(b), "r"(f))` gave r1, r2, r0, and so did
naming an operand several times (dump: the three sets are deleted in `.lreg`, new ones appear in `.greg`). An operand
that is also an output is set twice, stays a register of its own and is allocated in order. The jump does clobber r0
and r1, so the outputs say something true.

Failed, all in the same function: outputs for all three (r2, r1, r0); for only `a` or only `b` (the registers of the
whole function move); only `f` (its load comes first); the statement inside an inline function (likewise moves them).

Measured: 2910 through the pointer, 2860 with the inline call, 0 with the statement, by the app's judge on a copy of the
project; the copy of the function in the game's second program does the same. Controlled: each variant changed the
operand list alone. One function's body: which list wins depends on the registers live there.
