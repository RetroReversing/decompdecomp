---
title: A guard chain of masked 0/1 flags is two inline u8 predicates
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 108-instruction N64 camera start. A halfword state is tested `sltiu 4`, then twice a
register is set to 0 or 1, masked with `andi $v0, $v0, 0xFF` and tested, and the state global is loaded again (`lhu`)
before each of the two. The search kept it as a cached local, two `s32` flags with `& 0xFF`, and a `goto` over the copy.

The source change: `if (G < 4 || in_range() || in_state()) { copy }`, both terms `static inline u8` predicates with no
parameter that read the global themselves and `return 1; ... return 0;`. The app's judge: 1290 -> 0 at the first compile.
The range test may be `G >= 0x20 && G < 0x22` or `(u32) (G - 0x20) < 2`: the same code.
decomp-repair rule `masked_flag_guard_chain_u8_inline_predicates` (#6584) makes it in one step.

What failed: earlier spellings of the flags as locals, and `prove_chain` with every family (780, through
`zero_from_unset_local_shift`, which reads an unset local and is not a faithful program).

Four more functions of the same file start with the same guard and matched the same way: 1980, 2155, 2460 and 2955 -> 0.
They also needed two things their drafts lack:

- The flag word set right after the guard, `G |= K;`, has its address in a register (`lui; addiu %lo; lhu 0x0($a0); ..; sh
  0x0($a0)`): `{ u16 *p = &G; *p |= K; }` directly after the guard block (755 -> 0, 1465 -> 420). A plain `|=`, an inline
  setter taking the pointer and an inline setter with no pointer all load and store the symbol itself (755).
  Rule `or_assign_global_through_block_pointer` (#6623).
- Record words and halfwords copied to scalar globals, each load after the store before it: read through a cast byte offset,
  `*(s16 *) ((s8 *) p + 2)`. With `p->x` or `p[1]` GCC knows a member and a scalar global don't alias and moves the loads
  together (2300 -> 0; 1820 -> 0, rule `member_copied_to_global_above_conversions_cast`). The first function matched with
  a plain `|=` at its end, so the pointer is per function, not a property of the global.

Five functions of one file, no controlled test of the alias reading beyond these. The sibling for one masked bit test is
the rule `masked_flag_u8_inline_predicate`.
