---
title: Hoisted addresses in the wrong order before a loop: the exit's test and store were inside it (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-25
---

A state machine in a GBA game, `do { .. } while (state != 3); D = 1;`, had every instruction right except two hoisted
addresses in front of the loop: the target computes `&rec[i].obj` first and `mov r4, r8` (`&rec[i]`) last, ours the
other way round. Written as `do { .. if (state == 3) { D = 1; break; } } while (1);` it is exact: 205 -> 0 by the
app's judge. The code emitted for the exit is the same.

The compiler's own dump (`agbcc -dL`) says why. An address with savings 1 and life 15 is "moved" when the loop has 58
instructions and "not desirable" at 62; it is then moved in the second loop pass, after the others. The exit's test and store,
counted with the loop, bring it to 61. So when only the order of hoists differs, count the loop's instructions in that
dump, and look for source that adds or removes a few that vanish later.

Tried without effect (205 each): the state as `u8` or `s32`, `state++` for the literals, a pointer local for the record,
`default: break;`, `for (;;)` with a plain `if (state == 3) break;`, `u16` locals for the call's arguments (62
instructions, but the order stays). A chained store `a = b = 0` gives the hoist order and swaps the stores (20).

One function. decomp-repair rule `thumb_loop_exit_store_inside` (#5593) makes the step.
