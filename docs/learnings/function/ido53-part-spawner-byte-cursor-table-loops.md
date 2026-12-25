---
title: IDO 5.3 -O2 part spawner, four byte-stepped cursors a loop are one counter over copied tables; a ten-word table is a copy loop plus one word
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
families: [m2c_ido_byte_cursors_loop_frame_bound_indexed, m2c_aligned_memcpy_record_copy, m2c_sequential_do_while_counters_one_local, ido_sp_frame_gaps]
---

A 172-instruction N64 boss part spawner (aero-fighters-assaul, `0x802A05EC`), filed under `ido-7.1` with a best of 7624. Four tables are
copied to the stack through `$at` (`lw $at; sw $at`), which names IDO 5.3. Two loops follow, four parts and ten gun mounts; the
target has no counter, only four cursors each, the first loop ending `sltu $at, $s0, $s6` and the second `bne $s0, $s4`, both
against the next table's address.

**By hand** (the isolated judge, under 5.3), one typed rewrite: a record for the object with `part[4]`, `gun[10]` and the two
small arrays as members, the tables as record assignments, one counter for both loops, declared first (the frame's top word), then
the tables from the top down and the `f32 [16]` matrix last.

| loops written | score |
|---|---|
| `for (i = 0; i < N; i++)` | 480 |
| `while (i < N) { ..; i++; }` | 0 |

The 480 is the first loop's tail alone: the member store sinks into the branch's slot, as in
`ido53-boss-initialiser-cursor-loops-counter-hole.md`.

**By the library, from m2c's untouched draft** (each step improving alone):

| step | score |
|---|---|
| draft | 9709 |
| the copies as record assignments, the ten-word ones whole (`m2c_aligned_memcpy_record_copy`) | 3146 |
| the first loop's four cursors as rows (`m2c_ido_byte_cursors_loop_frame_bound_indexed`) | 3123 |
| the second loop's (the same rule) | 373 |
| one counter for both (`m2c_sequential_do_while_counters_one_local`) | 13 |
| the frame's holes and declaration order (`ido_sp_frame_gaps`) | 0 |

decomp-repair #5683 has the loop rule and the wider copy rule; the last two steps were in the library.

- **A record that is not a multiple of 12 bytes is a loop and a last word.** m2c writes the word apart, sometimes behind the next loop's
  cursor set-up (`var_s2_2 = &spB4; .. M2C_FIELD(&sp8C, s32 *, 0x24) = ..`). Left apart, the copies alone give 5171.
- **m2c steps a cursor in bytes whatever its type** when it could not type the array: `s32 *var_s2_2; .. var_s2_2 += 4;` is one
  word. The register in the name says so: the target has `addiu $s2, $s2, 0x4`.
- The end test's form (`sltu` or `bne`) says nothing about the source here: `i < N` gave both.

Failed experiments:

- The untouched draft under 5.3 is 9709, worse than the best kept under 7.1: the profile alone shows nothing before the copies are records.
- `ido_outparam_array_promote` for the last step: 2 at best, 13 for most of its children.

One function's evidence for the scores. The loop rule was also run over the game's stored drafts: a child on eight functions,
each read and found the same program, but not judged on the others.
