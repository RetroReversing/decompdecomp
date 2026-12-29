---
title: IDO MIPS I matches an early-return field lookup with a typed cursor
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 28-instruction N64 function looks up a name in a table of typed field
records. The target keeps the record cursor, iteration count, name argument,
and loop bound in four saved registers. The name comparison branches to an
early return of the current record on equality. The remaining path either
continues with a twelve-byte cursor step or returns a null pointer.

The historical draft scored 355 under the project's MIPS II profile. It used
manual byte offsets for a field read and a `goto` for the loop back edge. A
`do`/`while` loop with an independent count and a typed record cursor scored
0 under the MIPS I profile suggested by five matched neighbors. The source
reads the name through its record member, returns the cursor on equality,
and advances the count and cursor on the continuation path. The app also
verified a matching version that declares the comparator with its already
matched unsigned-byte pointer types.

The isolated linked judge and the app verified all 28 instructions. The app
applied MIPS I to this function. This measurement covers the source and
profile changes together. No individual C change was measured in isolation.
