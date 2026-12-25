---
title: IDO 7.1 NCC, an integer 0 converted to float at run time (`mtc1 $zero; cvt.s.w`) is a counter fixed at 0, and a branch on it orders the float registers
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

A 176-instruction N64 function (`func_802C3084`) that offsets a matrix and fires one missile at the next entry of a target ring. Its searched
best stood at 2974 under `ido-7.1` after 34 attempts, its m2c draft at 3849. It is C++: exact under `ido-7.1-ncc` with the same flags,
applied to this one function. Signs in the target:

- `mtc1 $zero, $f8; lui $at, 0x4000; mtc1 $at, $f6; cvt.s.w $f10, $f8; mul.s $f12, $f6, $f10`: `2.0f * i` with `i` 0. The C front end
  gives `add.s`, and a literal `(f32) 0` is folded.
- `andi $v1, $zero, 0xFF; sll` after a byte member is cleared: `o->next = 0;` and then `o->kinds[o->next]`, the member read in place.

A matched sibling (`ido71-ncc-locked-missiles-doubled-product-and-first-argument.md`) fires the same missiles in a loop of two; this one
is that loop's body with the counter at 0. Scores from the standalone judge, the 0 also from the app:

| source | ido-7.1 | ido-5.3 | ido-7.1-ncc | ido-5.3-ncc |
|---|---|---|---|---|
| typed records, `i = 0;` in the arm that uses it | 3640 | 3640 | 1145 | 1800 |
| `i = 0;` above the function's first branch | 3650 | 3650 | 965 | 965 |
| that, and the product set again under a test of the counter | - | - | 0 | 0 |

(The C columns are the same source as C. `-`: not judged.)

The exact arm:

```c
side = 2.0f * i;
speed = actor->launchSpeed;
speed -= side;
if (i % 2 == 0) {
    side = 2.0f * i;
}
```

The branch emits nothing. Without it `speed` is not in a register at the calls (`lw $a3, 0x54($sp)` for the target's `lwc1 $f0; mfc1 $a3, $f0`);
with it the three float values take `$f0` (speed), `$f2` (0.0f) and `$f12` (side) as in the target. Which steps stand in the
arms decides the order, so the variants are worth a grid once the first branch moves the score:

| arms | score |
|---|---|
| load before the branch, product and subtraction in both arms | 100 |
| load, product and subtraction in both arms | 60 |
| odd arm the product only, even arm product and subtraction, load before | 55 |
| all three before, then `side = -side;` in one arm | 60 |
| all three before, then both signs in two arms | 55 |
| all three before, then the same product in one arm (either test) | 0 |

It is a lever: the source needs a branch that does nothing for this counter. The sibling's `if (i % 2 == 1) .. else ..`
makes some such branch likely in the original, but its exact form is not exact here (1021), so the wording above is not evidence of the original's.

Failed: the loop itself, `for (i = 0; i < 1; i++)` (8121, IDO keeps it); an inline accessor for the speed, an inline
helper for the product or the call, a reference parameter for the subtraction (965 each); block-scoped declarations (975).

From m2c's draft, under `ido-7.1-ncc` (decomp-repair #5793 unless named):

| step | score |
|---|---|
| the unit as C++ (`ido_unit_as_ncc_unfolded_double`, #5781) | does not compile -> 3709 |
| the float kept in a word and loaded twice (`m2c_bitwise_float_accumulator_word`, widened) | 2494 |
| the ring's index member read and stepped where it is used (`m2c_member_ring_index_reread`, new) | 1604 |
| `(f32) 0` as a counter set at the top (`ido_zero_conversion_counter_local`, new) | 1129 |
| the branch above, by hand (repair request 1798182121-2f4e; not a rule, since it would only pad other matches) | 15 |
| the matrix sized with a word above and one below (`m2c_address_only_frame_matrix_slots`, widened) | 15 |
| `set_once_local_reuse` | 0 |
