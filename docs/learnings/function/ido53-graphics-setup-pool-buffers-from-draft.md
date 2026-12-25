---
title: IDO 5.3 -O2 graphics set-up that carves its buffers from one pool, from m2c's draft to 0
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 227-instruction N64 set-up routine: `G = alloc(n * size); clear(G, 0, n * size);` for seven buffers, zeroed
two-word globals, a buffer index set to 0 and read back, a rectangle in four `s16` globals, one counted loop of calls.
It was recorded under ido-7.1 with a best of 5045.

**The sign of 5.3:** each scaled size goes through a fresh temporary and is moved to the argument
(`lhu $a0; sll $t6, $a0, 3; or $a0, $t6, $zero`), twelve times. ido-7.1 shifts in place (`sll $a0, $a0, 3`) and keeps the
same C at 3085. A matched neighbour that allocates two buffers the same way gave the record types.

Typed C written from the target was 40 at the first compile under 5.3 (isolated judge). What closed it:

- `G1 = 2; G2 = 0x13E;` with each pair of the rectangle on one source line, 40 -> 20. The target builds the addresses
  in source order (`lui $s1` left, `lui $s2` right) and stores right before left. The pair written in the order of the
  stores, one to a line, is 145; all four on one line 10 worse than none (50).
- `P = ((s32) buf & 0xF) ? &buf[1] : buf;` (or the `if`/`else` on one line), 20 -> 0: the `lui`/`addiu` of the two
  addresses in the first arm change places. `buf + 1` and a cast byte sum in separate lines change nothing;
  `(s32) buf + 8` is 770.

Shapes that were right at once and that m2c's draft hides:

- `andi $v0, $zero, 0xFFFF; sll $v1, $v0, 2` is `index = 0; cur = bufs[index];` with `extern u16 index;`.
- `lui $v1; addiu $v1, %lo(G); sw $v0, 0x0($v1)` after a call is a global stored and then read again as the next call's
  argument; a local for the result gives `sw $v0, %lo(G)($at)`.
- `addiu $s0, $s0, 0x21; sll $s1, $s0, 5` before a loop counted in `$s0`: the count is held in the loop's own `i`,
  `alloc(i * 32); clear(.., i * 32);`.
- `sw $zero, 4($a0); sw $zero, 0($a0)` for five globals: `G[0] = G[1] = 0;`.

From m2c's untouched draft, with decomp-repair #5835's rules: 4085 -> 1855 (`m2c_zero_masked_index_reads_global`) -> 895
(`m2c_call_result_global_passed_on`) -> 600 (`m2c_unknown_pointer_global_byte_end`) -> 430 (`zero_element_store_chain`)
-> 145 (`m2c_scaled_count_in_later_loop_counter`) -> 20 (`ido_halfword_constant_pair_one_line`) -> 0
(`branch_choice_ternary`).

One function. The read-back rule also took a matched audio set-up's draft from 6229 to 3847; the reason given for the
one-line pairs (as1 orders free instructions by source line) fits the scores but was not traced in the compiler.
