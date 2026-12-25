---
title: "IDO -O2: a boss stage set-up's two offset loops count with one local, and one more pointer local fills the frame (6743 -> 0)"
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

A 654-instruction N64 boss stage set-up: three weapon mounts, ten turrets in two arrays (0x414 bytes each), thirteen
actors (0x6A0 bytes each) that each get a motion, a path point, a heading and a virtual call. ido-5.3 gives the same
score as ido-7.1 on every source below; ido-7.1-ncc is worse (86 on the exact C).

The saved best was 3243 after a machine search with fences and copied parameters. Scores are the standalone judge's, the
last one the app's too:

| source | score |
| :-- | --: |
| typed records written from the target, `for (i = 0; i < 6; i++)` and `for (i = 0; i < 4; i++)` over the two arrays | 21, stack offsets only |
| the same with a second counter for the second loop | 5442 |
| the same with a word flag local at the `flags &= ~0x2000` | 155 |
| the first, and the vtable pointer of each virtual call in one local (`vtbl = p->vtbl; vtbl->fn(vtbl->off + (u8 *)p, 5);`) | 0 |

- m2c shows such a loop as `o = 0; p = base + K; do { ..; o += 0x414; p += 0x414; } while (o < 0x1878);`, a counter and a
  pointer per loop. uopt made both from `i`. One counter for both loops decides the saved registers of the whole
  function: with two, `$s2` is not saved and the second end test becomes `bnel`.
- A frame one word short below the matrix, everything else exact, is one missing local and not a pad: a pointer the source
  names once or more (the vtable's, a turret's or the boss's: each gives 0 here, so the bytes don't say which).
- Integer bit patterns in m2c's calls (`setAngle(p, 0x433C0000)`) come from the callee's prototype. With `f32` parameters
  they change the order of the constants: alone 6743 -> 6683, but 1871 -> 661 once the loops are right.
- The two stores at the head (`p->base = G; p->kind = 0xE;`) are the other way round in m2c's draft: 645 -> 5.

m2c's untouched draft reaches 0 by library steps alone (`prove_chain.py`): `m2c_register_counter_suffix_merge` 4553,
`m2c_offset_beside_cursor_do_while_for` 1871, `float_argument_prototype` 661, `m2c_ido_unnamed_temps_frame_fold` 645,
`independent_statement_swap` 5, `m2c_register_pointer_webs_matrix_below_counter` 0. The second and the last are new
(decomp-repair #5806). Single function, no controlled test; the first new rule also takes another boss set-up's draft
from 3221 to 2818.
