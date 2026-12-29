---
title: IDO MIPS I keeps a direct record switch selector in its scratch register
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 26-instruction N64 initializer walks a table of records. Each pass writes
its cumulative offset into one member and then increments that offset according
to a switch on another member. The target kept the loop count and the record
cursor separately and loaded its jump-table selector into `$t6`.

The historical draft scored 125 under the project's MIPS II profile. Under
MIPS I, an indexed `for` loop scored 1020 because the compiler replaced the
counter with an end-address comparison. A typed cursor and independent
counter in a `do`/`while` loop scored 25. It reproduced all instructions except
five register operands. Loading the selector into a named local used `$a1`
for that local and moved the loop bound from `$a1` to `$a2`.

Using `switch (entry->kind)` after writing the separate offset member changed
that candidate from 25 to 0 under the same profile. It restored both registers
while keeping the selector load scheduled ahead of the member store. The
linked judge and the live app verified the match, and the app applied MIPS I
to this function. This pair isolates the selector edit within the typed-cursor
shape. The related `switch_selector_inline` and `struct_retype_temp_inline`
repairs were identified from the registry, and their outputs were not measured
on this case.
