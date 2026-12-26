---
title: An even difference halved with `/ 2` leaves an unused 8-byte frame slot that `>> 1` does not (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 916-instruction N64 text and gauge drawer (the function's own profile, `-G0 -mips3 -mgp32 -mfp32 -O2`): four copies of a
pulsing colour step, a gauge drawn by a `switch`, then a `switch` with a jump table whose last case draws lines of text in a loop.
Every instruction matched and the frame did not: `addiu $sp, $sp, -0x78` against the target's `-0x98`, with the saved
registers 0x20 off and nothing loaded or stored in the hole above the last local.

The source change, and the measured result before and after (scores, the judge used; `fast_judge.py`, then `compile_and_diff`):

| edit | before | after |
| --- | --- | --- |
| m2c's draft written once from the target with typed records | 6838 | 7207 |
| the state global `u32` (the `switch` on 0, 1, 2 tests `beq 1; beqz; beq 2`, no `slti`), and the call that picks its image written in both arms | 7207 | 3812 |
| an inner `if (x != 0) 2 else 1` with its arms the other way round | 3812 | 3462 |
| the line table's `T[i + G].start` / `.length` as flat words, `T[(i + G) * 2]` / `[(i + G) * 2 + 1]` | 3462 | 16 |
| `v += step * ((0x10 - n * 2) >> 1)` as `... / 2`, in all four copies | 16 | 0 |

From the finished source, the state global as `s32` alone costs 960, and the image picked into a local before one call 2285.

Why the division: it expands to the sign-bias form (`srl 31; addu; sra 1`). The low bit of `0x10 - n * 2` is known to be 0, so
combine drops the bias and the code is the shift's, `sll 1; subu; sra 1`. The bias's pseudo keeps its reference count. The `.lreg`
dump lists one such pseudo for each division (`used 2 times ... ST_REGS or none`) that no insn sets, and reload gives each an
8-byte slot. The shift form has none of the four; a fifth, in both, is the text loop's folded entry test.

So: count the 8-byte holes at the top of the frame and look for that many divisions by a power of two of a value known to be
even (or non-negative) that the draft shows as shifts. A repeated block (a macro) makes them come in groups.

The flat words: with a record subscript GCC puts the table's symbol in each load (`lui; addu; lw %lo(T)($r)`). With flat words
loop.c hoists two addresses, `lui $s3; addiu $s3; addiu $s4, $s3, 4`, and each load adds the scaled index to one of them.
`(&T[0].start)[(i + G) * 2]`, `T[(i + G) * 2]` on a word array and a byte sum all gave the same instructions.

Failed experiments that would otherwise be repeated:

- For the frame, all scored 16 like the shift: `height / 4` and `/ 8` for the shifts of `u16` image heights, the comparisons
  turned round, and `abs` written as a ternary. Worse: `((8 - n) * 2) >> 1` 1596, `(step * (0x10 - (n << 1))) >> 1` 1016, a `u32`
  shift 816.
- For the table, `T[i][0]` on `s32 T[][2]` was the same as the record (3812 both at that point); an element pointer, `(&T[e])->start`, 1218.
- `prove_chain.py --families all` from 16: 1,500 of 1,811 children judged, none better.

What is controlled evidence and what is one function:

The slot is verified on one function: the same source with the four operators changed, scores and `.lreg` dumps of both. That the
stale reference count is what makes reload keep the slot is read from the dumps and earlier findings, not traced in the compiler.
decomp-repair rules `doubled_difference_shift_as_halving` (16 -> 0), `pair_record_member_flat_subscript` (3462 -> 16) and a third
site in `nested_ne_three_case_switch_gcc` (6838 -> 5733 on the draft) do these steps (decomp-repair #6694).
