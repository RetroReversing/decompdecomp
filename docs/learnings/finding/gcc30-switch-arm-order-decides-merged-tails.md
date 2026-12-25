---
title: The order of a switch's arms decides which equal call tails GCC 3.0 merges (3760 -> 0)
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

A 600-instruction GBA text-editor key handler: a `switch` with a nested `switch` in most arms, five of which end in the
same calls (`movs r0, #1; bl refresh; bl getPage; movs r1, #1; bl setBank; b` to the common exit). The target shares one
copy between four arms and keeps the fifth arm's own. With every instruction of the arms right, ours merged all five
(3760). Moving that one `case` from the middle to the last place of the switch, with no other change, matched it (0).

The likely reason, read in the compiler's `jump.c` but not traced: cross-jumping takes each jump and compares the code before it with the code before
the label it goes to, then with the other jumps to that label. The last arm sits right before the common exit label, so
the position of the arms in the text decides which copy is compared first and which one is kept.

What did not help: `return -1;` in place of `break;` in the arms (every combination, best 640 to 920), the order of the
nested cases, and a local for the call's result (it unmerged the tail but changed the registers).

Rule: when all arms are right and only a call tail is merged or duplicated differently, try each arm in the last place
of the switch before changing any arm. The case numbers are no guide: this one is not the highest. The family
`switch_case_order_repairs` reorders arms, but none of its 16 proposals for this switch had this arm last (best 3760);
the extension is requested on the repair list.
