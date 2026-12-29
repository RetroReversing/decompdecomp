---
title: IDO bounded table lookup retains its zero-index address calculation
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A 43-instruction N64 lookup searches a table of up to 256 model names. The
function returns early for a null or empty name, and stops on a matching name,
a null table slot, or the entry limit. The first typed form used an explicit
slot-zero guard before a guarded do-while. It scored 210 on IDO 7.1 MIPS I,
compared with the raw draft's 650 at that profile. IDO 5.3 MIPS I generated
the same 210-point result for the typed form.

The target keeps `sll $t8, $zero, 2` in the delay slot of the empty-table
branch, then adds the scaled zero to the table base. Both compilers removed
those operations from the explicitly guarded do-while. Expressing the entry
limit and null-slot test together in the condition
`for (index = 0; index < 256 && table[index] != 0; ++index)` produced the
observed first address calculation and scored 0 under IDO 7.1 MIPS I.

The local judge and the application's exact compiler trial verified all 43
instructions. This is a controlled source comparison for one function. The
backend optimization that preserves the two address instructions was inferred
from the generated code.

The app reverified the exact bytes in two proposals but kept the function
open after project symbol inputs changed during each apply. The matching
source and profile were retained as diagnostic evidence.
