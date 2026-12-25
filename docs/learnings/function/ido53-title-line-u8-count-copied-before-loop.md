---
title: IDO 5.3 -O2 title-line drawer: a loop bound copied from one saved register to another is a u8 count (885 -> 320 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 259-instruction N64 drawer (`aero-fighters-assaul` `drawShinyTitle`, was `func_8029678C`) that draws a line letter by
letter, each with a shadow, and brightens the letters near a moving position. Recorded under `ido-7.1` with a best of
8196. The 5.3 sign is the byte counter (`addiu $s0, 1; andi $t1, $s0, 0xFF; slt $at, $t1, $s4; bnez; or $s0, $t1, $zero`).
The bound: `addiu $s1, $zero, 0x12` right after the first call, then `or $s4, $s1, $zero` just before the loop.

The source change, and the measured result before and after (scores, the app's judge):

Typed C written from the target, under ido-5.3:

| Edit, in this order | Score |
|---|---|
| typed record, `for` with a `u8` counter, `s32 n = 0x12` set after the call | 3346 |
| `255.0` as a literal, `n * k` with `f32 k = 2.0f` (the target multiplies; `n * 2.0f` is `add.s`) | 1590 |
| word parameters for the callee given a float as a byte (`cfc1; ctc1; cvt.w.s` with no `andi`) | 885 |
| `u8 n` (or `u16 n`): the `or $s4, $s1, $zero` is the count's widening for the loop's compare | 320 |
| the alpha's field read first into the loop's own float local: `d = p->fade; f(.., (s32) (255.0f - d));` | 10 |
| the element as `((u8 *) G)[i]` (base first in the `addu`) | 5 |
| one more `f32` local, which holds `n * k` (frame 8 bytes larger) | 0 |

From m2c's untouched draft the library gets there alone: 17261 -> 16588 -> 16291 -> 7281 -> 6706 -> 6692 -> 6567 with the six rules
of decomp-repair #5693, then `double_literal_global`, `ido_float_mul_two_int`, `goto_paths_written_out`,
`field_pointer_local_read_again`, `cached_field_read_inline` and `ido_cast_base_subscript`: 3928 -> 2608 -> 1555 -> 740 -> 5 -> 0.

Failed experiments that would otherwise be repeated:

- `u32 n`: 1080. The count as an initialiser at the declaration, before the call: 120 on the exact source.
- A new local for the alpha's field: 55, the loop's float locals take each other's registers; the clamp's local: 60.
- Every float value of the function in one local: 370.
- `*(G + i)`: no change from `G[i]`; `*(u8 *) ((s32) G + i)`: 615.

What is controlled evidence and what is one function:

One function. That the count's type decides the copy is controlled (only the type changed, 885 against 320). Why the field's
load shares the tested float's register is inferred from the scores, not read in uopt.
