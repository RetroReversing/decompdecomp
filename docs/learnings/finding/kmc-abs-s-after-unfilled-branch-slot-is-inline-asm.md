---
title: abs.s computed again after a branch whose delay slot is a nop is an inline-asm fabsf, not C (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-25
fix: `bc1f L; nop` with `abs.s $f0, $f2` at L, the same instruction as before the branch: no C spelling keeps both. Check the game's other `abs.s` for delay slots, write the rest in C, report it and stop.
---

What the function (or case) looked like and the exact compiler and flags:
A 50-instruction N64 leaf, `-G0 -mips3 -mgp32 -mfp32 -O2`: `if (fabsf(v) < K) { three stores } else { x = fabsf(v) - K; ... }`.
The target has `abs.s $f0, $f2; lui; mtc1 $at, $f4; nop; c.lt.s $f0, $f4; nop; bc1f L; nop`, and at `L` the same
`abs.s $f0, $f2` again, then `sub.s $f2, $f0, $f4`: the constant is shared across the branch and the absolute value is not.

Why no C gives it (read in the compiler's source; three separate things):
- cse.c shares the second `abs:SF` of the same value along the branch's path, as it shares the constant. Two asm
  statements are not shared when they are `volatile` or on different source lines (the line is part of `asm_operands`, and
  `exp_equiv_p` compares it).
- When something hides the value from cse (`v = -v;` before the second `fabsf`: combine drops the negation), the two
  `abs.s` are equal at reorg.c, whose `redundant_insn` deletes the one at the branch's target.
- When their registers differ, reorg.c moves it into the slot (`bc1fl L; abs.s`): `abs.s` is an ordinary one-word instruction
  and every branch here may be a likely one. `stop_search_p` ends that search at an `asm`, which is the only visible first
  instruction that leaves the slot empty and stays where it is.

The survey that says the same of the whole game (target bytes only):
190 `abs.s` in the game's functions, none in a branch's or jump's delay slot, and 7 functions with an unfilled branch straight
to one. A game whose `fabsf` is the builtin has them in slots. One function with a single `abs.s` away from a branch
did match with plain `fabsf`, so a match with it does not prove the game uses the builtin.

The source change, and the measured result before and after (scores, the judge used):
The app's judge. The m2c draft 335. Plain `if`/`else` with `fabsf` twice 520: every register right, the second `abs.s` missing,
the first one scheduled after the constant, `bc1fl` with the `sub.s` in its slot. The best that does what the game does is
185 (`do { } while (0)` around the `if`, a copy of the parameter that fills the slot, `v = -v; v = fabsf(v);`), and all of that is
scaffolding. An older 205 read a variable that was never set.

Failed experiments that would otherwise be repeated:
- Locals split or shared, `static inline` around `fabsf`, `return` for `else`, the subtraction and the product as one
  statement or two: 510 to 840.
- `fabsf(-v)` is folded before RTL and changes nothing.
- SN 2.7.2 builds, `sn-n64-281` and `gcc-2.8.1-pm` with the same flags: 990 and up.

What is controlled evidence and what is one function:
The scores are one function's. The reasons are read in cse.c and reorg.c, and the plain C variants above behave as they
say. The version with an asm `fabsf` was not compiled: the app accepts C only, so that it gives the exact bytes is inferred.
`needs_inline_asm` can't record this today: its only reason on MIPS is `never_emitted`, and plain C does emit `abs.s`.
