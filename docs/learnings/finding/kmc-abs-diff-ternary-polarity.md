---
title: Inline integer abs-diff ternary polarity flips bnez/beqz (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

An N64 49-instruction actor update function (`tarzan` `func_801F2BFC`, unit `code_80240000_109C50`) compiled with `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`. The target checks `|a - b| < 0x7D0` using a split signed subtraction and compare (`subu $v0, $a0, $v1; bltz $v0, .Lneg; slti $v0, $v0, 0x7D0; bnez $v0, .Linside; addiu $v0, $zero, 0x1E; j .Lstore; nop; .Lneg: subu $v0, $v1, $a0; slti $v0, $v0, 0x7D0; beqz $v0, .Lstore; addiu $v0, $zero, 0x1E`).

The source change, and the measured result before and after (scores, the judge used):

Measured with `fast_judge.py` and confirmed byte-identical (`score 0`) by the app's `compile_and_diff` judge:
- Saved best (had a hallucinated tail call at the local label `.L80242554`): score `550`.
- Clean split-statement abs (`diff = a - b; if (diff < 0) diff = -diff; if (diff >= 0x7D0) { ... }`): score `930` (GCC emits `bltzl; negu`).
- Inline ternary with `>=`: `if ((a - b >= 0 ? a - b : b - a) >= 0x7D0) { store; } else if (...) { ... }`: score `350` (emits `bltz; slti; beqz; addiu 0x1e; j .Linside`).
- Inline ternary with `<` and swapped arms: `if ((a - b >= 0 ? a - b : b - a) < 0x7D0) { if (...) { ... } } else { store; }`: score `0` (emits `bltz; slti; bnez; addiu 0x1e; j .Lstore`).
- Automated by JSON rule `abs_diff_ternary_ge_to_lt` (RetroReversing/decomp-repair#7976).

Failed experiments that would otherwise be repeated:

- `a - b >= 0x7D0 || b - a >= 0x7D0`: score `750`.
- `(a - b) > 0x7CF || (b - a) > 0x7CF`: score `750`.
- `a - b < 0x7D0 && b - a < 0x7D0`: score `655`.
- `(a - b < 0 ? b - a >= 0x7D0 : a - b >= 0x7D0)`: score `670`.
- Nested `if (a - b >= 0 && a - b >= 0x7D0) ... else if (a - b < 0 && b - a >= 0x7D0)`: score `850`–`1040`.
- `(a - b >= 0 ? a - b : b - a) >= 0x7D0`, `(a - b >= 0) ? (a - b >= 0x7D0) : (b - a >= 0x7D0)`, and `(a - b < 0 ? b - a : a - b) >= 0x7D0` all normalize to identical `beqz` assembly (score `350`).

What is controlled evidence and what is one function:

One function (`tarzan` `func_801F2BFC`, exact linked match verified at score 0). The comparison across spellings was controlled against the same typedefs, compiler, flags, and judge.
