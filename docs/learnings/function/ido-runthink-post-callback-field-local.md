---
title: IDO RunThink matches with a consumed local for the post-callback free flag
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A private 45-instruction RunThink routine is saved and independently verified
exact. Binding its final signed 32-bit entity free flag to a genuinely consumed
automatic local, immediately after the callback, produced score **0**. The
retained typed source had historical score **10**; it was not recompiled as a
fresh paired baseline during this work. No game source, assembly or ROM bytes
are included here.

The public algorithm counterpart is `SV_RunThink` in
[official Quake sv_phys.c](https://github.com/id-Software/Quake/blob/master/WinQuake/sv_phys.c).
The native port's callback contract was verified separately: the matched wrapper
accepts a function pointer and invokes it with no arguments. It is not the
public version's VM function-index execution interface. The pointer's declared
integer result is unused by the void wrapper; no extra or stale arguments were
introduced. Actual native field widths and offsets establish the entity,
server and globals views, including float next-think time and double server
time. Those declarations and the existing control flow remained unchanged.

The callback can change the entity through the published self pointer. The free
flag must therefore be read **after** that call. The exact change adds one used
signed 32-bit local, assigns the existing member read to it at that position,
and returns the logical negation of that local. It preserves one field read,
one zero test and the early return paths; it does not hoist or cache a read
across the callback. No padding, qualifier, alias, extra argument, scope or
uninitialized value was introduced. The native tail uses separate registers
for the loaded flag and Boolean result; the retained direct-member return
used the result register for both. The exact source binding is measured;
a universal allocator explanation is not established.

The new local judgment used IDO 7.1 with full replacement flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

Retained historical controls already covered IDO 5.3 at 110 and IDO 7.1 with
`-g3` at 235, so neither was repeated. The historical typed source SHA-256 is
`4663c9e3e7c05864fc6a8d29eea3bc255eb4796eba6757db66a14c5fb6b67aca`.
The exact source SHA-256 is
`35e1f92fb1481ffc733281db8b1c62e77b8fa47f07180b91e4a11bb725b332bd`.
The coordinator independently reproduced exactness. Fresh owned trial
`2c8e9f00fa91c35b75e6` confirmed the pair; one ordinary suggestion saved it.
Read-back and the coordinator's independent verification confirmed matched 0,
all 45 rows equal, both full source hashes and the per-function MIPS1 profile.
Supported cleanup revoked the owned connection and removed its session.

A bounded proposal-only audit of 484 relevant installed registry entries found
four unrelated children and no binding of this final member read. Nearby legacy
field-load, post-call capture and return-local families also did not propose
this change; their restrictions concern different shapes. This does not claim
every registry entry or search lane was exhausted. Private queue entry
`1798732998-9aa1`, filed with compiler preflight disabled, requests a narrow
guarded typed-member binding capability. No new rule or Rust implementation is
claimed. A safe proposal must resolve the ordinary member's exact type and
qualifiers, reject unresolved macros and volatile/atomic or unknown types,
create a collision-free used local, and preserve evaluation position and
reachability. This evidence does not justify generic load hoisting through
callbacks, conditions, stores or possible aliases.
