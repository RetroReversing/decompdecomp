---
title: guard sentinel reset local and three case idle switch
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 355-instruction N64 per-frame sound update, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`. The target kept -1 in
a saved register (`addiu $s2, $zero, -1; beq $v1, $s2`, later `sw $s2`) for one global tested against -1 and reset to
-1 around two calls, had `nop` after a `jal` (the `-g` tell), and ran a `beq`/`sltiu` compare tree over an idle-frame counter.

The source change, and the measured result before and after (scores, the judge used):
From the saved machine draft (6498) a typed rewrite: priority table as records, a `switch` on the counter with each
case's own call and tail, a ternary call argument, one local for both the sound handle and a later busy flag, and
`none = -1; if (G != none) { ...; G = none; }` inside the guarding block: judged 0 (the app's judge, with `-g` added
through a compiler_experiments trial). Each edit undone alone: literal -1 1141; m2c's compare ladder 810; `if`/assign
instead of the ternary 705; a separate handle local 286.

Failed experiments that would otherwise be repeated:
The -1 local declared and initialised at the top of the function gives 120: it has to be set inside the block that
guards the use. `sentinel_constant_local` shares one local with every compare and stops at 960.

What is controlled evidence and what is one function:
One function. The ternary and the reused local are reached by the library (`default_into_else`, `dead_scratch_reuse`);
the other two are decomp-repair `guard_sentinel_reset_local` and `three_case_ladder_shared_call_switch`.
