---
title: walks of a record table and its rows, typed all at once, with s16 bounds and a counter of the first nest's own (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

One N64 function of 176 instructions, scores from the app's judge, 5245 -> 0 with no profile change. It clears the low
bits of a flag byte in every record of a table and in every row the record points at, sets bit 0 in the first `a`
records and `b` rows of the next one, and writes a save byte when it changed.

**The table is one record array.** m2c's draft splits it over three symbols (the table, its member at +2, its member at
+0x10) and writes guarded `do`/`while` loops over byte offsets. It also tests the keys as words where the target has
`lhu`, so it is another program. The source is two record levels and plain loops:

```c
for (i = 0; T[i].key != 0; i++) {
    T[i].flags &= 0xF8;
    for (j = 0; T[i].subs[j].key != 0; j++) {
        T[i].subs[j].flags &= 0xF8;
    }
}
```

Typing the loops only pays when it is done everywhere: the first nest alone 5595, the others alone 5785, all of them
through a cast of the old scalar extern, `((Ent *)&T)[i]`, 6300; with `extern Ent T[];` 1100. The rest of the function
written plainly (no m2c field macros, the result returned in each arm): 495.

**From 495, two edits:**

- The two bounds are read from byte arrays into `s16` locals, not `u8` (495 -> 30). With `u8` the caller-saved copy
  gets an `andi 0xff` after the next call and the load leaves its delay slot. `s32` is worse than `s16` (220 with the
  other edit made).
- The first nest has a counter of its own (30 -> 0). With one `i` for both nests the counter and its shifted copy swap
  `$a3` and `$t0`. A separate local, a block with its own `i` and `j`, and a `static inline` helper are all exact.

Tried and worse: the later loops in a `static inline` with `u8` parameters (560; 305 with `s16` locals passed in),
`s32` parameters (220), both nests in one inline function (1180 to 2400).

Existing decomp-repair families make every step after the typed loops: `narrow_unmask`, `masked_local_narrow`,
`loop_counter_block_scope` (495 -> 250 -> 30 -> 0). The typed loops themselves are on the repair list.

This is one function; the counter's register effect was not isolated in a controlled case.
