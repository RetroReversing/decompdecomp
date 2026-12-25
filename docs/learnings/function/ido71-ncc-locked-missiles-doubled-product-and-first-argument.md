---
title: IDO 7.1 NCC, `2.0f * x` left as `mul.s` in a missile volley names the C++ front end; its m2c draft reaches 0 there without a local for 2.0
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 196-instruction N64 function that looks up
two targets into three word arrays of its frame, then fires one missile, or a loop of two that offsets a matrix, calls
a spawner and hands each missile a target at a wrapping index. Its searched best stood at 2457 under `ido-7.1` after 49
attempts. The target builds 2.0 once in the loop's head (`lui $at, 0x4000; mtc1 $at, $f24`) and multiplies by it
(`mul.s $f20, $f24, $f18`), and it keeps 650.0f and 4.0f in `$f28`/`$f30`, loading 0.2f and 1.0f again at each use.

The source change, and the measured result before and after (the standalone judge, then the app's for the last line):

| source | ido-7.1 | ido-7.1-ncc |
|---|---|---|
| typed C, literal products `2.0f * i` | 2424 | 160 |
| the same with 2.0f in a local (the way out under the C front end) | 1870 | 0 |
| literal products again, each arm's missile pointer declared in its own block (one more word of frame) | not judged | 0 |

The profile was applied to this one function. The C front end folds `2.0f * x` to `add.s`; NCC keeps the product and its written operand order. A local for 2.0f
brings `mul.s` back under C, but 0.2f and 1.0f then take the two saved registers the target gives 650.0f and 4.0f. The
sibling volley in `ido-o2-missile-volley-frame-arrays-and-shared-two.md` matched as C with such a local: when the local
stalls on float registers, judge the literal products under NCC.

The sign is not proof: the C front end also keeps `mul.s` for the integer, `x * 2` (`ido53-sight-test-integer-two-and-one-case-switch.md`).
That spelling was not judged on this function.

From m2c's own draft (7392 under `ido-7.1`) the library gets there too, all under NCC:

| step | score |
|---|---|
| the unit as C++: `extern "C"` on the function and its prototypes, `()` as `(...)`, a call's pointer result cast to its local's type (`ido_unit_as_ncc_unfolded_double`, new) | does not compile -> 5372 |
| `M2C_FIELD((sp + (i * 4)), s32 *, 0xF8)` as `spF8[i]`, m2c's `[16]` word arrays sized to the next slot (`m2c_sp_scaled_index_word_arrays`, widened) | 5372 |
| `f(&spAC)` as `f(arg0, &spAC)`: the first call sets only `$a1`, the parameter is still in `$a0` (`m2c_call_missing_leading_parameter_argument`, widened) | 4770 |
| `m2c_bitwise_float_accumulator_word` | 3216 |
| `float_literal_global` | 1451 |
| `callee_int_cast_ptr_arg` (a matched callee's `s32` parameter given `(s32) &m`: the cast keeps a second copy of the address) | 673 |
| `m2c_bitwise_float_member_reinterpret`, `ido_element_temp_tests_read_again` | 160 |
| `sp_offset_scalar_to_array` then `ido_passed_word_array_matrix_size` (a combined step) | 1 |
| `ido_scalar_decls_above_local_array` | 0 |

Failed experiments that would otherwise be repeated:

- `ido-5.3` scores the same as `ido-7.1` on these sources (2424, 1870).
- Under `ido-7.1`: `(0, 2.0f) * i` still folds to `add.s` (2424, measured with locals for 650.0f and 4.0f, as is
  `side = 2.0f; side *= i;`, 2256); those
  locals beside one for 2.0f, 2038 (two frame words too many).
- Without the parameter in the first call the draft stops at 505, with `sibling_call_arity_normalize` at 217: it repeats
  the last argument (`f(m, m)`), which is another program.

The sign is worth a try on any draft: over the 37 stored drafts of the game that `ido_unit_as_ncc_unfolded_double`
(decomp-repair #5781, as are the two widened rules) rewrites, the child under NCC is closer than the draft under
`ido-7.1` on 25, exact at once on 3, worse on 1, and still not valid C++ on 11.

What is controlled evidence and what is one function: the same source text gives `add.s` under `ido-7.1` and `mul.s`
under `ido-7.1-ncc`. That 0.2f and 1.0f win the saved registers by uopt's priority (2 each, the constants shared by two
branches 0 or less) is read from its colouring listing on this function only.
