---
title: A controller pak menu (SN GCC 2.8.1) typed from the target, its loop tests at the top, a ten-byte string copy, then compiled as C++
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

A 712-instruction N64 menu (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) that lists a controller pak's
files and deletes one. The saved best was m2c's draft at 10389 after more than 50 attempts: frame buffers as `s32` scalars, spilled
addresses as locals, character loops that never step. It was written again from the target, not tuned. The app's judge:

| edit | score |
| --- | --- |
| typed rewrite: libultra's 32-byte file state records, byte buffers, `for` loops, three nested do-whiles, a restart label | 3859 |
| the three loops with `slti; beqz` at the head and a `j` back as `i = 0; while (1) { if (!(i < n)) break; ..; i++; }` | 1449 |
| `strcpy(buf, "nine char")` for a `{ s32; s32; s16 }` record assignment (`lw; lw; lh; sw; sw; sh`) | 1049 |
| the drawing counter declared in its loop's block (spill slots in the target's order) | 1035 |
| own counters for the three other loops on `i` | 730 |
| own counters for the four character loops, and `redraw = 1; changed = 1;` in that order | 670 |
| the same source as C++ | 0 |

- The spilled values that are not locals (`&states`, `&exist`, `pak * 0x68`) are addresses GCC hoisted: write the subscripts in place. Their
  slots are numbered with the locals', so a counter whose slot lies between two of them is declared in an inner block.
- `sll; sra 16` of a stepped `0x220000` is an `s16` argument, `i * 10 + 0x22`.
- `__builtin_memcpy(buf, &G, 10)` gives the same code as the `strcpy` when the string is an extern.
- The last step is `docs/learnings/finding/sn281-cplusplus-front-end-lengthens-loop-lifetimes.md`.

decomp-repair: `for_loop_test_at_top` made the loop steps (3859 -> 2789 -> 1964 -> 1449, one loop at a time; all sites at once is worse,
4233), `record_copy_ten_byte_block` and `unit_as_cplusplus` (#5640) the copy and the last step. From 379 its counter families stop at 109:
no rule gives each loop its own counter when the loops stand in other loops (on the repair list, with the draft's rewrite).
