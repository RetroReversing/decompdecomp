---
title: Flying monster start: native variables-relative field lookup
kind: function
compiler: ido-7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

The authored counterpart is `flymonster_start_go` in the cached Quake Tools
`qcc/v101qc/monsters.qc`. Identification used its complete roles: aim damage,
ideal yaw from the entity's yaw, default yaw speed 10, view height 25, the
monster-use callback, fly/monster flags, a zero-distance walk move, target-name
lookup and a path-corner walk/stand decision. Native entity and callback
representations replace the authored QC's abstract fields and builtins.

A complete initializer-derived schema establishes 660 bytes of native entity
variables inside a 720-byte entity, with a 60-byte header. The target-name
field is at **0x138 relative to the variables subobject**, hence **0x174 relative
to the whole entity**. The native find helper takes an entity pointer, a field
offset and a string pointer; it reads candidates at entity + offset + 0x3C
and advances through 720-byte entities. Its offset is therefore relative to
the variables, not the enclosing entity.

An older partial type placed target-name at whole-entity offset 0x138. A
pointer-difference expression using that type happened to preserve the target's
`subu` followed by an immediate 0x138, while misrepresenting the actual field.
The corrected source subtracts the variables subobject's address from the
address of its target-name member. That describes the real field and the
helper's convention together. A byte-identical constant alone would not have
validated the earlier partial layout. The native field itself is a pointer,
which also determines the lookup helper's third-argument contract.

The move-at-angle helper takes two floats and returns a float. Its native
implementation consumes the FP arguments and returns through the FP result
register; an inherited integer-return annotation was incorrect, even though
this caller discards the result. Accessed use, walk and stand callbacks use
the authored no-argument contract, corroborated by native assignments and
calls. Unverified, unused callback members remain explicitly unspecified in
the private schema rather than acquiring invented prototypes. No other saved
function or shared header was changed to establish this caller's contracts.

The reconstruction preserves native behavior where it differs from the
reference: a failed target lookup falls back to the world entity, a path-corner
walk callback returns without also calling stand, and the reference's diagnostic
prints are absent. The original source authenticates the routine's roles;
it does not override the native branch tree or establish a literal original
native C body.

Historical scores were 2900 for the app's saved source and 180 for a retained
typed diagnostic. Earlier integer world-minus-world expressions folded away
the target's subtraction; the old partial-member expression retained it but
left global-base and entity-register differences. The new cohort replaces
the partial record with the proven complete schema, corrects the offset base
and updates the actual return/pointer contracts. Its first compile matched
all **109 instructions**, with `ido-7.1` and the complete flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

An independent normal judge, the ordinary app trial/save path and a saved-source
check confirmed the exact source, header and function-specific profile. No
additional compiler experiments followed the exact result.

This is one verified combined reconstruction, not an isolated measurement of
which type or ABI correction changed allocation. The offset-domain correction
is necessary for a faithful complete schema independently of its score.
Existing source-first, record-layout and native-signature workflows cover
the demonstrated investigation; no generic register or padding repair is
established, and no repair-family replay was claimed. Private game C,
addresses and bytes are omitted.
