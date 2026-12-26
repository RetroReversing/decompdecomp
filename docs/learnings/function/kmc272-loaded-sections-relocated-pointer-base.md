---
title: KMC GCC 2.7.2 -O2: a loaded file's sections relocated from a pointer base, entry pointers stepped in the for header
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 105-instruction N64 loader, `gcc-2.7.2-kmc` with the project's own flags (no profile change): it reads a header, allocates
and loads the rest, turns three sections' offsets into pointers, then does the same for each section's 16-byte entries.

Typed rewrite from the target: a `Bank { Entry *entries; u32 count; u8 pad[0x400]; }` indexed as `base[1]`, `base[2]`, and
`(void *) ((u8 *) base + ((s32) p - offset))` for each relocation. With `entry[i].data` in the loops 915 (the entry
pointers get registers of their own and a copy before each loop); with `for (i = 0; i < bank->count; i++, entry++)` and
`entry->data`: 0. All in the app's judge.

From the saved best (m2c's draft, 165) three edits matter: the base of the sum as a pointer (`addu $v0, $s0, $v0` has the
base first; alone 150), the two section addresses stored in the owner before the first relocation (alone 540), and the
first section's list read after the last relocation (alone 305). All three: 0, with the search's fences left in or out.
A plain typed rewrite that scores worse than the best is therefore no evidence against it: check the loops' cursors.

Library: decomp-repair #6554, rule `relocated_header_sections_pointer_base`, 165 -> 0 in one child.
