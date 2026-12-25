---
title: A switch with one value missing from its jump table needs that empty case written (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-25
---

What the function looked like: a GBA screen function with several `switch (language)` over 0 to 4. In one of them the
jump table's entry for 1 goes straight to the end of the switch, like the default.

What decides it: the number of `case` labels, empty ones included. Without the empty case there are four, and agbcc
writes a compare tree (`cmp r0, #2; beq; cmp r0, #2; bgt; cmp r0, #0; beq`). With `case 1: break;` there are five and it
writes the table (`cmp r0, #4; bhi; lsls r0, r0, #2; ldr r1, =table; adds r0, r0, r1; ldr r0, [r0]; mov pc, r0`). So a
short table with an entry that goes to the default address is evidence of an explicit empty case, which a draft that
lists only the cases with a body loses.

Measured: a 2,020-byte function, byte-identical with `case 1: break;`; with only that line removed it is 2,008 bytes and
621 of 1,010 halfwords differ (most of them moved code). A second function of the same game needed its empty cases
written before the default for the same reason.
