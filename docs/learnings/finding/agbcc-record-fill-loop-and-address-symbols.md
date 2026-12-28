---
title: agbcc: a byte-record fill loop and address symbols match together, not as address locals and hoisted constants
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags: a 118-instruction GBA set-up function,
agbcc -mthumb-interwork -O2. A loop fills four 4-byte records at a work-RAM address, one byte of each by a test of the
counter against an `s8` parameter; then come stores to globals and calls that take fixed addresses. The target loads
four addresses used only after the loop into `r9`, `r8`, `r7` and `r12` before it, then the sign-extended parameter
(`lsls #0x18; asrs #0x18`), the table's address, `movs #0` and `movs #1`.

The source change, and the measured result before and after (scores, the judge used): agents had copied the target's
order into the C (locals for the four addresses, the bound, the base, the zero and the one, set before a `do`/`while`
with an `s32` counter) and stopped at 95, 19 register rows. The plain loop is exact, 0 in the app:

    for (i = 0; i <= 3; i++) {   /* u8 i */
        if (i <= arg0) TABLE[i].b = 1; else TABLE[i].b = 0;
        TABLE[i].a = 0xC; TABLE[i].c = 0; TABLE[i].d = 3;
    }

with every address used by name (`extern u8 D_X[];`, or `&D_X`) and no local for any of them. From the first m2c draft
two decomp-repair rules get there: `thumb_two_arm_byte_record_fill_for` (5355 -> 4630) and
`thumb_all_fixed_addresses_as_byte_symbols` (then 0; the other order is 4395, then 0).

Failed experiments that would otherwise be repeated (isolated judge):
- the plain loop with the four address locals kept: 510; the 95 source with only those locals dropped: 1555. Each half
  alone is worse than 95.
- an `s32` counter: 2945. The two arms swapped under `i > arg0`: 210.
- the table as `u8 [][4]` where the record array scores 0: 6930.
- addresses as integer literals: 4630; symbols for only the dereferenced ones: 5045 to 5450.
- `prove_chain --families all` on the 95 source: 70 with `fence_depth_plan`, then nothing in 400 judged.

What is controlled evidence and what is one function: one function, exact in the app's judge. The scores isolate the
edits; which pass moves the addresses above the loop was not traced. When a draft's loop holds hand-set zero, one,
bound and base locals and only register rows are left, write the plain record loop and address symbols together first.
