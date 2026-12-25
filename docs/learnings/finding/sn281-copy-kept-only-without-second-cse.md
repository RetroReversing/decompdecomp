---
title: SN 2.8.1 - a register copy that only survives without the second CSE pass
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp32 -fno-rerun-cse-after-loop
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 437-instruction N64 collision response in
doubles, SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`. The target copies a value just stored
to a stack record (`mov.d $f14, $f8`), tests and uses the copy in the `if` arm, and reads the first register in the `else`.

The source change, and the measured result before and after (scores, the judge used):

- Written from the target with a three-double record type and the matched siblings' cross and dot macros: 20273 -> 3354
  (`-mfp64`), 850 (`-mfp32`), 380 (`-mfp32 -fno-rerun-cse-after-loop`).
- From there, each on the last state: the record array's base in a block local before the index (240 -> 0), the
  first double parameter reused for a later value of the same arm once it is dead (50 -> 0), a local per arm instead of one
  shared (70 and 260 -> 0), `k = DOT * C;` as one statement (10 -> 0), and `v = r.y; if (v > K) .. else if (v > ..)` with the
  else reading the local, not the member (55 -> 0). Exact in the app.
- The exact source without the flag is 255. Applied with an exact compiler_experiments trial, for this function only.

The mechanism (gcc-2.8.1 cse.c, checked in the `.cse` and `.cse2` dumps): `make_regs_eqv` makes the register that lives
longest past the block the one every read uses. In the first cse the local is read last, in the else, so the test
and the arm keep it, while the else, processed on its own path, takes the sum's register: the target's code. `reg_scan` runs
again before the second cse; the sum's register is now read last, so cse2 puts it everywhere and the copy dies. A copy
between equal registers in one extended block can't survive cse2 whatever the C says, so a target that has one was built
without that pass, or something between copy and reads ended the block.

Failed experiments that would otherwise be repeated (all without the flag): `do { } while (0)` between the copy and the
test (480), a never entered `for` there (505-515), `-(-x)` through a local (670), `x * 1.0` (folded, 1295), and 135 spellings of
the copy and the else's reads (best 40).

What is controlled evidence and what is one function: one function. Two matched siblings and a callee are exact with and
without the flag, so they don't say whether the file was built with it. `loop-note-ends-cse-block` is a second function that
needed the flag; `sn-never-entered-loop-stops-second-cse` is one that did not. decomp-repair rules
`self_product_stage_inline`, `arm_double_local_into_dead_parameter`, `copied_member_reread_in_else`, with
`element_address_array_base_local` and `arm_private_rename`, take the typed source from 380 to 0.
