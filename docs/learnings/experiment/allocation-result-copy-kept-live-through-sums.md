---
title: An allocation result copied to the record pointer once at the join, sums still read from the first copy (95, not matched)
kind: experiment
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

A 416-instruction model loader (saved best 1025, now 95) allocates in both arms of an `if`. The target has `move $v1,$v0`
in each arm, then once at the join `move $a0,$s4; move $s0,$v1`, six sums from `$v1` (`addiu $v0,$v1,0x54`,
`addu $v0,$v1,$s7`, ..) and their stores through `$s0`.

Isolated judge, everything else in the function exact:
- one local per arm, `obj = mem` at the join, sums from either: 445. cse makes `obj` the canonical register because it lives
  past the block, `mem` dies at the copy, nothing conflicts with `$v0` and it is allocated there.
- the call straight into `obj`: 410, only the missing `$v1`/`$s0` split differs.
- `obj = mem = f(..)` in each arm, sums from `mem`: 95. `mem` stays live through the sums, but the copy is in the arms
  (`move $s0,$v0`) and four saved registers change places.
- `x = mem = f(..)` in each arm, `obj = x` at the join: 190. The join is right, with one extra `move $a1,$v1` per arm.
- also tried: inline helpers returning the pointer (445), a result set to NULL first (445), `mem` reused from another
  local (440 to 1995), the first sum computed before the copy (540), the two counters updated in every order (445).

So the source needs `mem` still read by the sums after `obj = mem` without cse seeing the two as equal. How is open.
