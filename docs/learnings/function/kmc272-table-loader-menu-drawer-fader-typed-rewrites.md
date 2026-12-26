---
title: A table loader, a menu drawer and a fader, each written once from the target with records (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three functions of one N64 game (342, 450 and 344 instructions) whose saved bests were tuned m2c drafts at 3390, 9080
and 15223. Written from the target with records and indexed `for` loops, the first compiles judged 12, 3359 and 8834;
the matched sources have no fences, pads or dead stores.

**The loader (12 -> 0).** A ten-arm `switch` whose arms share one tail in the target (`j L; addiu $v0, ..., %lo(X)`):
every arm sets all four globals and the compiler merges the tail. The draft had lost the count's store in most arms.
The 12 were a frame pad copied from the draft; without it the frame is the target's.

**The menu drawer (3359 -> 260 -> 0).**

- Three `u8` colours set to 255: `r = g = b = 0xFF;`, and `r = g = 0x5A;` in the arms. The chain stores the last name
  first, so the first name, set last, gets the saved register and the others their stack bytes (family
  `literal_store_pair_chain`, 3359 -> 552 alone).
- A member tested and then changed: `v = p[i].x; if (v != 0)`, not `if (p[i].x != 0) { v = p[i].x;` (210 -> 0;
  decomp-repair `tested_load_into_block_local_before_if`).
- `if (v >= K) v -= K; else v = 0;` for `if (v < K) v = 0; else v -= K;`: the target's `bnel` with `move $v1, $zero`
  in its slot (260 -> 0; family `branch_orientation`).

**The fader (8834 -> 1040 -> 0).** From the matched source, with one edit undone at a time:

| edit | undone |
|---|---|
| the state is `u32`: `beq 1; beqz; beq 2` for `case 0..2`; signed adds a `slti` | 950 (`unsigned_switch`) |
| `if (n-- <= 0)` on an unsigned count; `== 0` compares the new value with -1 | 400 (`postdec_guard_above_zero`) |
| `step = -256.0 / (f32) n;` before `alpha = 255.0f;` in its arm | 260 |
| `names[index]` with `index = 0` before it, not `names[0]`: the read moves above global stores | 180 (`zero_store_table_index`) |
| `step = -alpha / (f32) n;` before `state = 2;` | 70 |

`if (x == 0) x++;` gives `sltiu $v0, x, 1; addu x, x, $v0`; with `x = 1` it is a branch. The zeros set before the loop
stand after the float division, as in the target; set before it, `done` and a loop pointer trade registers.
