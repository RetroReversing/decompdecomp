---
title: A camera's state clear: u16 parameter, inline state predicates, a word flag test, and a global read through a pointer so it is loaded again
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 236-instruction N64 camera function that clears the bits it is given from a halfword state word (KMC GCC 2.7.2,
`-G0 -mips3 -mgp32 -mfp32 -O2`), closing down what each bit stands for. The saved best was 5350, m2c's draft with search
scaffolding (the plain draft 5820). It was written once from the target; the first typed source scored 4825.

| step | change | score |
| --- | --- | --- |
| 0 | typed source: `u16` parameter, `static inline u8` state predicates, one record for the two vectors 0x98 bytes apart | 4825 |
| 1 | `a && b && arg0 == K` as `if (a && b) { if (arg0 == K)`; `u16 *` locals for the two read-modify-writes; the first test's second read as the whole word, `*(s32 *)&G & 0x0C000000` | 1730 |
| 2 | the first tests through `u16 *q = &G`; the reads after `*p &= ~arg0` through `p` too | 685 |
| 3 | the tests that follow the first guard through `q` as well | 320 |
| 4 | the last guard's first test through a pointer local: `u16 *r = &G; if (*r < 4 \|\| in_range() \|\| in_state())` | 0 |

- Step 4 is the sign to know: `lhu v, %lo(G); sltiu; bnez; nop; lui; lhu v, %lo(G)`, the same global loaded again straight after a
  branch with nothing between. A plain read of G in the test is shared with the predicate's read by cse; read through a pointer to G
  it is not (measured; which cse rule decides it was not traced). A matched function of the same file has the same guard and pointer.
  Declaring G as a record's member or an array does the same (the library's `scalar_addr_offset_struct` and
  `scalar_global_as_array` take 320 to 0 and 735 to 230).
- An `lw` of a halfword global masked with `lui 0xC00` tests two neighbouring bits of the halfword (0x400 clear, 0x800 set). m2c writes
  `(s32) G & 0x0C000000`, which is always 0 for a `u16`: a wrong program, not a spelling. `!(G & 0x400) && (G & 0x800)` on a `u16`
  gives an `lhu` and `andi 0xC00` instead.
- `andi $v1, $s1, 0xFFFF` in one delay slot after another is one `u16` parameter, not a local per arm.

Failed experiments: for step 4, fourteen other spellings of the last guard compile to the same 320 (the call in each arm, nested `if`s with
`goto`, `do { } while (0)` round either half, a `static inline` for the call or for the whole guard); the first test as an inline
predicate of its own is 410, the whole guard as one `s32` predicate 1000, and the function's first pointer reused for it 502.

From m2c's draft the library now gets there alone: `masked_flag_guard_chain_u8_inline_predicates` (4600),
`halfword_global_mask_above_its_width_word_view` (4495), `halfword_parameter_masked_copies_goto_as_tests` (2705),
`scalar_global_array_view` (1420), `stored_temp_reread` (735), `scalar_global_as_array` (230),
`or_guard_delay_slot_bit_test_read_in_place` (0). The first and the three new rules are decomp-repair #6991.

Every score is the app's judge on this one function; none is a controlled regression.
