---
title: "IDO 7.1 NCC: an effect object's update, inline methods keep `this` over the call and one pointer serves three updates"
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 258-instruction N64 per-frame update of an
effect object that owns five emitters and five trails (func_8028A038 of a C++ game), three loops over parallel arrays
with strides 0xC, 0x1DC and 0x258. Recorded as plain ido-7.1. The sign that it is C++: the target copies a part's address
to another saved register before a matrix copy and stores the part's changed flag through that copy after the call
(`or $s1, $s3, $zero; jal; .. sb $s6, 0xAC($s1)`), the `this` of an inlined method.

The source change, and the measured result before and after (scores, the isolated judge; the app then recorded 0): the
same source is 0 as C++ under ido-7.1-ncc and ido-5.3-ncc, and 11766 as C under ido-7.1 and ido-5.3. From the first typed
C++ version:

| Change | Score |
| --- | --- |
| Typed members, inline `setMatrix(m)` that also sets the flag, virtual `setScale` | 11341 |
| Three float stores in the order y, z, x written as an inline `set(x, y, z)` | 10055 |
| A counter of its own for each loop | 9529 |
| `member += (randomUnitFloat() - 0.5f) * scale` through a pointer to the member | 394 |
| Loops one and three share a counter, the second loop has its own | 41 |
| One pointer local set again for each of the three updates, not three pointers | 0 |

In the 0 version the call result and the second loop's counter are declared in the blocks that use them.

The route from m2c's untouched draft also reaches 0, with `prove_chain.py` in four stages after
`ido_unit_as_ncc_unfolded_double` was applied by hand (the draft does not compile as C++): 15116 -> 14851 -> 12428 ->
510 -> 0. New rules: `m2c_record_cursors_do_while_rows_for`, `m2c_part_matrix_and_flag_cursors_inline_method`,
`cpp_float_triple_stored_yzx_inline_setter`, `cpp_embedded_virtual_calls_subscripted_delta`,
`float_member_add_call_through_pointer` (RetroReversing/decomp-repair#5916).

Failed experiments that would otherwise be repeated:

- The virtual call rule scores worse alone (12748 -> 17653); with the loops counted first it is 7622 -> 510. A run
  that writes m2c's temporaries in place too early stopped at 7077, so leave that for the last stage.
- `for (s32 i = 0; ..)` twice in one function does not compile: this ncc keeps the old scope rule, where the second `i`
  is a redeclaration. Use a block or another name.
- Virtual calls through a vtable in a saved register are not a sign of C++ here: twelve other drafts of the game have
  them, and most of those functions are matched as C.

What is controlled evidence and what is one function: the scores are one function's. The loop rule also took the draft of
a second function (466 instructions) from 4322 to 905 under its own profile.
