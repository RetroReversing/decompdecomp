---
title: An arm that returns zero has to fall to the function's last return, or it folds to sltiu/sll (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

A 127-instruction N64 function of guard returns (`-G0 -mips3 -mgp32 -mfp32 -O2`). Its last test ends
`jal f; andi $v0, 0xff; bnez $v0, end; move $v0, $zero; j end; addiu $v0, $zero, 2`: 0 when the call is nonzero, else 2.

The saved best (300) had an empty test, `if (f() & 0xFF) { goto L; } L: return 2;`: three missing instructions, and a
wrong program. The honest `if (f() & 0xFF) { return 0; } return 2;` scored worse (500), and so did `? 0 : 2` and the
test turned round: two constant returns side by side become `sltiu $v0, $v0, 1; sll $v0, $v0, 1`.

Exact (300 -> 0 in the app's judge) when the zero is the function's final `return 0;`: the code after it goes into an
`else`, `if (!(G & 1)) { if (!(f() & 0xFF)) { return 2; } } else { ... } return 0;`. A `goto` to that last return
gives the same bytes. The branch's `move $v0, $zero` is then the copy the delay slot takes from the return.

Repair: decomp-repair rule `empty_call_test_returns_zero` (#6458), 300 -> 0 in one child. From the honest program the
older `switch_zero_returns_goto_exit` already gave 0; only the lost return was missing.
