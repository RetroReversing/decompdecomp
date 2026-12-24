---
title: A table dispatch loop with a local copy of a global cursor is exact from plain indexed C under SN GCC 2.8.1, not KMC GCC 2.7.2
kind: finding
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 46-instruction N64 function walks a global table of 8-byte records (callback, two u16 keys; a u32 record count) and calls
the matching record's callback with its index. A global display list cursor is copied into a local before the loop, written
back before each call, reloaded after it, and written once more at the end. Exact under
`-G0 -mips3 -mfp64 -O2 -mgas -meb -mhard-float` (also `-mfp32`; no floats). The project's default,
gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`, gives 2747 for the same source.

The source change, and the measured result before and after (scores, the judge used):

`gfx = cursor; for (i = 0; i < count; i++) { Entry *entry = &table[i]; if (entry->id == a && entry->type == b) { cursor = gfx;
entry->func(i); gfx = cursor; } } cursor = gfx;` with a typed record array: 0 (app judge). Indexing `table[i].id` directly
is also 0. An explicit stepped `entry++` pointer scores 1966.

From the machine draft's `loop: ... goto loop;` form under SN (2103), the library reaches 0 through a do-while form (2440,
worse on its own), then `pointer_walk_to_index` (320), `field_struct_view` (100) and `guard_counter_init_hoist` (0).

Failed experiments that would otherwise be repeated:

Earlier attempts kept the machine draft's M2C_FIELD reads and `goto` under KMC GCC (best 1880, a source that read the cursor
through a bogus pointer local), or rewrote the table as `u8 *` / `u32 *` (4454).

What is controlled evidence and what is one function:

One function. The compiler profile is per function; it says nothing about its neighbours.
