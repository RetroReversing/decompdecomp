---
title: KMC GCC 2.7.2 nested return-1 guard with shared outer return-0 tail skips $v0 and makes delay slot nop
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 28-instruction N64 3D point-in-box leaf predicate (tarzan `func_8000FFF4`, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`)
that ran six sequential bounds checks: the first four checks exited via `bnez $v0, .Lend; addu $v0, $zero, $zero`,
check 5 exited via `lh $v1, 4($a1); lw $a0, 8($a0); slt $v1, $a0, $v1; bnez $v1, .Lend; nop` (skipping `$v0` and leaving
its delay slot `nop`), and check 6 ended `lh $v0, 0xA($a1); slt $v0, $v0, $a0; xori $v0, $v0, 1`.

The source change, and the measured result before and after (scores, the judge used):

Exact judge (`fast_judge.py` and app `compile_and_diff`):

- Saved best (six flat `if (...) return 0;` checks, final `if (c5) { return c6; } return 0;`): **215** (check 5 used `$v0`
  and `move $v0, $zero` in its delay slot).
- `if (c5) { if (c6) return 1; } return 0;` alone (check 4 still `return 0;`): **460** (check 5 switched to
  `lh $v1, 4($a1); lw $a0, 8($a0); slt $v1, $a0, $v1; bnez $v1`, matching `$v1`, but check 4 became `beqz; nop; j` and
  check 5's delay slot became `move $v0, $zero`).
- Combined with redirecting check 4 to the outer `return 0;` — either `if (c4) goto ret0; if (c5) { if (c6) return 1; } return 0; ret0: return 0;`
  or `do { if (c4) return 0; if (c5) { if (c6) return 1; } } while (0); return 0;`: **0** (byte-identical).

Why this works (from the compiler's `.lreg` and `.dbr` dumps):

With the nested `if (c5) { if (c6) return 1; } return 0;`, `jump.c` places `(set (reg/i:SI 2 v0) (const_int 0))` inside
check 5's block before its branch (`insn 134` in `func_8000FFF4.lreg`). Because hard reg `2` (`$v0`) is then live across
check 5, `local-alloc` assigns check 5's compare temporaries to `$v1`. Redirecting check 4 to the outer `return 0;`
label keeps check 4 as `bnez $v0, .Lend` with `move $v0, $zero` in its delay slot, so `reorg.c` `redundant_insn` sees
check 5's hoisted `move $v0, $zero` is already executed and turns check 5's delay slot into `nop`.

Failed experiments that would otherwise be repeated:

- `prove_chain.py --families all` on the saved best: 0 of 143 children improved on 215.
- 42 compiler/flag probes across `gcc-2.7.2-kmc` (including `-g`, `-O1`, `-O3`, `-mips2`, `-G8`, `-fno-*`),
  `sn-n64-272-{0001,0004,0006,970404}`, `sn-n64-281`, `gcc-2.8.1-pm`, `gcc-2.95.1-n64`, `gcc-egcs-2.91.66`, `ido-7.1`,
  `ido-5.3`: best remained 215.
- `&&` in checks 5+6 (`return c5 && c6;`): 320 (`move $v1, $zero` in delay slot, `xori $v1; move $v0, $v1` at tail).
- `r = 0;` before check 5 (`if (c5) { r = c6; } return r;`): 330 (same `$v0`/`$v1` swap as `&&`).
- `if (c5) { if (c6) return 1; } return 0;` without wrapping/redirecting check 4: 460.

What is controlled evidence and what is one function:

One function; confirmed from `passes.py --save` `.lreg` and `.dbr` dumps for both the saved best and the matching source.
This is the `return 0` dual of `shared-return-one-sets-result-before-compare.md` and is automated by the JSON rule
`guard_return_zero_nested_shared_tail` in `RetroReversing/decomp-repair` (#7944).
