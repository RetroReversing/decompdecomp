---
title: Direct float field reads restore IDO's double reloads in two update ladders
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 110-instruction N64 scene update takes two doubles from a helper's output pointers and applies one ordered sign-and-range update to each of two float members. Correcting the helper's four-argument signature and declaring its two full double output locals lowered the initial score from 4507 to 2515.

The 2515 candidate captured each float member in a shared `f32 current` local and used it in every arm. The target reloaded each double output into separate registers at the start of the arms. IDO's snapshot version instead generated four extra `mov.d` copies and additional scheduling and register differences. Repeating the appropriate member access directly in each condition and addition gave 0 in the fast judge and the app's exact comparison. This kept the comparisons ordered and kept the outputs in double precision until each float store.

Two separate float snapshot locals still scored 2515, as did explicitly nesting the final `else if` arms. A compound update with the original snapshot guards scored 3315. Reversing the order of the two double output local declarations scored 3363. This is one controlled comparison with ordinary nonvolatile members and no intervening calls or stores before the use each repeated member access replaces.
