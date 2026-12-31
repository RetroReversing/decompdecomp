---
title: Door initialization: native fields and a consumed distance result
kind: function
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

Quake's native door initializer (`func_80006A10`, 309 instructions) has a verified
saved match. Its authored counterpart is `func_door` in
[id Software's Quake-Tools doors.qc](https://github.com/id-Software/Quake-Tools/blob/master/qcc/v101qc/doors.qc).
This entry includes no game C, instruction listing, ROM bytes, or audio assets.

The exact profile was:

`ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Identify the authored operation and native differences

The identity follows the combined behavior, not the function address: world-type
and movement sound selection, movement direction, BSP/push setup, key flags,
default speed/wait/lip/damage, closed and open positions, start-open swapping,
shootability, installed door callbacks, and delayed door linking.

The native console routine uses numeric sound identifiers and a native entity
kind. The public script uses sound names and precaching. The reconstruction
preserves the native API and constants; it does not insert the public script's
extra calls or assume that its strings describe the native entity storage.

The complete 139-field native table and runtime width walk establish 660 bytes
of variables inside a 720-byte entity. Used field offsets and widths were also
checked against native accesses. The global script-state view covers the actual
self, other and world pointers used here. This is a native layout view, not a
claim to have recovered the original C typedef names.

## Measurements

| Control under the full profile above | Score | Observation |
| --- | ---: | --- |
| Full native field schema and literal time increment | 1312 | Correct field types, but draft cache roles and excess frame remain |
| Authored live roles, native global rereads, natural dot-product operand order | 125 | Native frame and complete instruction operations/order/operands match |
| Reuse the consumed distance variable for the final scale result | 0 | Byte-identical, including all floating registers |

The second control removes four draft caches for status, flags and an entity
pointer, using the actual global accesses instead. It retains two genuinely
used float roles: the signed dot distance and its absolute value. The frame
becomes the native `0x20`; no unused declarations or artificial storage are
needed. Because several related changes were combined, this improvement does
not isolate an individual field, declaration or operand-order cause.

At score 125, 25 register rows remained. The first was the final scale passed
to the vector helper: the target used `$f0`, while the candidate used an unnamed
`$f10` temporary. Later float temporaries were correspondingly rotated.

The isolated final edit assigns the actual absolute-distance-minus-lip result
back into the already-consumed signed-distance variable before passing it to
the helper. The former signed value has already been used to form the absolute
value and is no longer needed. This adds no local, object, call, argument, or
unused value. With all other source and profile fields unchanged, it measures
125 to zero. Register selection and later temporary rotation agree with the
hypothesis that this real result role selects the target allocation; the
compiler's own implementation was not inspected to establish that mechanism.

The authored fractional next-think increment remains a true double literal,
followed by conversion to the native float field. The exact source's pool
references resolve cleanly. Earlier raw-draft inference warnings therefore do
not justify an external pool symbol, forced placement or linker workaround;
none was used. This is one observed successful source, not an isolated diagnosis
of the earlier inference failure.

## ABI and verification limits

The directly called helpers were checked against their native or verified
implementations: movement-direction setup takes no arguments; origin setup
takes an entity and a three-float vector; model setup takes an entity and a
model-name pointer; scaled vector addition takes a base, float scale, direction
and output. The caller uses those arguments consistently and consumes no
invented return value.

This initializer only installs the blocked, use, death, touch and think callback
addresses. It does not invoke them. Their parameter lists remain honestly
unspecified where no independent contract was established. A four-byte field
in the native table proves storage width, not callback arity. The full schema's
separately established pain callback declaration is retained without extending
that proof to the other members.

An independent ordinary judge verified the frozen zero before publication.
Compiler-experiment trial `d995d5c8eff3ed5e01b7` recorded that exact source and
full profile; applying the trial recompiled and saved the function. Read-only
checks confirmed both source digests, header and compiler snapshot, matched
status and score zero. An independent saved-diff reread confirmed all 309 rows
equal. The owned holder was released, revoked and removed.

The historical stored score 11976 and an older raw-draft diagnostic 1912 belong
to different source/profile pairs. They are not same-profile causal controls
for the 1312/125/zero sequence. Exact byte equality is verified for this source;
original native spelling and a universal allocation rule are not claimed.

## Repair coverage

Existing role-merge and expression-staging families are relevant concepts, but
this investigation did not prove that one emits the final consumed-distance
edit from the score-125 source. No generated-child success or new family is
claimed. Check existing coverage before adding a duplicate transformation.

A reusable role-reuse transformation would need to prove that the old value is
fully consumed, preserve float types and evaluation order, and reuse the actual
result without introducing storage or changing aliases. The broader authored
reconstruction additionally needs the native field schema, global-read
semantics and helper contracts; a source-only rule cannot infer those from
addresses or pointer widths. The combined schema/body cleanup does not support
a generic padding, declaration-count or callback-signature rule.
