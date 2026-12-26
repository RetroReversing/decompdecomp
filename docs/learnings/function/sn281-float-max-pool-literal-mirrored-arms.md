---
title: A float max stored from if/else arms needs the pool word as a literal and the compare written from the other side
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

South Park: Chef's Luv Shack (N64), `func_801164F0`, 11 instructions, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp32`. It is a setter: `p->f130 = max(arg1, 10.0f); p->f134 = arg2;`. The target is
`mtc1 $a1, $f0; lui $at, (0x140000 >> 16); lwc1 $f2, -0x5148($at); mtc1 $a2, $f4; c.lt.s $f0, $f2; nop; bc1fl; swc1 $f0;
swc1 $f2; jr $ra; swc1 $f4`. The overlay's pool word is unrelocated (0x0013AEB8, which holds 0x41200000 = 10.0f), so drafts
read it as `*(f32 *)0x13AEB8`. The saved best had stalled at 10 for 135 hours (25 attempts, 5 agents):
`c = *(f32 *)0x13AEB8; if (arg1 > c) { D = arg1; } else { D = c; }`. Its only two rows were registers: arg1 in `$f2`
and the constant in `$f0`.

The source change, and the measured result before and after (scores, the judge used):

`if (arg1 < 10.0f) { D = 10.0f; } else { D = arg1; }` is exact (app judge, recorded as matched). So is
`D = (arg1 < 10.0f) ? 10.0f : arg1;`, and so is the local form `c = 10.0f; if (arg1 < c) ...`. Each edit alone is worse:
- with the literal but `>` and the arms as they were: 15;
- with the pool read kept and `<` with the arms mirrored: 25.

With the pool read, `passes.py` shows the memory load's pseudo at 3 refs over 4 live insns (priority 0.75), allocated
before arg1 (3 refs over 8 insns, 0.375), so the load takes `$f0`. With a float literal, the constant is no longer a
plain read of a variable and the allocation comes out as in the target.

decomp-repair rule `float_select_arms_mirrored` (#6994) turns the arms round (15 -> 0 from the literal form), and the
existing `float_literal_global` writes the pool word as the literal. A chain from the saved best does not combine them
yet (repair request 1798297268-1fc8).

Failed experiments that would otherwise be repeated:

These scored 10 or worse: local copies of arg1 (before or after the load), a `f32 *` to the constant, a record for the
`0x130` fields, a pointer local for the destination, `if (arg1 < c) arg1 = c;` with one store (405), the inline `max`
helper (1570), and the compilers sn-n64-272-0001/0004/0006 and KMC 2.7.2 (0006 is the same as 2.8.1 here; the others
score 300 or more). `prove_chain --fp-flip` (`-mfp64`) gives 30.

What is controlled evidence and what is one function:

One function. The scores are from the app's judge (`fast_judge`, then `compile_and_diff`). The allocation priorities
are from `passes.py`'s greg dump.
