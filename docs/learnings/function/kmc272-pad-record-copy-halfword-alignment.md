---
title: KMC GCC 2.7.2 -O2: a six-byte record copied with lwl/lwr and lh is a halfword record, not a packed word and a halfword
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 51-instruction N64 controller-pak check, `gcc-2.7.2-kmc` with the project's own flags (no profile change). It copies a
six-byte pad record from one global to another (`lwl; lwr; lh; swl; swr; sh`), then tests a button.

The saved best (258) spelled the record as `{ packed u32; s16 }`: the same moves, but a frame of 0x30 for the target's
0x20 and `padButtons.w.w & 0x1000`, which reads the halfword at offset 2 where the target reads offset 0: a wrong
program with a low score. The record is libultra's `OSContPad`, `u16 button; s8 stick_x; s8 stick_y; u8 errno;` (six
bytes, alignment 2; the callee that fills it copies `contNumPads * 6`). `G = H;` on that type and `H.button & 0x1000`:
258 -> 0 at the first compile, in the app's judge (`fast_judge`, confirmed by `compile_and_diff`).

The sign: stack rows only, all by the same amount, in a function with an unaligned block copy. Give the record members of
its real alignment before trying anything else. Library: decomp-repair #6510, rule `packed_word_half_record_as_halfwords`,
reaches 0 from the saved best in one child.
