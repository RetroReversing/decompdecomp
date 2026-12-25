---
title: "GCC 2.96 -O1 with -fforce-mem keeps indexed loops whose constants sit in high registers; a do-while(0) around an argument fetch fixes its order (GBA)"
kind: finding
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fschedule-insns2 -fforce-mem
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: Thumb functions of a game built with GCC 3.0
(gba-gcc-296-near-misses-are-gcc-30.md), judged with GCC 2.96. Their loops keep an index beside a counter, with the bases in registers:
`movs r7, #0xa0; lsls r7, r7, #19; mov r8, r3; mov fp, r4` before the loop, `strh r3, [r1, r7]; mov r4, r8; strh r3, [r1, r4]; adds r1, #2`
in it, and a multiply by 12 as `movs r3, #0xc; muls r3, r2, r3`.

Under `-O2` GCC 2.96 turns the index into stepped pointers and the multiply into shifts and adds. The profile above keeps both.

The source change, and the measured result before and after (scores, the isolated judge; the app then recorded 0):

| final C of | this profile | -O1 -freorder-blocks -fgcse -fschedule-insns2 | -O2 -freorder-blocks |
| --- | --- | --- | --- |
| a 110-instruction screen set-up with a two-buffer palette copy | 0 | 1315 | 700 |
| a 92-instruction save writer, eight calls and two early returns | 0 | 0 | 200 |

A third function and its copy (4170 and 4060 before) also matched with this profile.

Edits that go with it:

- The copy loop with both bases in locals and one byte offset: `*(u16 *) (o + (s32) d) = *(u16 *) (o + z) = *s; s++; o += 2;`. The
  subscripted form scores 970; this one 150 with the second base in a local and 60 with both. The order of the locals' first writes sets the last row: the outer counter first (`j = 0; d = ..; z = ..; t = ..;`)
  60 -> 0; the 23 other orders of these four writes score 60 or more.
- The multiply as `k = 12; k *= p[n];`, then `k += (s32) table; s = (u16 *) k;` to add the table second.
- A step written before the test: `buf = p + K; if (sum < 0) return 0; sum += f(2, buf);` puts the pool load above the compare (1020 -> 210).
- `t = ~s; r = t >> 31; goto out;` with the failing arm after it and one `return r` gives `mvns r3, r4; lsrs r0, r3, #31`. `return s >= 0`
  takes r0 for both (10 rows' points left).

The fence, in two functions: a load or copy for a call's arguments is moved by the second scheduler past the steps beside it.

- `p++; out = f(out, g->args[n++]);` -> `{ s32 v; do { v = g->args[n]; } while (0); p++; n++; out = f(out, v); }` at all three calls:
  180 -> 0 under `-O2 -freorder-blocks` (the before form is exact under GCC 3.0).
- `f(p, G, 0xA4);` -> `k = 0xA4; do { w = p; } while (0); f(w, G, k);` in the save writer: 200 -> 0.

Failed experiments that would otherwise be repeated:

- In ARM mode (no `-mthumb`) on a 101-instruction glyph drawer, 840 is the best found (335 under GCC 3.0, registers and order only). 2.96 merges the
  parameter's copy into the first subtraction (`mov lr, r3; subs lr, lr, ip` -> `subs ip, r3, ip`; see param-recopy-needs-a-label.md) and places the
  `ldrbeq; beq` arm out of line. 17 shapes of that test, `__builtin_expect` (an extra compare), a repeated `if` with `-fno-thread-jumps`
  (1380) and 68 flag sets did not bring either back.

What is controlled evidence and what is one function: each profile column is one source under three profiles. The fences and the offsets kept in
locals are scaffolding for the stand-in compiler. The profile and the fence are on the repair list.
