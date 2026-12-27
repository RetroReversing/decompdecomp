---
title: Taking both embedded member addresses ahead of the first call restores IDO's argument home and spills
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 153-instruction N64 motion update calls a helper to compute a double target, updates the owner's current value, then calls a scaling helper for each of two embedded members. Once the helper prototype and double readbacks matched, the source still scored 2175. IDO kept the owner pointer in `$s0` and used a frame of `0x88`. The target used a frame of `0x80`, spilled and reloaded the owner at its argument home, and spilled both member addresses independently. The candidate kept the first member address in a spill and loaded the second member's divisor directly relative to the owner.

Assigning both address locals above the first call gave 0 in the fast judge and the app's exact comparison. The only change was where the source took each member's address. Loads, stores, comparisons, and calls stayed in their original order. IDO still scheduled one address calculation after the first scaling call, matching the target. Taking only the first address early left the score at 2175.

Representing adjacent members as an array and using pointer arithmetic from its first element reached 1125. Indexing both members through the first array pointer reached 1774. Delaying the first address until its scaling call worsened the score to 2960. This is one controlled result for source placement and the corresponding frame, with two distinct record members and an unchanged owner pointer.
