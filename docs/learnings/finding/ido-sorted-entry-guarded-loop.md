---
title: IDO stages the insertion key before a guarded list loop
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 55-instruction N64 function allocates a 56-byte record and inserts it in a sorted linked list. The target checks the starting pointer for null, loads the new entry's signed word key once, then compares it with each current node before advancing. It checks for null again at the bottom of the loop. The two final writes install the new entry through the preceding link and link it to the current node.

A typed array and record recovered the allocation stride and all field offsets. With the ordinary compound `while` condition, the typed version scored 720. Staging the new entry's key inside a nonnull guard and using a `do` loop with a strict less-than break scored 60. An equivalent goto form also scored 60. The app recorded a total improvement from 2660 to 60.

The remaining difference is the order of the pool base's `lui` and the `sh` that stores the incremented allocation count. The guarded traversal already matches. Eight equivalent postincrement source forms and IDO 7.1 with MIPS I scored the same 60. Adding `-g3` scored 640, and an explicitly preincremented index with modulo reconstruction scored 3815.
