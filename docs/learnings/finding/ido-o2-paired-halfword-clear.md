---
title: IDO unrolls an eight-element paired halfword clear
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

In a 58-instruction N64 initializer, IDO clears two separate eight-element halfword arrays in two passes. Each pass clears lanes 1, 2, 3, and 0, alternating between the arrays. The final store fills the backward branch delay slot. The first cursor advances at the top of the pass, and the other advances just before the two lane-zero stores.

A single counted loop over eight elements produced that instruction order. The source declares both banks as bounded halfword arrays and writes the two corresponding elements once per iteration.

```c
for (i = 0; i < 8; i++) {
    first[i] = 0;
    second[i] = 0;
}
```

The project judge scored the previous saved source at 845 and the corrected initializer at 0. The previous draft mixed the two bank bases and the comparison endpoint and included a redundant argument to a helper. The corrected source uses the matched helper's single-argument declaration. Placing the observed four-lane rotation directly in a counted C loop scored 510. Writing two cursor loops with typed groups of four halfwords, before or after explicitly advancing the first cursor, scored 5220 in both cases.

The three loop spellings were compared under the same compiler flags and with the same corrected surrounding source. The match establishes this unroll shape for one initializer.
