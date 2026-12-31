---
title: Wizard attack authored order and genuine native entity roles
kind: function
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

The native Quake wizard attack initializer (`func_80022230`, 177 instructions)
now has a verified saved match. Its authored counterpart is `Wiz_StartFast` in
[id Software's Quake-Tools wizard.qc](https://github.com/id-Software/Quake-Tools/blob/master/qcc/v101qc/wizard.qc).
This entry records source-free evidence; no game C, assembly listing, ROM data,
or audio assets are included.

Exact compiler and flags:

`ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Authenticate the body and native types

The authored attack creates two delayed projectiles, offsets their origins on
opposite sides of the attacker, assigns owner and enemy, and installs the fast
fire callback. The native routine follows that same sequence. Its console
sound API and entity-type initialization are native additions, so copying the
public script literally would not reproduce the whole native contract.

The previous typed reconstruction scored 627 under this profile. Replacing its
partial actor view with a separately proven 720-byte native entity containing
660 bytes of entity variables still scored 627. That complete layout comes
from the native field table, runtime width walk and consumer accesses. It
corroborates the used owner, enemy, origin, angle, view-angle, movement-direction,
next-think, think and entity-type fields. This control establishes layout
compatibility; it does not show that the larger schema alone fixes the match.
Unread record regions describe an existing native object, not added stack
storage.

Function-pointer width metadata does not establish a callback's signature. For
the accessed think field, the native scheduler installs the current entity in
global script state and passes the callback to a small executor. That executor
invokes the callback without preparing arguments. The actual fast-fire target
reads its entity through global state and consumes no incoming argument before
those registers are overwritten. Together, these observations support this
callback's explicit `void(void)` contract. They do not prove every other
callback in the entity record has that signature.

## Measured cohort: 627 to zero

The successful cohort preserved all native values and calls while making three
related source changes:

- Keep the first final next-think assignment before the think-callback
  assignment, following the authored script's order.
- Place the native second entity-type store after that entity's initial time
  assignment, following the native instruction order.
- Declare the genuinely used projectile pointer before the genuinely used
  origin vector. The resulting origin-vector home is `sp+0x30`, and the
  compiler's callback spill is `sp+0x2C`, as in the target.

That combined control scored zero with byte-identical code and the native
`0x40` frame. No local or object was added; every declared local participates in
real projectile or origin dataflow. There was no unused padding, volatile
qualifier, uninitialized value, invented object extent or extra argument.

The timers remain true double literals for the fractional additions, with
conversion back to the native float field. The earlier source's diagnostic
reported an unresolved inference for the second double-pool reference. The
exact source has no such warning: its literal references resolve and all target
bytes match. No external pool symbol, forced placement or linker workaround
was introduced. This observation does not isolate why the earlier inference
failed or establish a general rule for double-pool ordering.

The three source edits were measured together. Their individual causal effects
were not isolated, and the original native C spelling is not claimed recovered.
The relationship between declaration roles, homes and scheduling remains a
compiler-behavior hypothesis; the exact byte comparison is measured evidence.

## Final declaration audit and saved evidence

The first zero retained an inherited, incorrect unused pain-callback prototype.
A separate audited source corrected that member to take an entity pointer and a
float, left other unverified unused callback argument lists unspecified, and
kept the independently proven think signature explicit. A normal compile of
this correction remained byte-identical: zero to zero. The executable body and
all actual values were unchanged. The first and corrected zeros were preserved
as distinct artifacts.

An independent ordinary judge verified the corrected source before publication.
Compiler-experiment trial `55bf23448716463b08a9` then recorded the same exact
source and full profile; the ordinary save rechecked the match. Read-only
verification confirmed matching best/matched source digests, the expected
header and compiler snapshot, and score zero. An independent reread confirmed
all 177 saved instruction rows equal. The holder was revoked and removed.

The historical stored score of 7672 belongs to the prior source/settings and is
not a same-profile ablation of this cohort. The relevant measured frontier is
627 to zero, followed by the declaration correction's zero to zero.

## Repair coverage and limits

Existing declaration-order and statement-order repair families are relevant to
individual syntactic edits. This investigation did not demonstrate that an
existing family emits the complete measured cohort; no generated-child success
is claimed. Before adding another ordering family, test that coverage on the
saved pre-change source.

The remaining capability gap is contextual: identify the authored script,
reconcile the native API and field schema, and validate the accessed callback
contract before applying compatible ordering changes. A generic rule must not
infer callback arguments from pointer width, guess record extents, or add
storage to reach an offset. One combined match does not justify a new general
repair or an isolated claim that declaration order fixed the function.
