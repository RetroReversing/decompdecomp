---
title: Word reads through a byte parameter rise above global stores only as record members
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 171-instruction N64 function that copies a parameter record into scalar globals and a light table, best 1035. The target loads the
next call's global argument and two words of the record above the first `sb` to a global; ours kept them below. The saved best read
the words as `*(s32 *) (arg1 + 0x40)` from a `u8 *` parameter.

The app's judge, standalone, each from the saved best: both reads as record members 0; the read at 0x40 alone 555, the one at 0x44
alone 1695; the globals as one record with the reads left raw 1035; the two statements swapped 1800.

A typed rewrite with the light table as a record was 0 at the first compile too. Before this no family improved on 1035. Controlled:
decomp-repair `global_array_member_read` (#6521) takes both reads in one child, 1035 -> 0.
