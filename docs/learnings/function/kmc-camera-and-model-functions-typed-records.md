---
title: Seven camera, model and menu functions written once from the target, and their last edits (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Seven functions of 45 to 298 instructions of an N64 racing game, saved at 980 to 19444, mostly m2c drafts. Each was written
once from the target with typed records.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then `compile_and_diff`; the app recorded 0 for all seven:
- Fixed-point matrix plus byte deltas (980 -> 0 at the first compile): `s16 i[4][4]; u16 f[4][4];` and subscripts, no cursors.
- Viewport border (19444 -> 0 at the first compile): one macro each for a packet, a fill rectangle and a scissor. The rectangles
  use four corner locals; the scissors compute the corners again from the viewport record.
- Model instance allocator (2665; 3140 -> 230 -> 5 -> 0): `if (A && !B) {..} else if (B) { copy }` gives the one copy loop both tests
  reach (written in both arms it is there twice); `size += q->count * 16;` before `p->flags |= K;`; `p->inst = f(size); inst = p->inst;`.
- Camera occlusion test (1898; 200 -> 0): a guard's `return 1;` is `bnel`, `res = 1;` with one return at the end is `bnez; li $v0, 1`.
- Intro camera (8458; 4187 -> 0): `sins((s32) (a * 182.04445f))` for a `u16` parameter. Without the cast GCC writes the unsigned
  conversion. A `u32` screen size gives the `bgez; add.d` before the scissor's `cvt.s.d`.
- Pak retry menu (9628; 145 -> 0): reload registers only (`$t0`/`$t1`); the global flag is set before the loop's `done = 1;`.
- Joint matrices (8986; 10630 -> 1250 -> 0): each loop steps its own pointer locals in the `for` header, counter first; subscripts put
  the counter's step elsewhere. Then `u32 first = n * frame;` before the `if` whose two arms take `&E[first]`.

decomp-repair rules `true_return_guard_as_result_of_one_return`, `record_count_sum_before_flag_set`,
`float_product_to_u16_parameter_through_word` and `arm_element_address_index_in_shared_local` make the edits the library lacked.

Failed experiments that would otherwise be repeated:

- Occlusion test: the result local in the last arm only, the first arm still returning: 670. An `else` after `return 1;`: 200.
- Joint matrices: the whole element address in the shared local, not its index: 1005.
- Pak retry menu: the parameter's store and `done = 1;` exchanged: 145; the global set first of the three: 385.

What is controlled evidence and what is one function:

The last edits are controlled within each function. The compiler's dumps were not read, so why each order matters is not known.
