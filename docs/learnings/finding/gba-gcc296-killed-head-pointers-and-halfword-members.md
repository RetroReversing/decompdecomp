---
title: "GCC 3.0 code judged under GCC 2.96: addresses copied from a low register before a loop come from locals that are set again, and halfword members go through their address (GBA)"
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-strength-reduce
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 106-instruction Thumb key-repeat routine, a leaf with two
count-down loops over ten halfword counters. Its head makes each address in a low register and copies it: `ldr r4, =G; ldr r2, [r4];
adds r1, r2, #0; adds r1, #0x92; ... mov ip, r1; ... adds r6, r0, #0; mov r8, r4; mov lr, r1; adds r4, r2, #0`. A stored zero
comes from the pool (`ldr r3, =0x00000000; strh r3, [r0]`), and the counters are read as offset plus base, `ldrh r3, [r0, r4]`. Plain
typed C was exact at the first compile under a scratch GCC 3.0 `-O2` (gba-gcc-296-near-misses-are-gcc-30.md).

The source change, and the measured result before and after (scores, the judge used): the isolated judge under 2.96; the app then recorded
0 for the function (saved best 6960) and its copy at another address (6045).

| step from the plain typed C | score |
| --- | --- |
| none (this row and the next without `-fno-strength-reduce`) | 5075 |
| scalar halfword members as `*(&g->f)`, and `g->n[i] -= 5` as `{ s32 v = g->n[i]; v -= 5; g->n[i] = v; }` | 1915 |
| with `-fno-strength-reduce` from here on: both loops `do`-`while` from 9 down, byte offsets stepped by hand, the member test read again | 2020 |
| the global's address, the state pointer and the two member addresses in head locals, copied to the loop's locals, the head ones then set to 0 | 655 |
| the global's address copied first, the counters as `*(u16 *) (off + (u32) g)` | 650 |
| a local for the table in each loop, and the same head for the second loop | 60 |
| `x = *z` through a stepped `z = g2` before the store's address | 0 |

The rules, read in the dumps (`-da`) and the source:

- A copy `held = p;` is undone by copy propagation when `p` never changes again: the loop then uses `p`, one register does both jobs and every
  later register moves. A dead `p = 0;` after the copies makes `p` unavailable in the loop, so both stay. No code comes out.
- `p = s + 0x92` lets the address prefer the stack pointer's class (`pref STACK_REG` in `.lreg`): the add has a `k` alternative whose
  constant letter takes any value up to 508. local-alloc finds no such register, global.c allocates it last and it lands in `ip`.
  `p = s; s++; s--; p += 0x92;` keeps the add on one register, which prefers a low one; the steps vanish.
- The order of the copies sets the lives, and with them the priorities: the global's address first, then the member addresses, the state
  pointer last.
- A halfword member access expands as a bit-field one in 2.96. A stored constant is then a word (`movs r2, #0`), and `-= 5` adds 0xFFFB from the
  pool; a dereference and a word local give the target's `ldr` and `subs r3, #5`.

Each lever undone from the exact source: no 0s in the head locals 3105 (only the member addresses' left out 3270, only the global's
address's 890, only the state pointer's 660), none in the second loop's 900, no step in the head 1500, none in the second
loop 50, the table named in the loop 270, base before offset in the first loop 25, strength reduction left on 655.

Failed experiments that would otherwise be repeated:

- The byte offset or the base written out for one loop, with strength reduction on: it folds the base into the offset again (2465 at best).
- Only the two member addresses in head locals, set to 0 after, with the state read from the global each time and no step: 4120.
- 840 orders of the head's copies without the dead step: none below 4220.
- The global read again at the top of the first loop (`b = G;` for `b = g;`): 5805 on an early form with the head step, 3260 put into the
  exact source.

What is controlled evidence and what is one function: each undone lever is one edit on one source. The register classes and lives were read in the
dumps, the allocation order in `local-alloc.c`. The zeros and steps are scaffolding for the stand-in compiler, not the original's C.
decomp-repair #5775 has the member and step edits as a rule, `thumb_halfword_members_deref_word_step` (5075 -> 1915); the head locals are on the
repair list.
