---
title: IDO -O2, a float doubled with `mul.s` by a shared 2.0 is a product through a local, and frame arrays behind `sp + i * 4` need their size
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 183-instruction N64 function that fires a
volley: a target search fills three word arrays in the frame, then a loop of four offsets a matrix, calls a spawner and
reads the arrays at a wrapping index. Its searched best stood at 2145 after 60 attempts; m2c's own draft scores 7440.
The target builds 2.0 once (`lui $at, 0x4000; mtc1 $at, $f22`), passes it to the call and multiplies by it
(`mul.s $f2, $f22, $f10`); ours had `add.s $f12, $f0, $f0`. A matched sibling of 176 instructions gave the shape.

The source change, and the measured result before and after (scores, the judge used): the sibling's shape with this
function's constants, 2411 at the first compile; a `u8` flag, 2319; then `f32 spread = 2.0f;` read by every product and
the call, 10; then `side = spread; side *= i;` for `side = spread * i;`, 0 (the standalone judge, then the app's).

From m2c's draft the library now gets there too (decomp-repair #5605's four rules marked *):

| step | score |
|---|---|
| the float kept in an `s32` for `$a3` (`M2C_BITWISE`) as `f32`, `v -= E` (`m2c_bitwise_float_accumulator_word`*) | 7440 -> 4462 |
| `t = i * 4; M2C_FIELD((sp + t), s32 *, 0x100)` as `sp100[i]`, each array sized to the next slot (`m2c_sp_scaled_index_word_arrays`*) | 4297 |
| every `2.0f * x` through one local (`ido_float_two_products_one_local`*) | 3197 |
| `callee_int_cast_ptr_arg`, `float_literal_global`, `masked_reads_narrow` | 485 |
| `sp_offset_scalar_to_array`, `field_pointer_local_read_again`, `ido_passed_word_array_matrix_size` | 21 |
| `compound_product_step` twice, `ido_scalar_decls_above_local_array` | 10 |
| `t = a[i]; if (t == 1) .. else if (t == 2)` read as `a[i]` in both tests (`ido_element_temp_tests_read_again`*) | 0 |

Failed experiments that would otherwise be repeated:

- From the exact source, literal products: `2.0f * x` 1911, `2 * x` 1260, `(0, 2.0f) * x` 1851, `2.0 * x` 2869. `2 * x`
  keeps a multiplication, but not the register shared with the call's 2.0f.
- `spread * i`, `i * spread` and `side = i; side *= spread;` all put the converted counter first (10); only the constant
  set first turns the product round.
- `v = v - k * x` for `v -= k * x` exchanges the operands of that product (5).
- `ido-5.3` and `-O3` score the same as `ido-7.1 -O2`; `-g3` 3556, `-mips1` 7081.
- `stack_local_size_adjust` looks best in the middle of the chain (485 -> 334) with a wrong array size, and stalls there.

What is controlled evidence and what is one function: undoing the frame arrays, the shared
local or the element tests in the exact source and running that rule recovers the step (1899 -> 10, 1911 -> 10, 10 -> 0;
the rest of each is the next rule of the table). The float word was measured from the draft only. All on this function. That a literal is folded to `add.s` and a local is not is measured; which pass
does it is a hypothesis.
