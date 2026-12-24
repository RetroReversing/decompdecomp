---
title: A global zeroed as a one-element array stays above a later pointer load, and equality tests as `xori; bnez` (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

A 140-instruction screen setup: two record copies (0x30 aligned bytes and 0x2C0 bytes with the `(src | dst) & 3`
alignment test and `lwl`/`lwr` arm), a global cleared, a player byte and a mode word tested, a random table entry
passed on. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`, exact (isolated judge and the
app).

The source change, from the search's m2c draft (2970):

- both goto block-move loops are one record assignment each: a typed rewrite judged 4655, with struct pointers 1295
  (no block-move repair offered a child on the searched-over draft);
- the random call is written in every arm, `f(T[randRange(2)]);` / `f(T[randRange(2) + 2]);`: 1295 -> 460
  (`call_into_arms`);
- `extern s32 G[]; G[0] = 0;` instead of `extern s32 G; G = 0;`: 460 -> 20. With the scalar, the `sw $zero` sinks
  below the following load of a pointer's byte; with the array it stays above it (`unsized_extern_array`). Hypothesis
  for the reason, not checked in the compiler source: the scheduler's alias test lets a fixed non-struct scalar move
  past a structure access through a pointer, and not an array element;
- the last register rows (the first copy's base address `lui`/`addiu` in one register) went by staging the second
  copy's pointer separately: 20 -> 0 (`local_web_split`);
- the target tests equality as `xori $v0, $v0, 1; bnez` while a constant 1 is already in a register. `if (x == 1)`
  gives `li; bne` (605 with the first test alone); `if ((x ^ 1) == 0)` or a `static __inline__ int` comparing its two
  parameters gives `xori; bnez`. The matched source uses the inline predicate.

Failed experiments that would otherwise be repeated: `*(volatile s32 *)&G = 0` (no change), a local for the player
pointer (no change), `switch` on the mode (1415), `!(x != 1)` (1520).
