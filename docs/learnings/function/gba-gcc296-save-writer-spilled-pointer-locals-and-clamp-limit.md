---
title: A GBA save writer: pointer locals left without a register, a clamp's limit in the remainder's local (GCC 3.0 C under GCC 2.96)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 230-instruction Thumb function that packs a save in
0x2000-byte blocks. A loop reads a block, writes its length as four bytes, calls a compressor in work RAM (`bl _call_via_r4`),
writes the packed length as four bytes and keeps a total and the room left. `r8` to `r11` are all in use. The saved best was
17991, from m2c's draft.

The target loads two addresses from the literal pool at every use, inside the loop too (`ldr r1, =0x02010430`, later
`ldr r0, =0x02010430`), yet builds their neighbours from a base in a high register (`ldr r5, =0x2420; add r5, r8`).

The source change, and the measured result before and after (scores, the judge used). Isolated judge under GCC 3.0
`-O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi`, each step on top of the last:

| change | score |
| --- | --- |
| typed records, the buffers reached through one `Work *work` | 9512 |
| the read buffer and the save as pointer locals set at the function's head, `raw = work->raw; save = &work->save;`, and the counter read before the flags | 3155 |
| the byte cursor also used for the title's address, `p = save->title; f(p, ..)`, and the best of 108 spellings of the loop's tail | 445 |
| a local of its own for each call result, instead of one `n` for three | 0 |

The rule behind the second step: a local that holds a known address and gets no hard register is loaded again from the pool at
each use. Set at the head it lives long and has few uses, so it loses the high registers to the loop's counters. Written as
`work->raw` in the loop, the address was lifted out of the loop and took a high register from the total. A pool load repeated
inside a loop is therefore a pointer local, not a literal written twice.

Behind the last step: a local set in several blocks is allocated by global.c. One used in a single block goes through
local-alloc, which let `left - n` take `n`'s own register (`subs r0, r3, r0`).

That C scores 5235 under GCC 2.96. Two levers, each better alone, take it to 0:

- `D.count = G->count;` through a local, `count = G->count; D.count = count;` (3885 alone): 2.96 otherwise loads the
  destination's address before the value.
- The clamp's limit in the local that later takes the room left, `rest = 0x2000; n = size; if (n > rest) n = rest; ..
  rest = room - used - 8; room = rest;` (1810 alone). A local set twice in the loop stays a register; one set once is replaced by
  its constant, which is then built again in the arm.

The app records the function and its copy at another address as matched. Both levers are decomp-repair rules (#5800):
`thumb_member_copied_to_global_through_local` and `thumb_loop_clamp_limit_in_later_remainder_local`.

Failed experiments that would otherwise be repeated (each on the C with the first lever, 3885 under GCC 2.96):

- For the limit: a local of its own, set in the loop or before it, an inline min, and a conditional expression stay at 3885.
  An `if`/`else`, or the constant set first, gives 1245. Shared with the compressor's destination pointer it gives 20, in r2
  where the target has r3.
- `-fno-gcse`, `-fno-cse-follow-jumps` and `-fno-rerun-cse-after-loop` do not help. The first two make everything worse.

What is controlled evidence and what is one function: both levers were applied by the rules to the GCC 3.0 C, alone and together.
The register explanations were read from the output and from how the scores moved, not from the compiler's dumps.
