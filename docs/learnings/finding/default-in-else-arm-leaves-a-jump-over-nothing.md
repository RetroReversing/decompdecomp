---
title: A jump at the end of an if arm that skips only an instruction already in a branch's delay slot means the default was set in an else arm
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 124-instruction N64 credits scroller, stuck
at 100. Two nested tests on a control code choose a font, and one instruction was missing, the `j`:

```
bne  $v1, $v0, .Lnot       # str[0] != '/'
 addu $s0, $zero, $zero    # font = 0
bne  $v1, $v0, .Ljoin      # str[1] != 'f'
 addiu $a0, $sp, 0x20
addiu $s0, $zero, 3
j    .Ljoin                # skips only the $a0 set-up, which has already run
 addiu $s1, $s1, 2
.Lnot:
addiu $a0, $sp, 0x20
.Ljoin:
```

The source change, and the measured result before and after (scores, the judge used): from
`font = 0; if (str[0] == '/') { if (str[1] == 'f') { font = 3; str += 2; } }` to
`if (str[0] == '/' && str[1] == 'f') { font = 3; str += 2; } else { font = 0; }`, 100 -> 0 in the isolated judge and in
the app. The likely reason, read from the target and not from a dump: the arm jumps over the else arm; delay-slot filling
then copies `font = 0` into the first branch's slot, finds the else arm's own copy redundant and deletes it, and the jump
stays. decomp-repair has it as `default_before_nested_ifs_else_arm`.

Failed experiments that would otherwise be repeated: a second copy of the following call in each arm also makes the
jump, but its argument becomes `str + 2` in `$a1` (165); `switch` forms of the two tests compile as the nested `if`s do
(940); the arm's two statements the other way round, 20. The `do { } while (0)` round `D_80059670.f4 = str;` further down
the loop stays in the match: without it the loop hoists `'/'` and `'f'` into saved registers (1250).

What is controlled evidence and what is one function: one function, verified by the app. No controlled snippet was made.
