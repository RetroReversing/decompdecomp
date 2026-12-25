---
title: "GCC 2.96 on the GBA: a search for a free record is a plain for loop over a table reached by name"
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

A 32-instruction Thumb function picks one of several 0x6000-byte tables, walks its 0x20-byte records until one holds
0xFFFF in a halfword, and returns the index, or -4 for none. Its copy at another address in the ROM is the same code.
Both are recorded at 0, with no change of profile and no scaffolding.

Typed like its matched neighbour it was exact at the first compile:

```c
extern Rec D_table[][0x300];
p = D_table[state->slot];
for (i = 0; i < 0x2FF; i++, p++) {
    if (p->next == 0xFFFF) {
        return i;
    }
}
return -4;
```

From m2c's draft two edits are needed (isolated judge, the function's own profile):

| loop | table base as an integer literal | table base as a symbol |
|---|---|---|
| m2c's `loop_1:` with `goto` | 635 | 625 |
| a real loop | 355 | 0 |

- 355 with only register and order rows, the literal in `r1` for the target's `r2`, is the integer address. Swapping the
  operands, splitting the product and spelling the literal otherwise had all stayed at 355; `extern u8 D_table[];`
  closes it, on either side of the `+`.
- One shared return (`i = -4; out: return i;` with a `goto out` in the loop) exchanges the registers of the sentinel and
  the bound: 130. Return from the loop.
- `-O1` on the exact C is 550. `-freorder-blocks` makes no difference here.

No new repair: decomp-repair's `goto_backward_loop` (635 -> 355) and then the rule `thumb_scaled_index_literal_base_symbol`
(#5688, 355 -> 0) reach the match from the untouched draft. The second was newer than the library pinned at the time.
