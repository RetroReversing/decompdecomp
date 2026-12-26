---
title: A skip-the-sentinel guard before a scan loop reloads the member (GCC 3.0 Thumb)
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: observation
date: 2026-12-26
---

A 34-instruction GBA list scan: `if (p->type == 0) p++; while (p->type != 2 && p->type != 6 && p->type != 0) p++;`
(8-byte records). The target's skip branch lands on the load at the loop head; GCC 3.0 threads it past the load
(one branch row, score 10) for every plain spelling (for, do, goto, switch, comma condition).

Reading only the guard through `*(volatile s32 *)&p->type` is exact (10 -> 0, app judge). Under camelot-gcc (GCC 2.96)
the same source scored 480, so check the compiler first. A volatile member type (all reads) scored 220.
It is a lever that reproduces the code, not evidence the game wrote `volatile`. One function. Rule:
decomp-repair `step_guard_volatile_before_reload_loop`.
