---
title: Two rings of embedded effect objects, a literal that stays first in its product says C++, and one counter shared by both loops (IDO NCC -O2)
kind: function
compiler: ido-5.3-ncc, ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

`aero-fighters-assaul` `initRadialEffects` (184 instructions): two counted loops over arrays of eight records inside one
object, each placing its effects on a circle (`fastSin`) and calling three virtual methods on every one. The saved best
was 325 as C with nested `do { } while (0)`. All scores are the exact judge's.

- Signs of C++: `mul.s $fs0, $fs4, $ft4` with the constant's register first where the source has a literal first
  (`0.0174533f * (45.0f * i + 22.5f)`), and virtual calls with the delta first in the address (`lh $t7; lw $t9;
  addu $a0, $t7, $s1`) on an object embedded in the array element (`addiu $a0, $a0, 0x2AC8` in the `jalr` slot).
- Typed from the target, float constants as literals, plain `for` loops over `outer[i]` and `inner[i]`: 2995 under
  `ido-5.3` and under `ido-7.1`. The same file under either `-ncc` profile: 30. The three calls written as virtual
  methods of a class with its table pointer at 0x1A0: 0 under both. Nothing tells the two back ends apart here.
- One counter for both loops gives the two different loop ends: `slti $at, $s3, 8; bnez` in the first,
  `addiu $s5, $zero, 8; .. bne $s3, $s5` in the second. A counter of its own for each loop: `bne` in both, 510.
- No hand-made cursor: `$s1` (the owner's address plus `i * 0x618`, for the table pointer) and `$s2` (the element's
  address) are both uopt's, from `effects->outer[i]`. Kept as stepped locals in m2c's loops: 120 at best.

From m2c's draft (5841 once it compiles as C++) the library reaches 0: `cpp_embedded_vtable_call_own_class`,
`ido_unit_as_ncc_unfolded_double` and `ncc_void_pointer_into_unknown_member` first, then `float_literal_global`,
`m2c_float_words_zero_and_literals_one_callee` (before the other float prototype steps: after
`prototype_int_parameter_float_zero_mfc1` it no longer applies and the chain stops at 880),
`prototype_int_parameter_float_zero_mfc1`, `float_argument_prototype`, `m2c_register_counter_suffix_merge` and
`m2c_counter_cursor_do_while_for` (decomp-repair #6183).

Failed: stepped cursors beside a `for` with one shared counter (180); one cursor for both addresses, set at the top of
the body (4472, with 22 stack rows).
