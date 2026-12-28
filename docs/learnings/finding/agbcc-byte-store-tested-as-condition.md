---
title: agbcc keeps the byte test's own lsls #24 only when the store to a record member is the condition
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags: a 79-instruction GBA volume setter (agbcc
`-mthumb-interwork -O2`) doubles a value, stores it in a u8 field and adds 1 when the byte is not zero. The target keeps
the doubled word and tests its low byte with a separate shift: `lsls r1, r5, #1; strb r1, [r2, #7]; lsls r0, r1, #0x18;
cmp r0, #0; beq; adds r0, r1, #1; strb r0, [r2, #7]`.

The source change, and the measured result before and after (scores, the judge used): `p->vol = a << 1; if (p->vol != 0)
p->vol++;` became `if ((p->vol = a << 1) != 0) p->vol++;`, 840 -> 0 (the app's judge, exact bytes), with nothing else
changed. The registers of the whole function had followed from that one shift. From the older draft (a `u8 *` and a local),
the same store through a record member gave 170 -> 5, and the library's `reassociate` the last operand order.

Failed experiments that would otherwise be repeated:
- the member read back, `p->vol = v; if (p->vol != 0)`, with `v` computed in one step or two, or `(u8) v` as the test:
  840 each; the two shifts are folded into one, `lsls r0, r4, #0x19`;
- a `u8` local 990, an `s8` one 995, a `u16` one with a `(u8)` test 250, doubling the parameter in place 700;
- the local itself tested (`fl = a * 2; p[7] = fl; if (fl != 0)`): 170, no truncation at all, which is another program;
- the store as the condition through a plain byte pointer, `if ((p[7] = a * 2) != 0)`: 270, and 840 in the typed
  source. It folds to `#0x19` too, so the byte must be a record member (`((struct { u8 pad_[7]; u8 f_; } *) p)->f_`
  does it as well).

What is controlled evidence and what is one function: member against pointer, and store-then-read against store as the
condition, were each switched alone in the same source (840 against 0). The pass that decides it was not traced. One
function. decomp-repair's rule `thumb_byte_store_tested_as_condition` writes it from either draft.
