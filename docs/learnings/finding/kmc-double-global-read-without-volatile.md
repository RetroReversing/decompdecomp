---
title: "A global loaded twice in a row needs no volatile: read it once as a record member and once as an array element"
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

**Function.** A 28-instruction N64 table lookup (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`). The target loads one
global pointer twice (`lui; lw $a2` and `lui; lw $v0`) with no call or store between, for the `lhu` of an offset and for
the `addu` that adds it. The saved best (225) declared the global `volatile`.

**Change.** The global is declared as an array of pointers. One read is `G[0]`, the other goes through a one-member
record laid over the same symbol: `((Head *) G)->p + G[0]->off`. Both loads stay, with no `volatile`.

**Second half.** The linear search after it was a guard, a bound read ahead and `for (;;)` with `return NULL`. Written
`while (k != p->key) { i++; p++; if (i >= G[0]->count) { p = NULL; break; } } return p;` it is exact.

**Measured (decompdecomp's standalone judge; the match confirmed by the app).** Search loop alone, `volatile` kept:
225 -> 0. `volatile` gone alone: 225 -> 225. Both: 0.

**Worse or no help.** With the offset's read kept in a local first (`b = G[0]; p = ((Head *) G)->p + b->off`, or the
record read first), one load is gone: 445. The bound taken from a local read after the search's first test: 255.
`return NULL` inside the `while` keeps the 225.

**Evidence.** One function; why GCC keeps the loads apart was not read in a dump. Rules in decomp-repair:
`volatile_global_header_reads_record_and_element`, `guarded_record_search_while_null_break`.
