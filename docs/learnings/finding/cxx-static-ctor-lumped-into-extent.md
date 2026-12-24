---
title: A C++ static constructor after a method's epilogue lumped into its extent
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 370-instruction C++ method of an N64
game that draws a grid-of-characters entry screen (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`). Its recorded extent was 384 instructions: after the method's `jr $ra; addiu $sp` came a frameless leaf that
initialises a static object (list head and vtable pointer) and a second `jr $ra; nop`, the file's static constructor
and destructor. No C for the method produces them.

The source change, and the measured result before and after (scores, the judge used): with the method's C exact, the
app judge scored 1400, every differing row one of the 14 trailing words ("missing"). `propose_change` with
`split_end` at the word after the method's delay slot (release the claim first) gave 0 with the same source. The C
itself, from a typed rewrite (first judge 5524): narrow callee parameters widened where the target passes the value
unextended (`callee_parameter_width`), both `for` loops of the grid as `i = 0; while (1) { if (!(i < n)) break; ...;
i++; }` (rule `for_loop_test_at_top`, applied once per loop: the target closes each loop with `j`), and the
highlighted cell's `color = 2;` after its draw call (`statement_sink_past_call`). 3160 -> 1185 -> 680 -> 0 with the
library's own children.

Failed experiments that would otherwise be repeated: plain `for` loops rotate (3160); hand-written `goto` loops are
worse than either (7167); initialising the colour differently or moving declarations changes nothing.

What is controlled evidence and what is one function: the scores are one function, from the app's judge.
