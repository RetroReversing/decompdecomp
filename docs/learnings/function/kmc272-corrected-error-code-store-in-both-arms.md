---
title: A corrected error code keeps its branch when the store after it is written in both arms
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 195-instruction N64 controller-pak function whose saved best (210) was wrong: `err = -9; f(); err = g(); h(); if (err == 2) { err = -1; }`
lost the -9. With the question in a local of its own the program is right and scores 1920: jump.c turns `x = A; if (c) x = B;` into a
store-flag (`xori; sltiu; negu`) when both are constants and every bit of one is set in the other (-9 and -1), and it finds the first
set across the calls between (`reg_set_last`). The target branches: `beql $s0, $s4; addiu $s7, -1; j; nop`.

Written with the store that follows, and its `break`, in the arm too (`if (t == 2) { err = -1; G = 0; break; } G = 0; break;`), the
set no longer stands alone before the join: 0 (the app's judge). The test the other way round and a `switch` with both arms are 0 too;
a one-case `switch` with the store shared stays at 1920. Cross-jumping merges the two stores after registers are given out.

Controlled: decomp-repair `constant_arm_shared_store_copied` (#6573) makes 210 -> 0 and 1920 -> 0 in one step.
