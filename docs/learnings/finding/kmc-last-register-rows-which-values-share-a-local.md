---
title: The last two to four register rows are which values share a local, and a block move's scratch registers
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Four functions of one N64 adventure game (100 to 113 instructions), each held at 10 to 20 by register rows only after 28
to 64 attempts that varied declarations, `register` and staging. Each was exact once the C said which values share a local.
`fast_judge.py` measured every score; the app's judge confirmed each match. No library child improved any of the four saved bests.

**1. The last of several sums, formed in the dying local's saved register** (`addiu $s1, $s1, 0x7c; addu $a1, $s1, $s0`, the
target `addiu $a1, $s1, 0x7C; addu $a1, $a1, $s0`). `f(&a, len + 0x78 + buf, 4); f(b, len + 0x7C + buf, n);` becomes
`ofs = len + 0x78; f(&a, ofs + buf, 4); ofs = len + 0x7C; f(b, ofs + buf, n);`: 10 -> 0. The local must be set twice: staging only
the last sum stays at 10. The function's matched reader already had this local. decomp-repair `call_argument_offset_sums_one_local`.

**2. A clamp to plus or minus one bound, `negu $a2, $a2` in the target and `negu $v0, $a2` in ours.** Written with the value
and the bound read in place, value first: `if (x[i] > e[i]) o[i] = e[i]; else if (x[i] < -e[i]) o[i] = -e[i]; else o[i] = x[i];`,
10 -> 0 for three clamps at once. decomp-repair `symmetric_clamp_bound_reread_chain`. Other spellings of the same three clamps:

| Spelling | Score |
| --- | --- |
| `e[i] < x[i]` first (the bound is loaded before the value) | 60 |
| one pair of locals for all three clamps | 40 |
| one local for the three values, bounds read in place | 20 |
| a pair of locals for each clamp | 0 |
| nested `?:` | 3335 |

**3. A call's result copied to `$a2` in the target and `$a1` in ours, live across three word copies.** The copies are one record
assignment, `best = pos;`: its block move clobbers `$v0`, `$v1`, `$a0` and one more register, so the result takes the next one.
Three word stores compile to the same six `lw`/`sw` and clobber less: 15 -> 0. decomp-repair `frame_word_run_record_copy`.

**4. `andi $a2, $v0, 0xfff; subu $v0, $a2, $s2` in the target, the value left in `$v0` in ours.** The value and the second result are
one local: `a = f() & 0xFFF; ref = (a - ref) & 0xFFF; a = (a - yaw) & 0xFFF;`. The saved best had used the result as a scratch for the first
difference; undoing that alone is worse (20 -> 50), both together 0. decomp-repair `masked_difference_minuend_and_result_one_local`.

Failed experiments: in case 4, writing each difference and its mask as two statements scored 300 to 315.

What is controlled evidence and what is not: the scores and the single-edit comparisons are measured, one function a case. The reasons
are read from the output, not traced through the dumps, so they are hypotheses: in 1, a value set once is tied by local-alloc.c to the
operand that dies in it, and one set twice goes to global.c, which follows its preference for the argument register; in 3, the
fourth scratch register of `movstrsi_internal` is `$a1`.
