---
title: IDO MIPS I matches typed entity initialization after a result-forwarding wrapper
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 32-instruction N64 initializer compares its current entity's name before
writing four halfword state fields and one float. The call target is a
wrapper that calls another comparator and returns with that comparator's
integer result still in `$v0`. Both this caller and a separate matched
caller test the result. The draft declared the wrapper `void` and tested
an uninitialized local.

The historical draft scored 2047 under the project's MIPS II profile.
The MIPS I diagnostic scored 197. Using the wrapper's integer
return directly and describing the current entity as the first member of
its global context produced score 0 under MIPS I. The typed halfword and
float assignments preserve the target's repeated current-entity pointer
loads. Both the linked judge and the app verified the full match, and the
app applied MIPS I to this function.

This measurement covers the caller prototype and typed member access
together. The independently saved wrapper still uses its historical void
prototype, and the app records the return evidence on the wrapper for
later signature cleanup.
