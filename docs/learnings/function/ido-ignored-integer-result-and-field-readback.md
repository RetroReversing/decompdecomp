---
title: IDO changes caller allocation when an ignored result is declared integer
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

An N64 menu state transition calls a small helper for an address range in its
negative-input arm. The fitted source declared it `void`. Its target code
masks both incoming words to unsigned halfwords and returns integer status
0 or 1. The caller discards that result.

The stock `void_callee_nonvoid_return` repair proposed a pointer result and
improved 200 to 5. That diagnostic showed that declaring a result changes the
caller's register selection and schedule. The `field_pointer_local_read_again`
repair then wrote each of the two menu-mode tests as a direct halfword read
instead of storing the mode in one local. This resolved the last branch
operand-order difference. The app verified the result at 0 using the callee's
actual `s32(u16, u16)` declaration and the existing global pointer type.

Rewriting only the callback declarations, direct record fields, or branch
nesting left the original 200 unchanged. Five equivalent forms of the final
source scored 0, including explicit menu fields and a direct global pointer.
The measured result concerns one caller under its existing IDO profile.
