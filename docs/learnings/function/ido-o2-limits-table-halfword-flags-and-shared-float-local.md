---
title: IDO -O2, every register right and only the frame one word too large, with 0/1 flags in $s1..$s3: the flags are `s16` (26 -> 0)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

## Case

A 344-instruction N64 routine that prints a table of turn radius and rate: three limits, each printed once when a loop over nine speeds
passes it, and a line for each speed between them. 61 attempts had stopped at 3386. Written once from the target (record for the object, one
local a value, a `for`, literals for the rodata floats) it was 2369 at the first compile. The same source is exact under ido-7.1, ido-5.3 and
ido-7.1-ncc, so nothing here tells the compiler.

## Source changes and scores (exact judge, isolated; the app recorded 0)

| edit | score |
| :-- | --: |
| typed source, `0.278f * 0.278f` | 2369 |
| that constant read from the target, `0.077f` | 2074 |
| the third limit's product set before the next call | 162 |
| `g = t;` in the two blocks that only copy the limit (the local the last block's `if`/`else` picks), one flag set at its block's end | 26 |
| the three once-only flags `s16` for `s32` | 0 |

- **Flag width.** A local that lives only in a register still has a frame home of its declared width. Three `s16` flags take two words, three
  `s32` three, and no `andi` or `sll` shows it, because only 0 and 1 are stored. `u16` is exact too; `u8` leaves 9 (one word fewer).
- **The copy.** `g = t;` leaves no instruction, but without it the hoisted `1.0f` takes `$f26` and the limit `$f28`, the target's the other way round.
- **Which products are locals.** With the limits' products written out at every use the frame is right and two `cvt.d.s` are exchanged (10);
  as locals the registers are right and the frame is one word too large. The second was the way.

## From m2c's draft

10562 -> 1421 (decomp-repair `m2c_format_call_float_guess_doubles`: the first double of a `printf`-like call is lost when it waits in `$f20` or
`$f22` for `mfc1 $a3`) -> 162 (13 rodata floats written as literals, by hand) -> 86 (`m2c_sibling_blocks_share_choice_local`) -> 26
(`statement_slide`) -> 15 (`m2c_ido_flag_loop_names_and_halfword_flags`) -> 0 (`ido_spill_home_order`). decomp-repair #5813.

## Failed experiments

- The rodata floats left as `extern f32 D_X;` in the exact source: 717, with other registers and another frame. They have to be literals.
- `g` and `radius` declared in each block: IDO gives every block's locals homes of their own, so the frame grows (0xC8 for 0xA8), under
  ido-7.1-ncc too.
- One of the first two products a local and the other written out: the frame is not smaller.

## Scope

One function. The flag width, the externs and the block locals are controlled (the same source with that one change).
