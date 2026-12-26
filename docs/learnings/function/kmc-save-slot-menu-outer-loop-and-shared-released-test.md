---
title: A save-slot menu: a real outer loop round the restart, an s16 step from an s8 call, and which of two constants is set last (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 427-instruction N64 save-slot menu (KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`, the function's own profile, unchanged): four
slots, three items (load, copy, delete), a yes/no question, and a set-up that runs again when the pak reports an error. The saved
best (18392) was m2c's untouched draft: `loop_1`/`loop_5`, 25 `block_N` jumps, the 32-byte save copied through eight `spXX`
words, and a result read from `unset_v0`.

The source change, and the measured result before and after (scores, the judge used):

Written once from the target with the prototypes and the `static inline u8 released(void)` of matched neighbours, judged with
`fast_judge.py`; the app recorded the 0.

| source | score |
|---|---|
| first typed compile, a `goto` back to the set-up | 10882 |
| the step an `s16`, `if (copying) { if (src == slot)`, the arms as `if (ask) .. else if (!menu) .. else ..` | 2927 |
| the set-up and the endless loop inside a `while (1)`, left by `break` | 325 |
| the step in both arms (`if (dir != 0) { slot += dir; } else { dir = 1; slot++; }`) | 20 |
| `dir = 1;` before `slot++;` | 10 |
| `copying = 1;` before `menu = 0;` | 0 |

- The outer loop: with a label and a `goto`, loop.c sees one loop, the constants stay inside it, a flag loses its saved register and
  gets a frame byte (frame 0x78, not 0x70). A real loop round both gives the target's 1 made again in `$t0` at each use.
- `sll 24; sra 24` after the call and `sll 16` where the step is tested: an `s8` function, its result in an `s16`.
- The last row, `beqz $v0, L+4; move $s2, $zero` over a call with `li $s5, 1` in its slot (ours jumped to L, whose first instruction is
  the same `move`). reorg.c fills the slots of calls first, from the instruction just before. With `menu = 0` last, the call takes
  it; `copying = 1` is live at the branch's target, so the branch finds nothing on its own side, takes the `move` at L and jumps
  past it; relax_delay_slots then drops the call's copy as redundant and the slot is filled again with the `li`. With `menu = 0`
  first, the branch takes it from its own side and keeps L. So a branch that jumps past an instruction equal to its slot can say
  which of two constants in the other arm was written last.
- A menu flag is a `u8` though the target passes and combines it without `andi`: every set is 0 or 1, and combine drops the mask
  everywhere but in a plain test.

Each edit undone alone from the exact source: the `goto` 2972; `s8` step 585; `if (copying && src == slot)` 1060; the arms as
`else if (menu) .. else ..` 5505; the shared `slot += dir` 225; the arms of `dir == 0` the other way round 360; either pair of
constants swapped 10.

The library's `nested_guard`, `branch_polarity`, `branch_orientation`, `typed_member_slide` and `call_result_above_store` close five
of these from the exact source with one edit undone. The other three, and the flags as m2c writes them (`s32`, `& 0xFF`, `&` and `|`
for `&&` and `||`: 1775), are decomp-repair #7308: `restart_label_before_endless_loop_outer_while`, `signed_byte_call_result_kept_s16`,
`zero_step_default_into_both_arms`, `m2c_literal_flag_words_masked_tests_u8`. From m2c's untouched draft the library does not get
there: its goto tails have to be opened first (a repair request), and from that source the greedy chain reached 5117.

Failed experiments that would otherwise be repeated:

- `menu = 0;` once above the test, for both arms: 435 (it is moved to the block's head, and the register order of two flags turns round).
- `menu = 0;` after the save is copied: 100, one instruction more.
- The flags narrowed to `u8` with m2c's `&` and `|` kept: 1880, worse than the 1775 of the words; `&&` and `||` with them: 0.

What is controlled evidence and what is one function:

One function. The scores are exact-judge measurements; the delay-slot explanation was read in the compiler's source (reorg.c) and in this
function's `.jump2` and `.dbr` dumps, the loop's in the two frames only.
