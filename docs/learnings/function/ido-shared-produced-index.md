---
title: One IDO result local keeps the same carrier across both producer paths
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 109-instruction N64 progress updater selects an index from one of
two helpers. The fallback path retains the second helper's signed
result across a display call and conditional callback registration.
After writing the unsigned time it moves the saved result into the
first argument of a final call. The saved draft scored **636** and
omitted that final call. It gave the registration helper a fourth
argument because the result occupied `a3` around registration. The
callee body consumes three arguments and defines `a3` before reading it.

Restoring the missing call and correcting the prototypes and shared
table and pointer types scored **1009** when the two results still had
different source locals. IDO used different registers for those
locals, a 0x28 frame, and word spills at 0x1C and 0x20. The target uses
`a3` for either helper's signed result, a 0x20 frame, and word spills
at 0x18 and 0x1C.

Reusing one `s32` result local for both paths reduced the score to **2**
with explicit spill aliases present. Removing those aliases scored
**0**. The app verified the byte-identical result with the active
compiler and flags. Both spellings of the table's fallback word
matched, using its own symbol or the independently established array
element.

Moving the fallback test into an assignment expression had no effect
on either result-local shape. A saved divisor improved **1009 → 1002**
with separate locals, but the remaining differences included argument
setup and spills. These are controlled variants from one function.
The higher initial score after restoring the call does not invalidate
the target's explicit call and use of the saved result.
