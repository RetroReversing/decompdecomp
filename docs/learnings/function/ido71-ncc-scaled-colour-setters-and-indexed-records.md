---
title: IDO C++: colours scaled by 255 in inline setters, records indexed by the counter, 1.0f * 255.0f left unfolded
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

## Symptom and compiler

`func_80289DF8` (now `setVehicleEffectColours`, `aero-fighters-assaul`, N64, 144 instructions), recorded as C under
`ido-7.1`, saved best 2990. Seven float colours are scaled by 255 before a loop and stored in its two arms; a second loop stores three
square roots a pass. Signs that it is C++ (`ido-7.1-ncc`, same flags):

- `lui $at, 0x3F80; mtc1` and `lui $at, 0x437F; mtc1`, then `mul.s` of the two: `1.0f * 255.0f` left a product. It is
  the alpha of an inline setter, given `1.0f`. m2c writes `(s32) (1.0f * 255.0f)`.
- the counter in `$s1` and the record cursor in `$s0`, set before the first loop beside the constants of the second.

## Source change and measured result

Written from the target as C++, a colour record with `void set(f32 r, f32 g, f32 b, f32 a)`, records in arrays indexed by
the counter (`arg0->trails[i].start.set(arg1, arg2, arg3, 1.0f)`, `arg0->emitters[i].setColour(fr, fg, fb)`): 0 at the first
compile, no scaffolding, recorded by the app. Before it (`fast_judge.py`):

| source | ido-7.1 | ido-5.3 | ido-7.1-ncc |
|---|---|---|---|
| typed records, scaled `s32` locals, indexed | 4985 | 4985 | 4190 |
| products written at each store, `alpha = 1.0f` local, indexed | 4490 | 4490 | 3840 |
| the same with cursors stepped by hand | 2870 | 2870 | 2475 |

Pieces, all under ncc, from m2c's draft made valid C++ with both loops as `for`:

| source | score |
|---|---|
| setters, both cursors stepped by hand | 5810 |
| setters, only the second loop's record indexed | 0 |
| setters, cursor as a local set from the counter in each pass (`p = base + i * K;`) | 6913 |
| indexed, no setters, `1.0f * (0, 255.0f)` | 170 |
| indexed, setter in the first loop only | 60 |

A free `static inline` function gives the same 60 as the method. The setters look 3000 points worse until the second
loop is indexed, so try both together.

m2c also misplaces the first loop's step: `andi $t3, $s1, 0x1; ..; bnez $t3, L; addiu $s1, $s1, 0x1` tests the counter
before the step, the draft has `i += 1; if ((i % 2) == 0)`, which turns the arms round.

## From the draft

17760 under C; as C++ 19305 -> 3075 -> 2625 -> 0 by the library: decomp-repair #5803 (`ido_unit_as_ncc_unfolded_double`
widened to `1.0f * 255.0f`, `m2c_delay_slot_step_before_parity_for`, `m2c_scaled_results_loop_indexed_setter`,
`m2c_scaled_colour_quad_inline_setter`) with `m2c_register_counter_suffix_merge`.

## Scope of evidence

One function. The unfolded product alone is not proof of C++: a matched 76-instruction sibling, `setSlotColors`, has it
from a C `f32` local, and of 24 other drafts with it only 8 compile as C++ after the wrap, 2 of them closer. The two
setter rules and the parity rule take that sibling's draft from 15905 to 125 under ncc.
