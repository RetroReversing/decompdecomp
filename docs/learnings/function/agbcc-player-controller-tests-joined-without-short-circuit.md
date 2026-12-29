---
title: agbcc eors/negs/orrs/lsrs beside lsrs/bics is a field test and a flag test joined with a bitwise and
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 628-instruction GBA player controller, best 5880 from shift pairs, masks in locals and literal addresses. Written once
from the listing with the matched neighbours' records it differed in one condition. The target computes two truth
values and one branch: `movs r1, #3; eors r0, r1; negs r1, r0; orrs r1, r0; lsrs r1, r1, #0x1F` for a two-bit field
that is not 3, `lsrs r2, r3, #9; movs r0, #1; bics r0, r2` for a clear bit 0x200, then `ands r1, r0; cmp r1, #0`.

- `c->f2 != 1 && c->fA != 3 && !(G & 0x200)`: two compares and two branches, 8890 (the frame loses a saved register).
- the same with the last two grouped in parentheses, or as `!(a || b)`: no change. `(~G & 0x200)`: 8735.
- `c->f2 != 1 && (c->fA != 3) & !(G & 0x200)`: 0.

Two bits cleared or set in one statement's worth of `ands`/`orrs` were separate bit-field assignments (`c->f2 = 1; c->f6 = 0;`),
and an address built as `subs r0, #0x14` from another pool address was a pointer to a member array beside a direct read
of the same record's first word.

Rule: `thumb_field_and_flag_tests_not_short_circuit` (decomp-repair PR 7905). Seen on one function.
