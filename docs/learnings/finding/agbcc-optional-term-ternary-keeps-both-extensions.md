---
title: agbcc evaluates a sum's fixed operands before the test when its optional term is a ternary, and keeps both halfword extensions
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags: a 208-instruction GBA sprite writer (`agbcc
-mthumb-interwork -O2`) that adds an optional per-part offset to a halfword coordinate. The target loads the record's
member and sign-extends the masked value before the test, has only additions in the arms, zero-extends the sum once at
the join, and still sign-extends it where it is used:

    ldsh r2, [r7, r3] ; lsls r0, r6, #16 ; asrs r1, r0, #16 ; ldr r0, [table] ; cmp r0, #0 ; beq else
    ... ldsh r0, [r0, r4] ; adds r0, r2, r0 ; adds r0, r1, r0 ; b join ; else: adds r0, r1, r2
    join: lsls r0, r0, #16 ; lsrs r1, r0, #16 ; ... ; lsls r0, r1, #16 ; asrs r0, r0, #16 ; ands r0, r1

**The source.** One sum with an optional term, accumulated in the variable that held the masked value:

    y = data[k] & 0xFF;
    y += rec[i].y + (rec[i].yoff ? rec[i].yoff[j] : 0);

- GCC's fold distributes `a + (c ? b : 0)` over the `?:` into `c ? a + b : a`, at both levels here, and evaluates `a` once
  before the test. That is why the member's load and the extension stand ahead of the `cmp`.
- An `s16` local set once, from a mask, is known to be small, and combine drops its extension at the sum. Set twice (the mask,
  then the `+=`), it is not, and the `lsls; asrs` stays.
- The extension at the use probably stays because each arm narrows its own result and the two copies are merged only after
  combine. That is read from the output, not from a dump.

The source change, and the measured result (standalone judge; 0 in the app too): the sum in both arms of an `if`/`else` 7961;
the ternary, with the masked values in locals of their own 945; accumulated in `y`, or in both variables, 0. The saved best was
275, with an inline helper, fences and an unused local. decomp-repair rules `thumb_optional_term_sum_ternary` and
`thumb_masked_operand_local_accumulates`.

Failed experiments that would otherwise be repeated: `y = c ? base + t[j] + d : base + d` (the whole sum in each arm) keeps the
record's address in other registers and is far off; `d = data[k]; d &= 0xFF;` with a separate `y` changes the load to `ldsh`;
an inline helper with `s16` parameters gave one of the two extensions, never both, over some 3000 spellings. The callee's
return declared `u8`, as its own matched C has it, scores 300 here: the caller was compiled with `u16`.

What is controlled evidence and what is one function: the ternary and the accumulation were each undone alone. One function.
