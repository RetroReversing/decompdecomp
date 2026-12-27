---
title: A loop pointer's step in the for header or at the end of the body decides whether a skipped test's branch is inverted
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-27
---

What it looked like: a loop over records with a big `switch` in the body, whose arms start `if (near(p) && (flag ? 180 : 150) + rnd() % (flag ? 60 : 50) < now() - p->time)`. GCC folds the comparison into both arms of the conditional expression, so the test stands twice. At the first copy the target has `beqz $v0, skip; nop; j body; nop`; ours had `bnez $v0, body; nop; j skip; nop`, at each of three sites.

The source change: the record pointer stepped as the last statement of the body instead of in the header, `for (i = 0; i < n; i++) { ...; p++; }` for `for (i = 0; i < n; p++, i++) { ... }`. Fast judge, 1428 instructions: 1115 -> 65, all six rows of the three sites; with everything else matched, 1578 -> 0.

The inversion itself is reorg.c's `relax_delay_slots`: an unconditional jump right after a conditional one is folded into it when `mostly_true_jump` predicts the condition true. The labels and loop notes at the end of the body are what differs between the two sources; which note decides it was not isolated.

Failed on the way: `if (sum >= elapsed) break;` and guards with `||` (3365, the arms are cross-jumped), the comparison turned round or negated (no change), a flag local for the test (about 4000), the test in an inline helper (7375 and worse: the constant modulos become real divisions).

What is controlled evidence: moving the step back into the header gives 1578, and the library's `for_header_steps_to_body` recovers 0 from it. A small test with the same loop and one guarded test did not show the effect, so expect it only in a large body. The effect is not a general rule for every loop.
