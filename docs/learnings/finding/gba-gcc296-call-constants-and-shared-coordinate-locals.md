---
title: Call constants loaded too early, coordinates in the wrong registers: two GBA functions put aside for GCC 3.0 match under 2.96, one does not
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: three functions of one GBA cartridge whose notes said
"needs GCC 3.0". A: 28 instructions, order rows round two calls, no `-freorder-blocks`. B: 136 instructions, a `switch` that draws
a cursor, with the profile above. C: 120 instructions, two records on the stack and a loop, same profile.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0 for A, B
and their copies at another address):

| case | rows left | change | score |
| --- | --- | --- | --- |
| A | `lsls r2, r2, #3` before `adds r0, r4, #0; movs r1, #0`, and `ldr r1, =K` before `adds r0, r4, #0` | both calls through a `static inline` that forwards its parameters, both callees `void`, the shared address in one local | 120 -> 0 |
| B | `x`, `y` in r0/r1 where the target has r1/r2 and copies them down | the other arm's call written with the same two locals: `x = g->x + 0x10; y = g->y + 0x32; f(a, x, y);` | 3885 -> 755 |
| B | the second member's offset made above the first store, in r4 | `g->x = r >> 16; mask = 0xFFFF; g->y = mask & r;` | 755 -> 0 |

The rules:

- A constant whose cost is over 2 (`0x400`, a pool literal) goes into a pseudo ahead of the argument registers. As a parameter of an
  inlined function it is substituted straight into the argument register's own insn, so `movs`/`lsls` stay behind `r0`.
- With both argument loads tied, the scheduler takes the one with more dependents. After a callee that returns a word, `r1` has one
  more than `r0`, since only the next call clobbers it; after a `void` callee the two are even and the written order stays.
- A local used in several arms gets one register for all of them. A call that passes it as the second argument in one arm puts it in
  `r1` in every arm. When a pair sits one register too high in one arm, look for the arm where it fits. This was wrong the same way
  under a scratch GCC 3.0, so it was the C and not the compiler.

C still needs GCC 3.0. Plain typed C gives the target's instructions one for one under the scratch 3.0 `-O2` (compared as
text, not judged as bytes); under 2.96 it is 4250. The steps of gba-gcc296-frame-address-priority-of-gcc30 on both records and on a
member's address take it to 1255, with two places left:

- `sub sp, #K` after `movs r3, #0` at the head. A frame address for a high register is reloaded as a constant and an `add`. 3.0 joins
  them in a `define_peephole2`, before the second scheduler; 2.96 has a `define_peephole`, after it, so its chain is one insn longer
  and the zero goes first.
- `mov r3, sp; ldrb r2, [r3, #27]`, which 2.96 writes as `movs r3, #27; add r3, sp; ldrb r2, [r3]` when the record's pointer has no
  register.

Failed experiments that would otherwise be repeated:

- A: 140 combinations of argument types, return types, pointer locals and fences under four profiles, all without the inlines, never
  below 120. The inlines alone leave the second call wrong; `void` alone changes nothing.
- B: helpers for the draw calls, the calls repeated in each arm, a position record passed by value: `x` and `y` stay in r0/r1, or worse.
- C: `do { } while (0)` round the row updates changes nothing; 22 flags, and about 16,000 compiles of generated pointer placements and flags, got no
  further than those two places, or traded one for another (`-fno-gcse` with a block-local pointer fixes the byte read and breaks the
  loop's `add r3, sp, #0; mov r11, r3`).

decomp-repair #5721 has the three edits as rules: `thumb_two_constant_calls_forwarded`, `thumb_call_coordinates_in_shared_locals` and
`thumb_result_low_half_mask_after_high_store`.

What is controlled evidence and what is one function: each row of the table is one edit on one source. The scheduler's ranking and the
two peepholes were read in the compilers' sources and dumps. That the constant's pseudo comes from the call expander was read in the
`.rtl` dump. The inlines and the mask local are what this stand-in compiler needs, not proof of the original's C.
