---
title: IDO 5.3 -O2 message drawer, a switch case past the table's guard is the previous case's fall-through, and `sra $t4, $a1, 1; move $a1, $t4` names ido-5.3 (2295 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712 (project default ido-7.1)
evidence: verified
date: 2026-12-25
families: [switch_case_past_guard_fallthrough, spilled_first_argument_with_zero, void_result_subtracted_in_next_call, float_call_less_field_locals, byte_argument_local_on_call_line, char_array_argument_uncast, clamped_field_step_compound, ido_switch_gap_label_for_table]
---

What the function looked like and the exact compiler and flags:

A 146-instruction N64 HUD message drawer: a jump table on a `u16` state, a second jump table inside one of its cases, `sprintf`-like
calls into a frame buffer, and a string centred with `(0x140 - width) >> 1`. The best stayed at 2295 under `ido-7.1`. It had `if (t < 7U) { switch (t)
{ .. case 11: .. } }`, a frame of 0x68 for 0x60, and four nested one-shot fences. Earlier notes blamed the table's rodata; the table was right, the
cases were not.

The source change, and the measured result (`fast_judge.py`, isolated; the app then recorded 0):

A rewrite with typed records and one explicit `break` arm for the values the table sends to the end gave 413 after two compiles under
`ido-7.1`, 110 with the locals below, and 0 unchanged under `ido-5.3`. From the saved best, one edit at a time under `ido-5.3`:

| edit | score |
|---|---|
| saved best | 2395 |
| case 11's code falls out of case 5, no guard round the `switch`, one empty case in a gap | 1949 |
| `f(arg0)` is `f(sp58, 0)` (`lw $a0, 0x58($sp); jal; move $a1, $zero`) | 1727 |
| the width call declared `s32` and written in the sum | 1583 |
| `a = g(p); b = p->m; f(.., (s32) (a - b));` for the float argument, no `(u8)` | 1318 |
| `n = p->byte; f(buf, fmt, n);` on one line | 1059 |
| the buffer passed as itself, not as `(s32) buf` at some calls | 200 |
| `p->m += 3; if (p->m < 0) ..` for a temporary | 181 |
| the two switch values read in place, one callee `void`, the copy of the global folded | 0 |

Rules:

- IDO -O2 uses a jump table from five case labels, whatever the values. Four labels compare one by one, `default: break;` does not count, and
  any one of the absent values as an empty case gives the table (all seven choices were exact).
- A `case K` that the guard `sltiu $at, $t, N` can't let in (K >= N) is not dead code in the target: it is where the case before it falls.
- `sra $t4, $a1, 1; move $a1, $t4` for an argument computed in its own register is ido-5.3; `sra $a1, $a1, 1` is ido-7.1. Same C.

Failed experiments that would otherwise be repeated:

- Under `ido-7.1` some ninety spellings of the centring sum (locals, casts, unsigned types, empty tests, commas, prototypes) never gave the
  `move`: most scored 110, the rest worse. The compiler is the difference, not the C.
- The same C under `ido-7.1-ncc`: 6170. ncc compared label by label at both switches, so jump tables here speak for C.

What is controlled evidence and what is one function:

One function, exact bytes. The five-label threshold was tested on this switch only, all eight subsets of its absent labels.
