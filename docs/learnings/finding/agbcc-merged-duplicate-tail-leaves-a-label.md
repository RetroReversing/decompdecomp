---
title: agbcc works a member's address out again after a block whose tail was merged with a later copy
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
families: thumb_shared_tail_copied_into_first_arm
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags: a 140-instruction GBA state machine,
`agbcc -mthumb-interwork -O2`. One arm tests `p->x`, then `p->y` two bytes on. The target has
`adds r0, r1, #0; adds r0, #0x5A` for the second address, ours `adds r0, #2`; and the target's last early exit stands
after the block both failing tests share, ours before it.

**The rule.** `reload_cse_move2add` (reload1.c) turns the second `base + offset` into a step from the first when the same
register holds both, and forgets every register at a label. So the longer form means a label stood there after reload
that is gone in the final code. Cross-jumping runs later (jump2): when two arms end in the same calls and stores it keeps
one copy, and the label that led round the first copy goes with it. A block that several failing tests reach was
therefore written once per test.

The source change, and the measured result before and after (standalone judge): `if (x > 0x38) { ...; if (x <= 0x87) {
s = 0x100; return; } } f(); s = 0x10; return;` 3050 -> 0 as `if (x <= 0x38) { f(); s = 0x10; } else if ... else if
(x > 0x87) { f(); s = 0x10; } else { s = 0x100; }`. The saved draft, with address casts, went 1740 -> 0 by the same edit.

Failed experiments that would otherwise be repeated: `goto` to one copy of the shared block (the layout comes right, the
address does not), the tests joined with `&&` and `||` (the two bounds fold into `subs; cmp; bls`), locals of any width
for `x` and `y`.

What is controlled evidence and what is one function: the pass was read in agbcc's source; undoing the duplication
brings the difference back. One function.
