---
title: IDO 5.3 -O2 keeps the s16 conversion of a returned constant only behind one exit
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-24
---

An N64 effect-timer update of 84 instructions that returns 0 or 1 as `s16`. The target converts the constant on every
path (`sll $v0, $zero, 16; sra $t4, $v0, 16; or $v0, $t4, $zero`), and in the last arm twice in a row
(`sll $v1, $a2, 16; sra $t3, $v1, 16; or $v1, $t3, $zero`, then the return's own three).

**The compiler.** The copy out of a temporary is ido-5.3's. The same C, a word local set in three arms and returned as
`s16`, ends `sll $v0; sra $t8, $v0; move $v0, $t8` under ido-5.3 and `sll $v0; sra $v0, $v0` under ido-7.1 (controlled, one small
function). The scores of the saved best do not show it: 2695 under ido-7.1, 2760 under ido-5.3.

**The source**, scores of the app's judge under ido-5.3:

| step | score |
| --- | ---: |
| typed record, one exit, the word local set to 1 before the inner `if` of its arm | 1885 |
| set to 1 after the inner `if`/`else` | 470 |
| `k = 1.0f - d; x = 254.0f * k;` for `254.0f * (1.0f - d)`: the literal's load comes first | -10 |
| the last arm's constant 1 in a local set in a block of its own, stored and returned as `(t \| 0)` | 35 |
| the tested state and the constant 2 in such locals too: `$v0`, `$a1`, `$a2` in the target's order | 0 |

- One exit: `return K;` in each arm folds the conversion (5130). A word local set in every arm and returned once keeps it.
- `(t | 0)`: uopt folds the conversion of a constant it can see, also one copied from a local of an earlier block. It leaves
  `t | 0` alone when `t = 1;` stands in an earlier block, and `if (1) { t = 1; }` is enough to make one. No C a person would
  write is known to do this; the function's caller makes a virtual call, so the original was probably a C++ inline.
- From the draft's shape the last steps need `goto` to the one exit in the final arm too: falling into the label scored 785, not 0.

decomp-repair rules `narrow_return_single_exit_wide_local` and `state_ladder_constants_in_block_locals` take the saved best
2760 -> 1000 -> 0.

Failed experiments, all under ido-5.3:

- `ret = p->st = 1;`, and `ret = p->st;` after the store: a reload, `lh $v1, 0x68($a0)` (480). Casts, `s16`/`u16`/`u8`/`u32` temporaries,
  a nested `?:` as the returned value: folded, or worse.
- `static __inline` helpers (this C compiler inlines them at -O2): the conversion of an inlined result is kept only with a register
  copy or a reload beside it.
- The constant 2 or the state left as they were while the constant 1 is a local: 35, `$a1` and `$a2` exchanged.

One function. The reasons are read from ugen's listing (`cc -S`) of small variants, not from the compiler's source.
