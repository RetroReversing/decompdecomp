---
title: SN GCC 2.8.1 collision test typed from a matched sibling; its last float and value registers are two nested one-shot blocks and an empty case
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: an 884-instruction N64 function that tests a
ball against a record of three points. Four times it takes an approximate distance (`max * 0.9264 + mid * 0.3872`, then
`+ min * 0.3872` or `+ min * 0.9264 - max * 0.5392`) and leaves early with `c.lt.d; bc1t`. The saved best was m2c's draft
with a `goto` ladder and 80 `temp_*` floats, 37281 under KMC GCC 2.7.2 and still 26035 under SN GCC 2.8.1 `-mfp64`.

The source change, and the measured result before and after (scores, the judge used): isolated judge (`fast_judge.py`),
then the app, which records 0. Written once from the target, with the records and vector macros of the matched function
it calls, float literals, and one macro for the four tests:

- first compile under `-mfp64`: 18187; the same source under `-mfp32`: 910;
- the locals of the inner block declared there (spill slots are in pseudo order): 890;
- `frameRecs[index].` at every use, no pointer local: `lui; addiu` of the table comes before `sll` of the index. With
  every other step made, a pointer local alone still costs 390;
- the third and fourth tests, whole, in `do { do { ... } while (0); } while (0);`: 500 -> 130 with one, 55 with both. The
  limit has 4 references and each factor 3. global.c's priority is `floor_log2(refs) * refs / live`, so at depth one
  the limit is first (0.16 against 0.10), and at depth three the factors are (0.90 and 0.79 against 0.72);
- `k = VEC_DOT(arm, arm) * 18.43;` for `t = VEC_DOT(arm, arm); k = t * 18.43;`, where `t` is set again later: 55 -> 25;
- `switch (rec.state) { case 1: ... break; case 2: break; }` for `if (rec.state == 1) { ... }`, with `flag = 1;` after it:
  25 -> 0. The target shifts the tested value (`lw $a2; bnel $a2, $a3; ... sllv $v0, $a2, $v0`). With the `if`, the first
  cse pass writes the tested value there and the second one replaces it with the constant's register, because the
  constant is read again after the join. The dumps show this for the `if`; that the extra compare of the switch is what
  stops the second pass is a hypothesis.

From the 500 state, decomp-repair #5686's rules reach 0 in four steps: `float_distance_test_block_two_deep` twice,
`float_sum_temp_into_scaled_product`, `sn281_equal_one_empty_next_case_switch`. `declaration_scope_sink` (520 -> 500) and
`indexed_element_pointer_inline` (390 -> 0) already did the two steps before.

Failed experiments that would otherwise be repeated: for the two tests, one deep on both 205, on one 390 or 745, three
deep on both 390. For the tested value: `1 == v`, `v << n`, a local for the value or for the constant, `!=` with
the arms exchanged, `else { flag = 1; }`, a shared label, and a switch with only `case 1`, all 25; an early `return` or
`goto` with its own `flag = 1;` 395; `case 0` as the empty case 2935; `flag = 1;` before the `if` (the matched sibling's
order) 745 from the 55 state; a one-shot block round the `if` 730, and one begun earlier 420 to 8619.

What is controlled evidence and what is one function: the depth table and the empty-case table are controlled (one
edit at a time on otherwise exact C). That the original had nested macros and an empty case is a guess from the code.
