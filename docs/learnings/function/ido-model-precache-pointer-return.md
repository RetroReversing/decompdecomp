---
title: IDO model precache uses the returned model pointer for both cache operations
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A 40-instruction N64 model precache routine searches paired 256-entry tables.
It returns an existing slot when the name matches. At the first vacant slot it
stores the name, loads a model, writes that returned pointer to the parallel
table, and passes the model's cache member to a helper. The raw draft scored
837 with the default MIPS II profile and 437 with IDO 7.1 MIPS I.

The loader receives the input name in `$a0`, and the caller uses `$v0` both
for the returned pointer store and as the base for the cache-member address.
The raw draft had declared that loader as returning `void` and represented
`$v0` as unset. A typed loader prototype, paired pointer arrays and cache
member expressed the proven dataflow. A single bounded `for` loop with two
explicit returns preserved the lookup and insertion tails.

The typed candidate matched all 40 instructions in the local judge under the
stated profile. The measured change was the complete typed replacement. The
contribution of each type and control-flow edit was not measured separately.

The app also recorded an exact trial, saved the per-function profile, and
reported the function matched at score 0. The save response itself reported
pending shared metadata, so the saved state was checked directly afterward.
