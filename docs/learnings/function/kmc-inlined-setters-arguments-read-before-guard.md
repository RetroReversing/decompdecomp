---
title: Globals m2c stores back from themselves after a guard are an inlined setter's arguments, read before it
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 259-instruction N64 camera state routine whose best was m2c's untouched draft, 7972. Signs in the target: six
`trunc.w.s; mfc1` of float globals, two `lw` and an `lhu` in a row before a chain of state tests, then after it
`sll 16; sra 16; mtc1; cvt.s.w; swc1` and `sw`/`sh` back to the very same globals. m2c writes the later half as
`G = (f32) (s16) (s32) G;` and `G = G;`, which loads after the branches and leaves nothing live across them.

The source calls a matched setter of the same file with the globals it sets (`look(id, obj, x, y, z, ..)`, six `s16`
parameters), and GCC inlined it; the block above it is another matched setter, inlined with the constant `0x20`. With both
bodies as `static inline` and the file's `static inline u8` state predicates the first compile gave 210, then:

- a `u8` accessor declared `u16` here (`andi 0xFFFF` on its result): 60;
- the setter's word store first, `obj = arg1;` before the float stores, not between the fifth and sixth where the
  setter's own standalone match has it: 0. The standalone function is exact with either order (both judged 0), so its match
  could not tell; here the store's place decides the pointer's live length and so whether it is coloured first (`$a0`)
  or after four of the converted halfwords (`$t0`). An inlined copy is what fixes a matched callee's statement order.

In the first arm the state word is tested, and tested again after a call, through one pointer in `$s0`
(`if (!busy(4)) { u16 *p = &G; if (*p < 0x40) { f(4); if (*p == 1 || *p == 3) ..`): by name the frame has no `$s0` at all.

From the draft the library reaches 0 without the inline setters (`prove_chain.py`, the app's judge): rule
`global_stored_back_read_before_guard` 2382, `masked_flag_guard_chain_u8_inline_predicates` 1562, rule
`guard_last_global_test_block_pointer` 755, `callee_return_wide` 605, rule `float_word_local_truncated_at_read_narrow` 550,
`global_read_head` 250, rule `m2c_leftover_arguments_same_callee_called_bare` 60, `statement_slide_far` 30 and 0. The four
rules are decomp-repair #7068.

What did not work (inline form, from 60): the setter's pointer copied to a local first 90, the pointer as its first
parameter 500, the word store after the sixth float 60, further down 350 and 385. One global moved before the guard alone 6832;
one local narrowed alone 1375 to 1560 where all three give 550.

The scores are one function's; that the store's place decides the colouring is read from its allocation table (2
references over 51 live instructions against 42 to 48).
