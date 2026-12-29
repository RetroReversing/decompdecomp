---
title: IDO MIPS I matches a typed callback lookup that returns the index
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 29-instruction N64 routine compares a name against a fixed-size table of
callback records. It returns the current index on equality and zero after
exhausting the table. The target keeps the index in `$s0` and the cursor in
`$s1`, with an eight-byte cursor step in the loop branch delay slot.

The raw byte-pointer `goto` draft scored 460 under the default MIPS II
profile. Historical app diagnostics scored that draft 60 under MIPS I.
Using a typed cursor, an independent count in a `do`/`while` loop, and the
known byte-pointer comparator prototype scored 0 under MIPS I. The
isolated linked judge and the app independently verified the match, and
the app applied the MIPS I profile to this function.

The [adjacent field-name lookup](ido-mips1-field-name-lookup-cursor.md)
matched under the same profile with the same typed cursor and count shape.
Its successful branch returns the cursor and its cursor uses `$s0`.
The callback lookup instead returns the count. The two matches record the
observed register choices. The individual source changes were judged as
one candidate in this case.
