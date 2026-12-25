---
title: A segment test over a model part's display list: a continue in the command loop, and the cap read through a second symbol
kind: function
compiler: IDO 5.3 -O2 -mips2
evidence: verified
date: 2026-12-25
---

`func_80219500` (N64, 417 instructions) tests a segment against one model part: its bounding box, or every triangle of
its display list. Recorded as `ido-7.1` in the project; the exact C is `ido-5.3 -O2 -mips2 -G 0 -non_shared
-Xcpluscomm -Wab,-r4300_mul` (0; the same C is 2830 under 7.1). Scores are the isolated judge's; the app recorded the
match at 0. Prototypes and record types came from the matched functions that call the same helpers.

What each thing is worth, undone alone in the exact source:

| undone | score |
|---|---|
| the cap read through the name whose address is passed (`hits >= gCap` and `grow(.., &gCap)`) | 5335 |
| the command pointer set and put in the cached segment in one statement, not two (`cmd = dl; cmd \|= 0x80000000;`) | 1405 |
| the vertex numbers' fill counting before it takes the base (`count`, `base`, `first`) | 690 |
| `if (n - first != 0) { return n - first; } return -1;` with the difference in a local | 415 |
| both `for (..) a[j] = ..;` fills on two source lines | 300 (the first alone: 120) |
| all three vertex index divisions on one source line | 150 |
| an `else` for the triangle arm, not a `continue` in the vertex arm | 90 |
| `while (1)` with the step before the `continue` and at the end, not in a `for` header | 10 |

No difference (0 both ways): the three divisions on three lines or on two, and the run's first slot in a local or
written in the subscript.

**The cap.** The target loads the cap with its own `lui`/`lhu` and builds its address again for the call. One symbol
used both ways has its address kept in a register instead. No cast or record on the one name helps (5230 to 5335); a
second name does, here the cap as a member of the configuration record that contains it.

**The draft was wrong, not only unmatched.** The command words are at physical addresses, and the splitter pairs their
`lui 0x8000` with the loads and the step: `%lo(D_80000004)($s4)`, `addiu $s4, $s4, %lo(D_80000008)`. m2c then reads the
first word twice and never steps. Look for `D_8000000x` in a listing before trusting such a loop.

m2c's draft now reaches 0 with the repair library's rules (RetroReversing/decomp-repair#5929) and one edit by hand, the
cap's second name.
