---
title: An N64 script loader (a 29-case switch in a counted loop, IDO 5.3 -O2): float words read through an address-taken slot, a do/while with its step in the test
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Symptom and compiler

`aero-fighters-assaul` `func_802F9668` (696 instructions): it finds a free slot in a small list, reads a chunk from a
stream and fills one 0x24-byte record a pass through a jump table of 29 cases. The project's profile is `ido-7.1`, but
the target narrows a call's result through a fresh temporary (`sll $s0, $v1, 16; sra $t4, $s0, 16; move $s0, $t4`),
which only IDO 5.3 writes; three matched siblings in the same part of the game are `ido-5.3` too. The final C is
**0** under `ido-5.3` (the app's verdict too) and **2490** under `ido-7.1`.

## Source change and measured result (ido-5.3)

Typed records and one `for` over the entries, written by hand from the target: **16717**.

1. The outer loop as `i = 0; if (n > 0) do { .. } while (i != n);`: with `for (i = 0; i < n; i++)` the end offset
   `n * 0x24` that the target computes in every arm (`sll $s6, $s7, 3; addu; sll`) is missing. Together with the loop
   counter passed to the error message (`printf(msg, id, i)`, the target's third argument): **1231**.
   `for (; i != n; i++)` in the same guard: 1953.
2. `value = *(f32 *) &bits; pos += 4; entry.time = value;` reads the float before the position's step.
3. The byte count read into the `s16` local the arms share, then copied to a `u8` count: **756 -> 385**. Its loop has a
   pointer and a counter of its own.
4. `while (++i != n)` puts the operands of the last `bnel` the target's way round.
5. Each arm's counter and pointer declared in the order of the frame's slots (two arms with function-level locals, the
   others in the arm's own block) closes the frame: **250 -> 110**.
6. The last loop as `j = 0; while (j < count) { h[j] = read(pos, 2); pos += 2; j++; }`: **0**. The same loop as
   `for (j = 0; j < count; j++)` on three lines is 120 (the pointer's step and the branch change places), and 0 again
   with the `for` and its body on ONE source line, or with `pos += 2` in the header: line numbers decide it.

## From m2c's draft

The draft stores the float words as integers (`M2C_FIELD(p, u32 *, 8) = (u32) sp94;`). `lwc1`/`swc1` in the target say
`*(f32 *) &sp94`: that change alone is **19930 -> 8002**. A byte made from the float is `(u8)`, not `(s8)`, when the
unsigned conversion's `0x4F000000` is there. Undoing m2c's gotos around the switch (`goto block_61` in every arm as
`break`) is 7056 -> 6127, and subscripts for its stepped cursors 4508 -> 3968.
