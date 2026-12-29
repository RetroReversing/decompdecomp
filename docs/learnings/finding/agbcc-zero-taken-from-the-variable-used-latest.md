---
title: which zeroed local agbcc stores as 0 tells which local the source mentions last
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

A 9352-byte GBA stage loop zeroes five locals at the top of its loop (`savedNext`, `panelIdx`, `hasPanels`, `hasMenu`,
`exitMode`, all on the stack) and then stores 0 into byte globals. The target takes those zeros from different slots:
`add r1, sp, #0x34; ldrb r1, [r1]; strb r1, [r0]` (hasMenu) in the first block, `add r2, sp, #0x38` (panelIdx) in the
blocks after one that sets hasMenu. The compiled C took every one from `savedNext`, `add r1, sp, #0x6c`.

Rule (`make_regs_eqv` in `cse.c`): registers holding the same value form one class, and the one cse writes in place of
the others is the one whose last mention in the function (`REGNO_LAST_UID`) is latest, when that is past the block. When
the first choice was set to something else, the next latest is used. So the slot a zero is read from gives the order of
the last mentions in the source, and mentions that produce no code count, because flow deletes them after cse.

Controlled: `savedNext` is reset again after the loop, visibly in the target, so the source has to mention `panelIdx` and
`hasMenu` after that. Writing the whole reset there, `panelIdx = 0; hasPanels = 0; hasMenu = 0;` beside `savedNext = 0;`,
gives the target's bytes (standalone judge 0); without it 117665, with the saved zero in r10 as well. `panelIdx`
alone leaves 2 rows, `hasMenu` alone 21, `hasPanels` or `exitMode` alone 23, so the two that matter can be read off the
target and `hasPanels` is only there because the block at the top resets it too.

Those assignments are never read. The task did not allow assignments that do nothing, so it was left open at first; the
user then approved them, and the app judged the exact source byte-identical. A function with this symptom most likely repeated its reset block. The same
function also has a 4-byte frame slot (`[sp, #0x24]`) nothing uses, which an unused local reproduces.
