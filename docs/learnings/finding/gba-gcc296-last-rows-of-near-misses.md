---
title: The last rows of Thumb near misses under GCC 2.96: seven source shapes and one flag (GBA)
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: nine functions of one GBA cartridge, 22 to 70
instructions. Eight were left at 15 to 440 under the profile above, nearly all register and order rows; the ninth was new
(760 at the first compile). All nine, and their copies in the ROM's second half, are recorded as matched.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

| rows left | change | score |
| --- | --- | --- |
| `lsls r3, r4, #6; adds r0, r3, r0` with r0 and r3 exchanged | `f(p + n * 0x40, x)` as `p += n * 0x40; f(p, x)` | 15 -> 0 |
| r1 and r2 exchanged through a loop | `w += g->t[c].f + e` through `T *q = g->t; q += c;` | 80 -> 0 |
| `movs r0, #5` before a RAM function's `ldr r4, =D` | that one callee returns `s32`, not `void` | 60 -> 0, 440 -> 0 |
| `adds r0, r3, #0` before the `muls` it should follow | one result local for the `return -1` arms and the product | 65 -> 0 |
| `movs r1, #K` before `adds r0, r4, #0` in one arm only | `do { f(p); } while (0);` around the next call | 60 -> 0 |
| a parameter copied out of r1 at entry | the call's pool literal set in a local at the function's head | 370 -> 0 |
| `ldr r1, =D; ..; adds r1, #0xC0` against the sum in the pool | `u8 *q = D; q += 0xC0;` | 760 -> 0 |
| a global pointer loaded above the store before it | `-fno-strict-aliasing` added, no C change | 60 -> 0 |

What the compiler's dumps (`cc1 -da -fsched-verbose=5`) say:

- Result local: with `return a * b + K;` the sum is a value of its own block, tied to the product, so both sit in r0. A
  result set in two blocks is allocated by global.c, the product keeps r3, and the sum's own copy follows the `muls`.
- One arm out of order: both argument loads have the same priority, and the scheduler prefers the insn with more dependents.
  In that arm the next call takes one argument, so the old r1 has one dependent more (the call's clobber). Any
  `do { } while (0)` at the first or the next call evens the count. It is scaffolding: a macro there is a guess.
- Pool literal: a literal written in a call with stack arguments goes into a pseudo before those are stored. It takes r1
  while the parameter in r1 is still live. Set in an earlier block, it is propagated into the `r1 = K` that follows the stores.

Failed experiments that would otherwise be repeated:

- Several RAM callees: declare only the one whose rows are wrong. In one drawer the first alone is 0, all three 270.
- `(g->t + c)->f`, declaration order, a `u8` or `u32` index and a local for the inner record stay at 80.
- More than ten spellings of the product and sum in one block stay at 65; a symbol in place of the pool literal set at the head is 830.
- `-fno-schedule-insns`, `-fno-gcse` and `-fno-regmove`, each added alone, close none of the five they were tried on.

decomp-repair: `thumb_scaled_index_added_into_base_pointer`, `thumb_member_table_element_through_stepped_pointer`,
`thumb_pool_literal_argument_head_local` and the per-callee children of `thumb_long_call_callee_returns_word` (#5705).
`guard_shape`, `run_weight_scope` and `symbol_address_local` already gave the result local, the fence and the stepped symbol.

What is controlled evidence and what is one function: each row is one edit on one source. The row that needed
`-fno-strict-aliasing` is exact without the flag, from the same C, under a GCC 3.0 built from the pack's source, so there the flag
may only stand in for the right release (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md). The others
were matched by C under 2.96.
