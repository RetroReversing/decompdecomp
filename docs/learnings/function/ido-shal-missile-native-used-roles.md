---
title: ShalMissile: authored used roles and native helper contracts
kind: function
compiler: ido-7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

The authored counterpart is `ShalMissile` in the cached Quake Tools
`qcc/v101qc/shalrath.qc`. Identification used the complete sequence, not a
function label: normalization toward an enemy with a ten-unit height offset,
a separate distance measurement scaled by 0.002 and clamped to 0.1, missile
ownership, the spike model, speed 400, angular velocity 300 and the homing and
touch callbacks. The reference file's SHA-256 was
`f7ffdc27fbfb76628e18dca0052889ab83204210b2afe638fd3a318868dd9916`.

The native reconstruction uses a complete 139-field schema derived from the
game's field initializer and its width walk: 660 bytes of entity variables
inside a 720-byte entity. This establishes actual field widths and offsets
instead of treating a partial draft's field names as authoritative. In
particular, the adjacent halfwords are solid, movement type and entity type;
the authored classname is represented by the native entity-type index.
The native globals supply an entity pointer and a float time. Header links,
leaf data and the observed cached position remain separate from entity
variables. Schema layout is not a justification for adding local frame pads.

The authored body has genuinely used missile, direction, distance and flight
time roles. A second vector buffer is required by the native normalization
helper's input/output contract. Restoring the distance local separately from
flight time, the complete schema and authored tail-store order together
improved a retained diagnostic from 957 to **2**. The authored order sets the
next-think time before its callback, and the enemy before the touch callback;
native-only effects, entity type and cached-position stores were preserved.
That first cohort combined changes and does not isolate their individual
effects.

The remaining two differing rows were a flight-time spill and reload, four
bytes above the native slot. Moving only the already-used missile pointer's
declaration above the two scalar declarations changed **2 to 0**, matching all
142 instructions. Both vector declarations stayed in place. No variable,
argument, qualifier or padding was added in this controlled step. The
authored QC declares the missile before its scalar roles, supporting the
experiment; it does not prove the original native C declaration order or
identify the responsible compiler pass.

The exact compiler was `ido-7.1` with the complete flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

Native consumers and forwarded results override stale saved annotations when
establishing a caller's ABI. The vector-length helper leaves a float result
that this caller consumes; the allocator forwards an entity pointer. Old
`void` annotations for these wrappers would lose real values. The sound
wrapper forwards four integer/pointer-register arguments to a leaf that
consumes them; a lingering float register is not an extra argument. The
two-pointer normalization helper is distinct from the one-pointer, float-return
normalizer. These contracts were checked in native callees and this caller;
other saved functions and the shared header were not reopened.

A final correctness review also corrected an unused schema member: the pain
callback takes an entity pointer and a float, as native consumers and the
authored definitions establish. That prototype-only correction preserved the
exact result (**0 to 0**). Independent normal checks, ordinary app trial/save
and saved-source verification confirmed the corrected final source, header
and function-specific profile. The historical saved score was 5220; it is not
a same-source control on this reconstruction.

This is one verified function and one controlled declaration-placement result.
The source-first workflow and existing declaration/home-order families
(`ido_sp_declaration_order`, `ido_spill_home_order`) cover the relevant search
direction, but no repair family was replayed here
and automatic recovery of the whole reconstruction is not claimed. The
case establishes no new generic padding or ABI rewrite. Private game C,
addresses and bytes are omitted.
