---
title: GCC 2.96 for GCC 3.0 code: the address of an 8-byte local array keeps a priority 3.0 halves, and four levers that do work
kind: experiment
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: observation
date: 2026-12-25
---

A 218-instruction Thumb function of a game built by GCC 3.0 (gba-gcc-296-near-misses-are-gcc-30.md): it clears a table with a
counted loop, reads a list of records (a header word, a 20-byte name, then word pairs) and decrypts each pair into `u32 pair[2]`
on the stack inside a nested loop. Typed C scores 10 under a scratch GCC 3.0 `-O2`. The best under 2.96 is 505 in the isolated
judge, so this is not a match. The levers and the dead ends are for the next function of this shape.

Levers that worked under 2.96, each measured on the way from 1835 to 505:

| Edit | score |
| --- | --- |
| the 3.0 source as it is | 1835 |
| header word read through a second pointer (`q = arg + 1; while (w = *q, ...) { ...; q = p; }`), so the peeled first read stays `ldr r3, [r4, #4]`, and the status bytes the loop writes declared `vu8` | 585 |
| `pr = pair; pr++; pr--;` before the inner loop (gba-gcc296-frame-address-priority-of-gcc30.md) and `n` computed before `hi` | 520 |
| `code = pair;` before the inner loop's guard, `pr = code;` inside it | 505 |

- The `vu8` matters because 2.96's loop.c splits two `*p++` of one pass into two givs (`adds r3, r7, #0; ldm r3!; ldr [r3]; adds r7, #8`).
  A volatile reference in the loop stops it and `ldm r5!, {r3}` twice comes back. The 3.0 score does not change.
- The clear loop is counted up (`for (i = 0; i < 0x400; i++) *out++ = 0;`): loop.c reverses it. The two stores to the output table
  go through the literal address (`((u32 *) 0x...)[idx++]`), not a base local.

What is left is one allocation. In the target the pair's address gets a saved register after the count, the input pointer and the
output pointer. In 2.96 it is allocated first: 20 references over 45 instructions, priority 1.778, against 1.114, 1.049 and 0.955.
In 3.0 a REG_EQUAL note makes `update_equiv_regs` double its length (20 over 90, 0.889). The note cannot be had here in the usual way:

- `pr++; pr--;` leaves the note only when cse1 folds the steps to the frame address and cse2 meets it again. An 8-byte array has
  DImode, so its address is still an ADDRESSOF in cse1, which does not fold. cse2 folds the steps for the first time and adds
  no note. Placed inside the inner guard (where the target makes the address) this is 1975.
- A copy does get the note: `t = pair; <another statement>; pr = t;`, with `t` assigned again inside the loop so that gcse does
  not replace `pr` by `t`. combine then merges the two sets and drops the note, because the equal value is not CONSTANT_P: 1910-2035.
  Without a statement between them cse swaps the two sets and the note lands on the dead one.
- With `t = pair;` before the guard combine cannot merge them and the four registers come out right, but gcse keeps the address in
  a stack slot across the outer loop (`sub sp, #0x38` for `#0x34`): 3184.
- A `u8[8]` or a `volatile` array is not an ADDRESSOF and gets the note, but `pair[0]` is then read through the pointer
  (`ldr r2, [r4]`, target `ldr r2, [sp, #0x14]`): 2340-2905. A union or struct with a byte member keeps DImode: no change.
- One local for the clear loop's pointer, the pair's address and the last table read (decomp-repair `pointer_local_merge`, then
  `pointer_local_reuse`) stretches its life to 120 and ranks it 0.900: the nested loop's registers are then all right, but the
  other two uses get `r7` instead of `r3` and `r2`: 1030. Sharing it with the name buffer's address instead (`r7` in the target too)
  is only 1.314: 554.
- Flags: none of about 25 single flags is better than plain `-O2 -freorder-blocks` on these sources, and the profile of `-O1`
  with `-O2`'s passes named scores the same.

What would finish it: a statement the original could have had that lengthens the pair pointer's life by about 40 instructions, or
the note from another source. `cc1 -da` (`.lreg`: "Register N used R times across L insns") shows at once whether a candidate got there:
the priority is `floor(log2(R)) * R / L`.
