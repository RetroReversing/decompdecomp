---
title: Two nested walks to a zero halfword are plain indexed for loops, not guarded do-whiles (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

## Symptom

A 64-instruction N64 leaf that clears flag bits in a table of 20-byte records and in the sub-table each one points at, both
ended by a zero halfword. Best 655 as nested `if (A[0].n != 0) { do { .. } while (A[i].n != 0); }`: the target works the
outer record's offset out again before the inner loop (three more instructions), and every register after it differs.

## Source change and measured result

```c
for (i = 0; A[i].n != 0; i++) {            /* 0 */
    A[i].f &= 0xF8;
    for (j = 0; A[i].sub[j].n != 0; j++) {
        A[i].sub[j].f &= 0xF8;
    }
}
```

`s16` counters. Exact as `for`, `while`, `for (;;)` with a `break`, and with the inner loop in a `static inline` helper; a
word outer counter with casts 930. The saved best's lead under `-O1` with both schedulers (220) was a false one: the exact C
scores 235 there and 0 at the function's own `-O2`.

## Automation

Nothing new: decomp-repair `typed_record_loops` reaches 0 from the saved best in one step (`prove_chain --families all`).
